package main

import (
	"bytes"
	"testing"
	"time"
)

// Even if an operator accidentally leaves a historical server.upstream,
// a session without an authenticated exit is not allowed to dial it.
func TestTCPStreamWithoutSessionExitFailsClosed(t *testing.T) {
	oldFallback, oldQuota := socksAddr, totalStreams.Load()
	socksAddr = "127.0.0.1:9"
	totalStreams.Store(0)
	defer func() { socksAddr = oldFallback; totalStreams.Store(oldQuota) }()
	s, _ := newTransportTestSession(t)
	s.lastSeen = time.Now()
	if err := handleFrame(s, 1, frameOpen, nil); err != nil {
		t.Fatal(err)
	}
	if totalStreams.Load() != 0 {
		t.Fatal("missing egress reserved a TCP stream")
	}
	if len(s.streams) != 0 {
		t.Fatal("missing egress created a TCP stream")
	}
	if len(s.downFrames) == 0 {
		t.Fatal("missing egress did not report an error")
	}
	if !bytes.Contains(s.downFrames[0], []byte("egress not configured")) {
		t.Fatal("wrong stream failure")
	}
}

func TestUDPAssociationWithoutExitFailsClosed(t *testing.T) {
	prior := enableUDPLabServer
	enableUDPLabServer = true
	defer func() { enableUDPLabServer = prior }()
	s := newUDPFlowTestSession(t)
	s.upstreamAddr = ""
	if err := handleFrame(s, 42, frameUDPOpen, nil); err != nil {
		t.Fatal(err)
	}
	deadline := time.Now().Add(time.Second)
	for time.Now().Before(deadline) {
		s.mu.Lock()
		_, exists := s.udpFlows[42]
		s.mu.Unlock()
		if !exists {
			return
		}
		time.Sleep(time.Millisecond)
	}
	t.Fatal("unrouted UDP flow did not close")
}
