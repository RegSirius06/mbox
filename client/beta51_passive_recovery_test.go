package main

import (
	"net/http"
	"net/http/httptest"
	"sync/atomic"
	"testing"
	"time"
)

func passiveRecoveryTestTunnel(t *testing.T, handler http.HandlerFunc) *tunnel {
	t.Helper()
	t.Setenv("MBOX_PASSIVE_HTTPS", "1")
	t.Setenv("MBOX_QUIC_UNIX", "")
	oldBase, oldCamo := base, camouflage
	t.Cleanup(func() { base, camouflage = oldBase, oldCamo })
	camouflage.DownPath = "/down/"
	camouflage.DownMaxBytes = 8192
	camouflage.BatchMinBytes = 4096
	camouflage.Timing.ActiveMinMS = 10
	camouflage.Timing.ActiveMaxMS = 10
	camouflage.Recovery.RetryMinMS = 10
	camouflage.Recovery.RetryMaxMS = 20
	camouflage.Recovery.FailureTimeoutMS = 1000
	ts := httptest.NewServer(handler)
	t.Cleanup(ts.Close)
	base = ts.URL
	tun := newQueueTestTunnel()
	tun.sid = "0123456789abcdef0123456789abcdef"
	tun.crypto = &cryptoState{}
	tun.http = ts.Client()
	return tun
}

func TestBeta51PassiveHealthPendingKeepsDownResponsive(t *testing.T) {
	seen := make(chan string, 32)
	var hits atomic.Int32
	releaseSecond := make(chan struct{})
	tun := passiveRecoveryTestTunnel(t, func(w http.ResponseWriter, r *http.Request) {
		n := hits.Add(1)
		select {
		case seen <- r.URL.RawQuery:
		default:
		}
		if n == 2 {
			<-releaseSecond
		}
		w.WriteHeader(http.StatusNoContent)
	})
	defer func() {
		select {
		case <-releaseSecond:
		default:
			close(releaseSecond)
		}
	}()
	// Simulate the outstanding authenticated probe without an application stream.
	tun.healthReply = make(chan struct{}, 1)
	done := make(chan struct{})
	// Only a single event: the second GET must not depend on a new wake.
	tun.downWake <- struct{}{}
	go func() { defer close(done); tun.downloader() }()
	defer func() {
		select {
		case <-releaseSecond:
		default:
			close(releaseSecond)
		}
		select {
		case <-tun.done:
		default:
			close(tun.done)
		}
		<-done
	}()
	for i := 0; i < 2; i++ {
		select {
		case <-seen:
		case <-time.After(time.Second):
			t.Fatal("pending health probe stalled DOWN")
		}
	}
	tun.healthMu.Lock()
	tun.healthReply = nil
	tun.healthMu.Unlock()
	// Release the in-flight response only after the pending probe is cleared.
	close(releaseSecond)
	select {
	case <-seen:
		t.Fatal("DOWN keeps polling with no streams or probe")
	case <-time.After(150 * time.Millisecond):
	}
}

func TestBeta51DownRetries408And429WithSameSignedRequest(t *testing.T) {
	seen := make(chan string, 8)
	var hits atomic.Int32
	tun := passiveRecoveryTestTunnel(t, func(w http.ResponseWriter, r *http.Request) {
		n := hits.Add(1)
		seen <- r.URL.RawQuery
		switch n {
		case 1:
			w.WriteHeader(http.StatusRequestTimeout)
		case 2:
			w.WriteHeader(http.StatusTooManyRequests)
		default:
			w.WriteHeader(http.StatusNoContent)
		}
	})
	done := make(chan struct{})
	go func() { defer close(done); tun.downloader() }()
	defer func() {
		select {
		case <-tun.done:
		default:
			close(tun.done)
		}
		<-done
	}()
	tun.downWake <- struct{}{}
	var first string
	for i := 0; i < 3; i++ {
		select {
		case q := <-seen:
			if i == 0 {
				first = q
			} else if q != first {
				t.Fatal("retry changed authenticated request")
			}
		case err := <-tun.fatalErr:
			t.Fatalf("transient response killed tunnel: %v", err)
		case <-time.After(time.Second):
			t.Fatal("transient response was not retried")
		}
	}
}

func TestBeta51TrafficWakesOnlyPassiveHTTPSHealth(t *testing.T) {
	tun := newQueueTestTunnel()
	tun.healthWake = make(chan struct{}, 1)
	t.Setenv("MBOX_PASSIVE_HTTPS", "1")
	t.Setenv("MBOX_QUIC_UNIX", "")
	tun.wakeHealthForTraffic()
	select {
	case <-tun.healthWake:
	default:
		t.Fatal("traffic failed to wake health")
	}
	t.Setenv("MBOX_QUIC_UNIX", "test.sock")
	tun.wakeHealthForTraffic()
	select {
	case <-tun.healthWake:
		t.Fatal("changed QUIC health policy")
	default:
	}
}
