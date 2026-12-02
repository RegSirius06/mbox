package main

import (
	"bytes"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync/atomic"
	"testing"
	"time"

	noise "github.com/RegSirius06/mbox/common/noise"
)

// A terminated session must not remain CONNECTED after the first authenticated
// request to the expired ID. The Android supervisor owns reconnect/retry.
func TestPassiveExpiredUPStopsCoreInsteadOfFakeConnected(t *testing.T) {
	t.Setenv("MBOX_PASSIVE_HTTPS", "1")
	t.Setenv("MBOX_QUIC_UNIX", "")
	oldBase, oldCamo := base, camouflage
	defer func() { base, camouflage = oldBase, oldCamo }()
	camouflage.UpPath = "/up/"
	camouflage.UpMaxBytes = 8192
	camouflage.BatchMinBytes = 4096
	camouflage.NoiseChunkMinBytes = 4096
	camouflage.NoiseChunkMaxBytes = 8192
	camouflage.PaddingRandomMaxBytes = 0
	key := bytes.Repeat([]byte{0x12}, 32)
	cipher, err := noise.NewCipherState(key)
	if err != nil {
		t.Fatal(err)
	}
	tun := newQueueTestTunnel()
	tun.sid = "0123456789abcdef0123456789abcdef"
	tun.crypto = &cryptoState{up: cipher}
	var hits atomic.Int32
	ts := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		hits.Add(1)
		http.NotFound(w, r) // same effective result as post-expiry Origin
	}))
	defer ts.Close()
	base = ts.URL
	tun.http = ts.Client()
	finished := make(chan struct{})
	go func() { defer close(finished); tun.uploader() }()
	if err := tun.queue(1, framePing, []byte("new application traffic")); err != nil {
		t.Fatal(err)
	}
	select {
	case failure := <-tun.fatalErr:
		if !strings.Contains(failure.Error(), "session lost: upload HTTP 404") {
			t.Fatalf("unclassified expiry: %v", failure)
		}
	case <-time.After(2 * time.Second):
		t.Fatal("expired session left a dead CONNECTED tunnel")
	}
	<-finished
	if hits.Load() != 1 {
		t.Fatalf("unexpected retry of an expired session: %d", hits.Load())
	}
}

// After the last remote DOWN frame is applied, an ACK must still leave an
// otherwise idle HTTPS tunnel. That GET must NOT trigger repeated idle polling.
func TestPassiveIdleFinalDownACKIsSentOnce(t *testing.T) {
	t.Setenv("MBOX_PASSIVE_HTTPS", "1")
	t.Setenv("MBOX_QUIC_UNIX", "")
	oldBase, oldCamo := base, camouflage
	defer func() { base, camouflage = oldBase, oldCamo }()
	camouflage.DownPath = "/down/"
	camouflage.DownMaxBytes = 8192
	camouflage.BatchMinBytes = 4096
	camouflage.Recovery.RetryMinMS = 1
	camouflage.Recovery.FailureTimeoutMS = 1000
	seen := make(chan string, 8)
	ts := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		seen <- r.URL.Query().Get("ack")
		w.WriteHeader(http.StatusNoContent)
	}))
	defer ts.Close()
	base = ts.URL
	tun := newQueueTestTunnel()
	tun.sid = "0123456789abcdef0123456789abcdef"
	tun.crypto = &cryptoState{}
	tun.downAck.Store(17)
	tun.http = ts.Client()
	done := make(chan struct{})
	go func() { defer close(done); tun.downloader() }()
	tun.downWake <- struct{}{}
	select {
	case ack := <-seen:
		if ack != "17" {
			t.Fatalf("final DOWN ack lost: %q", ack)
		}
	case <-time.After(2 * time.Second):
		t.Fatal("final ACK was not delivered")
	}
	select {
	case <-seen:
		t.Fatal("idle downloader sent unsolicited periodic GET")
	case <-time.After(120 * time.Millisecond):
	}
	close(tun.done)
	<-done
}
