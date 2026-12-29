package main

import (
	"bytes"
	"io"
	"net"
	"testing"
	"time"

	"github.com/RegSirius06/mbox/common/flowctl"
)

func TestQueuePressureIsolatesLogicalStreams(t *testing.T) {
	isolateDownBudget(t)
	before := totalStreams.Load()
	s := &session{mbd3Logical: true, streams: make(map[uint32]*stream), done: make(chan struct{})}
	defer closeSessionState("test", s)
	var peer net.Conn
	for id := uint32(1); id <= 3; id++ {
		a, b := net.Pipe()
		defer b.Close()
		if id == 2 {
			peer = b
		}
		s.streams[id] = &stream{conn: a, writeQ: flowctl.NewByteQueue(streamWriteQueueMaxBytes),
			recvAllowance: streamInitialWindow, sendCredit: streamInitialWindow, creditWake: make(chan struct{}, 1)}
		totalStreams.Add(1)
	}
	// Application DATA no longer fits. Control frames and their enclosing
	// physical DATA must still be able to reach the client.
	fill := runtimeLimits.GlobalQueuedBytes - downOverheadReserve() - maxFramePayload - 1024
	if !reserveGlobalQueued(fill) {
		t.Fatal("could not apply pressure")
	}
	if err := handleFrame(s, 1, frameData, []byte("up")); err != nil {
		t.Fatalf("UP congestion killed the mux: %v", err)
	}
	go func() {
		defer peer.Close()
		_, _ = peer.Write([]byte("down"))
	}()
	streamReader(s, 2, s.streams[2])
	want := append(frameForTest(1, frameClose, nil), frameForTest(2, frameClose, nil)...)
	s.mu.Lock()
	batch := popDownBatchLocked(s, 1024)
	s.mu.Unlock()
	if !bytes.Equal(batch, want) || totalStreams.Load() != before+1 {
		t.Fatalf("unexpected close notifications: %x", batch)
	}
	carrier := &session{mbd3: &mbd3Origin{}, done: make(chan struct{})}
	defer closeSessionState("carrier", carrier)
	if err := appendFrame(carrier, 1, frameData, batch); err != nil {
		t.Fatalf("physical carrier blocked: %v", err)
	}
	releaseGlobalQueued(fill)
	if err := handleFrame(s, 3, frameData, []byte("still alive")); err != nil || s.streams[3] == nil {
		t.Fatalf("unrelated stream lost: %v", err)
	}
}

func TestLogicalCloseFlushesAcceptedData(t *testing.T) {
	before, streamsBefore := globalQueuedBytes.Load(), totalStreams.Load()
	a, b := net.Pipe()
	defer b.Close()
	b.SetReadDeadline(time.Now().Add(2 * time.Second))
	st := &stream{conn: a, writeQ: flowctl.NewByteQueue(streamWriteQueueMaxBytes), recvAllowance: streamInitialWindow, creditWake: make(chan struct{}, 1)}
	s := &session{mbd3Logical: true, streams: map[uint32]*stream{1: st}, done: make(chan struct{}), downReady: make(chan struct{}, 1)}
	totalStreams.Add(1)
	defer closeSessionState("test", s)
	// Deliver DATA and CLOSE before the writer has had a chance to run.
	if err := parseFrames(s, append(frameForTest(1, frameData, []byte("last bytes")), frameForTest(1, frameClose, nil)...)); err != nil {
		t.Fatal(err)
	}
	done := make(chan struct{})
	go func() { defer close(done); streamWriter(s, 1, st) }()
	got, err := io.ReadAll(b)
	if err != nil || string(got) != "last bytes" {
		t.Fatalf("got %q, err %v", got, err)
	}
	<-done
	if globalQueuedBytes.Load() != before || totalStreams.Load() != streamsBefore || len(s.streams) != 0 {
		t.Fatal("stream resources leaked")
	}
	if err := st.addSendCredit(1); err != nil {
		t.Fatalf("late WINDOW after concurrent close became fatal: %v", err)
	}
}

func TestSessionAbortClosesDrainingStream(t *testing.T) {
	before, streamsBefore := globalQueuedBytes.Load(), totalStreams.Load()
	a, b := net.Pipe()
	defer b.Close()
	st := &stream{conn: a, writeQ: flowctl.NewByteQueue(streamWriteQueueMaxBytes), recvAllowance: streamInitialWindow, creditWake: make(chan struct{}, 1)}
	s := &session{mbd3Logical: true, streams: map[uint32]*stream{1: st}, done: make(chan struct{}), downReady: make(chan struct{}, 1)}
	totalStreams.Add(1)
	defer closeSessionState("test", s)
	if err := handleFrame(s, 1, frameData, []byte("pending")); err != nil {
		t.Fatal(err)
	}
	if err := handleFrame(s, 1, frameClose, nil); err != nil {
		t.Fatal(err)
	}
	done := make(chan struct{})
	go func() { defer close(done); streamWriter(s, 1, st) }()
	closeSessionState("test", s)
	select {
	case <-done:
	case <-time.After(time.Second):
		t.Fatal("session teardown left writer blocked")
	}
	b.SetReadDeadline(time.Now().Add(time.Second))
	if _, err := b.Read(make([]byte, 1)); err != io.EOF {
		t.Fatalf("stream socket not closed: %v", err)
	}
	if globalQueuedBytes.Load() != before || totalStreams.Load() != streamsBefore {
		t.Fatal("stream resources leaked")
	}
}
