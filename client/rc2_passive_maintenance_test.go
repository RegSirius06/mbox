package main

import (
	"context"
	"errors"
	"net/http"
	"sync"
	"testing"
	"time"
)

func TestRC2PassiveProofAge(t *testing.T) {
	now := mbd3WallNow().UnixNano()
	for _, tc := range []struct {
		last int64
		want bool
	}{
		{0, true},
		{now + 1, true},
		{now, false},
		{now - int64(passiveProofMaxAge) + 1, false},
		{now - int64(passiveProofMaxAge), true},
	} {
		if got := passiveProofStale(tc.last, now); got != tc.want {
			t.Fatalf("last=%d stale=%v want %v", tc.last, got, tc.want)
		}
	}
}

func TestRC2PassiveDemandCoalesces(t *testing.T) {
	inner := &tunnel{mbd3Logical: true, done: make(chan struct{}), healthWake: make(chan struct{}, 1)}
	inner.lastHealthOK.Store(mbd3WallNow().UnixNano())
	inner.passiveMaintenance.Store(true)
	inner.wakeHealthForDemand()
	if len(inner.healthWake) != 0 {
		t.Fatal("fresh proof caused a wake")
	}
	inner.lastHealthOK.Store(mbd3WallNow().Add(-2 * passiveProofMaxAge).UnixNano())
	inner.passiveMaintenance.Store(false)
	inner.wakeHealthForDemand()
	if len(inner.healthWake) != 0 {
		t.Fatal("Active changed")
	}
	inner.passiveMaintenance.Store(true)
	var wg sync.WaitGroup
	for i := 0; i < 100; i++ {
		wg.Add(1)
		go func() { defer wg.Done(); inner.wakeHealthForDemand() }()
	}
	wg.Wait()
	if len(inner.healthWake) != 1 || !inner.passiveDemandPending.Load() {
		t.Fatal("stale demand did not wake the supervisor exactly once")
	}
	<-inner.healthWake
	inner.wakeHealthForDemand()
	if len(inner.healthWake) != 0 || inner.forceReconnect.Load() || inner.recoveryWake.Load() {
		t.Fatal("ordinary demand must not force reconnect or shorten recovery backoff")
	}
}

func TestRC2PassivePongRefreshesProof(t *testing.T) {
	inner := newQueueTestTunnel()
	inner.mbd3Logical = true
	inner.passiveMaintenance.Store(true)
	inner.passiveDemandPending.Store(true)
	inner.lastHealthOK.Store(mbd3WallNow().Add(-2 * passiveProofMaxAge).UnixNano())
	result := make(chan error, 1)
	go func() { result <- inner.healthProbe(time.Second) }()
	nonce := waitHealthFrame(t, inner)
	wrong := append([]byte(nil), nonce...)
	wrong[0] ^= 1
	inner.acceptHealthPong(0, wrong)
	if !inner.passiveDemandPending.Load() || !passiveProofStale(inner.lastHealthOK.Load(), mbd3WallNow().UnixNano()) {
		t.Fatal("unauthenticated or mismatched reply refreshed proof")
	}
	inner.acceptHealthPong(0, nonce)
	if err := <-result; err != nil {
		t.Fatal(err)
	}
	if inner.passiveDemandPending.Load() || passiveProofStale(inner.lastHealthOK.Load(), mbd3WallNow().UnixNano()) {
		t.Fatal("authenticated reply did not re-arm passive demand")
	}
}

func TestRC2PassiveRecoveryPreference(t *testing.T) {
	active, passive := true, false
	for _, tc := range []struct {
		mode            *bool
		previous, avoid string
		want            bool
	}{
		{&active, "HTTPS", "", false},
		{nil, "HTTPS", "", false},
		{&passive, "", "", false},
		{&passive, "HTTPS", "", true},
		{&passive, "QUIC", "", true},
		{&passive, "QUIC", "QUIC", false},
		{&passive, "HTTPS", "HTTPS", false},
	} {
		if got := passiveRecoveryPrefersQUIC(mbd3Descriptor{Active: tc.mode}, tc.previous, tc.avoid); got != tc.want {
			t.Fatalf("previous=%s avoid=%s got %v want %v", tc.previous, tc.avoid, got, tc.want)
		}
	}
	for _, quicWorks := range []bool{false, true} {
		cs := []mbd3Candidate{{path: "QUIC", http: &http.Client{}}, {path: "HTTPS", http: &http.Client{}}}
		got, err := raceMBD3Recovery(context.Background(), cs, func(ctx context.Context, c mbd3Candidate) error {
			if c.path == "HTTPS" {
				return nil
			}
			if !quicWorks {
				return errors.New("unavailable")
			}
			select {
			case <-time.After(50 * time.Millisecond):
				return nil
			case <-ctx.Done():
				return ctx.Err()
			}
		}, "HTTPS", "HTTPS")
		want := "HTTPS"
		if quicWorks {
			want = "QUIC"
		}
		if err != nil || got.path != want {
			t.Fatalf("QUIC works=%v: got %s, %v; want %s", quicWorks, got.path, err, want)
		}
	}
}

func TestRC2PassiveExistingFlowDemand(t *testing.T) {
	inner := newQueueTestTunnel()
	inner.mbd3Logical = true
	inner.healthWake = make(chan struct{}, 1)
	inner.passiveMaintenance.Store(true)
	inner.lastHealthOK.Store(mbd3WallNow().Add(-2 * passiveProofMaxAge).UnixNano())
	if err := inner.queue(1, frameData, []byte("x")); err != nil {
		t.Fatal(err)
	}
	if len(inner.healthWake) != 1 {
		t.Fatal("existing TCP flow did not wake stale health")
	}
	<-inner.healthWake
	inner.passiveDemandPending.Store(false)
	inner.sendMBD3UDP(2, []byte("udp")) // no carrier: still wake, never bypass it
	if len(inner.healthWake) != 1 {
		t.Fatal("existing UDP demand did not wake stale health")
	}
}
