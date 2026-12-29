package main

import (
	"bytes"
	"net/http"
	"testing"
)

const progressSID = "1234567890abcdef1234567890abcdef"

func isolateDownBudget(t *testing.T) {
	t.Helper()
	oldLimits, oldBytes := runtimeLimits, globalQueuedBytes.Swap(0)
	runtimeLimits.GlobalQueuedBytes = 64 << 20
	t.Cleanup(func() {
		runtimeLimits = oldLimits
		if got := globalQueuedBytes.Swap(oldBytes); got != 0 {
			t.Errorf("DOWN leaked %d bytes", got)
		}
	})
}

func TestDownProgressUnderSharedPressure(t *testing.T) {
	isolateDownBudget(t)
	var peers []*session
	for i := 0; i < 3; i++ {
		s, _ := newTransportTestSession(t)
		defer closeSessionState(progressSID, s)
		peers = append(peers, s)
		if err := appendFrame(s, 1, frameData, make([]byte, maxFramePayload)); err != nil {
			t.Fatal(err)
		}
	}
	// Each frame exceeds the free space. All three records' combined
	// padding and framing overhead fit, even before the first ACK.
	fill := runtimeLimits.GlobalQueuedBytes - int(globalQueuedBytes.Load()) - 60*1024
	if !reserveGlobalQueued(fill) {
		t.Fatal("could not simulate other users")
	}
	defer releaseGlobalQueued(fill)
	want := globalQueuedBytes.Load()
	for i, s := range peers {
		queued := s.downBytes
		r, err := prepareDownResponse(s, progressSID, 1, 0, 256<<10)
		if err != nil || r.status != http.StatusOK {
			t.Fatalf("peer %d stalled: HTTP %d, %v", i, r.status, err)
		}
		want += int64(len(r.body) - queued)
		again, err := prepareDownResponse(s, progressSID, 1, 0, 256<<10)
		if err != nil || !bytes.Equal(r.body, again.body) || r.reservedBytes != len(r.body) ||
			s.downBytes != 0 || globalQueuedBytes.Load() != want {
			t.Fatalf("peer %d replay or accounting error: got %d want %d", i, globalQueuedBytes.Load(), want)
		}
	}
	for _, s := range peers {
		if err := applyDownAckForTest(s, s.lastDownCounter); err != nil {
			t.Fatal(err)
		}
	}
	if globalQueuedBytes.Load() != int64(fill) {
		t.Fatal("ACK did not return replay space")
	}
}

func TestDownBatchFitsReplayLimit(t *testing.T) {
	isolateDownBudget(t)
	const limit = 256 << 10
	runtimeLimits.MaxDownReplayBytes = limit
	s, recv := newTransportTestSession(t)
	defer closeSessionState(progressSID, s)
	var want, got []byte
	for i := 0; i < 4; i++ {
		payload := bytes.Repeat([]byte{byte(i)}, (64<<10)-9)
		if err := appendFrame(s, 7, frameData, payload); err != nil {
			t.Fatal(err)
		}
		want = append(want, frameForTest(7, frameData, payload)...)
	}
	// The plaintext batch fills the entire replay limit before padding.
	var ack uint64
	for seq := uint64(1); s.downBytes > 0; seq++ {
		r, err := prepareDownResponse(s, progressSID, seq, ack, limit)
		if err != nil || r.status != http.StatusOK || s.downReplayBytes > limit || seq > 4 {
			t.Fatalf("seq %d stalled: HTTP %d, %v", seq, r.status, err)
		}
		counter, plain := decryptTestDown(t, recv, progressSID, r.body)
		if len(plain)%(64<<10) != 0 {
			t.Fatal("a frame was split")
		}
		ack = counter
		got = append(got, plain...)
	}
	if !bytes.Equal(got, want) {
		t.Fatal("frame order or contents changed")
	}
	// Close the session with the last replay still unacknowledged.
}

func TestDownBudgetWaitAndSealFailurePreserveQueue(t *testing.T) {
	isolateDownBudget(t)
	s, _ := newTransportTestSession(t)
	defer closeSessionState(progressSID, s)
	if err := appendFrame(s, 7, frameData, []byte("still queued")); err != nil {
		t.Fatal(err)
	}
	queued := s.downBytes
	fill := runtimeLimits.GlobalQueuedBytes - queued
	if !reserveGlobalQueued(fill) {
		t.Fatal("could not fill queue")
	}
	before := metricsCounters.downBudgetWaits.Load()
	r, err := prepareDownResponse(s, progressSID, 1, 0, 256<<10)
	releaseGlobalQueued(fill)
	if err != nil || r.status != http.StatusNoContent || metricsCounters.downBudgetWaits.Load() != before+1 {
		t.Fatalf("missing budget wait: HTTP %d, %v", r.status, err)
	}
	if s.downBytes != queued || globalQueuedBytes.Load() != int64(queued) || s.lastDownCounter != 0 {
		t.Fatal("wait changed the queue, accounting or committed counter")
	}
	s.crypto.downCounter = ^uint64(0)
	if _, err := prepareDownResponse(s, progressSID, 2, 0, 256<<10); err == nil {
		t.Fatal("expected sealing error")
	}
	if s.downBytes != queued || globalQueuedBytes.Load() != int64(queued) || s.lastDownCounter != 0 {
		t.Fatal("sealing error changed the queue, accounting or committed counter")
	}
}
