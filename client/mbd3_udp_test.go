package main

import (
	"bytes"
	"testing"
)

func TestMBD3UDPUsesOnlyCurrentCarrier(t *testing.T) {
	logical, a, b := newQueueTestTunnel(), newQueueTestTunnel(), newQueueTestTunnel()
	logical.mbd3Logical = true
	logical.udpMode = "streams"
	logical.setMBD3UDPCarrier(a)
	payload := []byte("udp-packet")
	logical.sendMBD3UDP(42, payload)
	if got := a.takeUpload(65536); !bytes.Equal(got, frame(42, frameUDPData, payload)) {
		t.Fatalf("carrier UP=%x", got)
	}
	if got := logical.takeUpload(65536); len(got) != 0 {
		t.Fatal("UDP payload entered APTCP queue")
	}
	logical.setMBD3UDPCarrier(nil)
	logical.sendMBD3UDP(42, payload)
	if len(a.takeUpload(65536)) != 0 || len(logical.takeUpload(65536)) != 0 {
		t.Fatal("queued while detached")
	}
	logical.setMBD3UDPCarrier(b)
	logical.sendMBD3UDP(42, payload)
	if got := b.takeUpload(65536); !bytes.Equal(got, frame(42, frameUDPData, payload)) {
		t.Fatal("new carrier not used")
	}
	if len(a.takeUpload(65536)) != 0 {
		t.Fatal("old carrier used")
	}
	logical.udpMode = "datagrams"
	b.mbd3Path = "HTTPS"
	logical.sendMBD3UDP(42, payload)
	if len(b.takeUpload(65536)) != 0 {
		t.Fatal("strict DATAGRAM fell back to streams")
	}
	logical.udpMode = "streams"
	// Force the physical queue's UDP admission cap. No waiting or APTCP fallback.
	b.upMu.Lock()
	b.upBytes = 64 * 1024
	b.upMu.Unlock()
	logical.sendMBD3UDP(42, payload)
	b.upMu.Lock()
	defer b.upMu.Unlock()
	if len(b.upQueues) != 0 {
		t.Fatal("UDP filled physical queue")
	}
}
