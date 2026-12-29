package main

import (
	"bytes"
	"io"
	"net"
	"testing"
	"time"

	"github.com/RegSirius06/mbox/common/flowctl"
)

func TestPeerCloseDeliversPendingDataBeforeEOF(t *testing.T) {
	tun := newTunnelState()
	tun.mbd3Logical = true
	local, app := net.Pipe()
	defer app.Close()
	defer local.Close()
	st := &localStream{conn: local, writeQ: flowctl.NewByteQueue(streamWriteQueueMaxBytes), creditWake: make(chan struct{}, 1), recvAllowance: streamInitialWindow}
	tun.streams[1] = st
	// Force DATA and CLOSE through the mux before the writer can dequeue.
	packet := append(frame(1, frameData, []byte("tail")), frame(1, frameClose, nil)...)
	if err := tun.handleFrames(packet); err != nil {
		t.Fatal(err)
	}
	tun.startLocalWriter(1, st)
	_ = app.SetReadDeadline(time.Now().Add(time.Second))
	got, err := io.ReadAll(app)
	if err != nil || !bytes.Equal(got, []byte("tail")) {
		t.Fatalf("last response lost: %q, %v", got, err)
	}
	tun.streamWG.Wait()
	if tun.activeStreams() != 0 {
		t.Fatal("stream not released after EOF")
	}
	if len(tun.takeUpload(1024)) != 0 {
		t.Fatal("credit returned after peer closed")
	}
}

func TestWindowRacingStreamCloseIsNotTunnelFailure(t *testing.T) {
	st := &localStream{creditWake: make(chan struct{}, 1)}
	st.closed.Store(true) // between handleFrames' lookup and addSendCredit
	if err := st.addSendCredit(1); err != nil || st.sendCredit != 0 {
		t.Fatalf("late WINDOW: credit=%d err=%v", st.sendCredit, err)
	}
	if err := st.addSendCredit(0); err == nil {
		t.Fatal("invalid credit accepted")
	}
	st.closed.Store(false)
	st.sendCredit = streamInitialWindow
	if err := st.addSendCredit(1); err == nil {
		t.Fatal("overflow accepted")
	}
}

// Stop must also close a stream with a blocked SOCKS read and an unconsumed tail.
func TestStopInterruptsPeerCloseDrain(t *testing.T) {
	tun := newTunnelState()
	tun.mbd3Logical = true
	local, app := net.Pipe()
	defer app.Close()
	defer local.Close()
	done := make(chan struct{})
	go func() { defer close(done); tun.handleLocal(local) }()
	id, _ := waitQueuedFrame(t, tun, frameWindow)
	if err := tun.handleFrames(frame(id, frameWindow, flowctl.EncodeWindowCredit(streamInitialWindow))); err != nil {
		t.Fatal(err)
	}
	_ = app.SetWriteDeadline(time.Now().Add(2 * time.Second))
	if _, err := app.Write([]byte{5, 1, 0, 5, 1, 0, 1, 127, 0, 0, 1, 0, 80}); err != nil {
		t.Fatal(err)
	}
	if err := tun.handleFrames(append(frame(id, frameData, []byte("tail")), frame(id, frameClose, nil)...)); err != nil {
		t.Fatal(err)
	}
	tun.fail(io.EOF)
	select {
	case <-done:
	case <-time.After(time.Second):
		t.Fatal("blocked SOCKS reader survived stop")
	}
	if tun.activeStreams() != 0 {
		t.Fatal("draining stream leaked after stop")
	}
	tun.streamWG.Wait()
}
