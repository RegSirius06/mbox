package main

import (
	"context"
	"errors"
	"testing"
	"time"
)

func TestRC2ReconnectPolishCancellation(t *testing.T) {
	for _, early := range []bool{false, true} {
		inner := &tunnel{healthWake: make(chan struct{}, 1)}
		if early {
			inner.requestReconnect()
		}
		ctx, cancel := context.WithCancel(context.Background())
		finish := inner.bindReconnectCancel(cancel)
		if !early {
			inner.pokeHealth()
			if ctx.Err() != nil {
				t.Fatal("ordinary traffic cancelled operation")
			}
			inner.requestReconnect()
		}
		if ctx.Err() != context.Canceled {
			t.Fatal("manual request did not cancel operation")
		}
		finish()
		if !waitMBD3Retry(context.Background(), inner, time.Minute) || inner.forceReconnect.Load() {
			t.Fatal("manual retry was not consumed")
		}
		fresh, cancelFresh := context.WithCancel(context.Background())
		finishFresh := inner.bindReconnectCancel(cancelFresh)
		if fresh.Err() != nil {
			t.Fatal("stale request cancelled a new attempt")
		}
		finishFresh()
	}
}

func TestRC2ReconnectPolishHealthCancellation(t *testing.T) {
	for _, full := range []bool{false, true} {
		inner := newQueueTestTunnel()
		inner.healthWake = make(chan struct{}, 1)
		if full {
			inner.upBytes = maxUpQueueBytes
		}
		ctx, cancel := context.WithCancel(context.Background())
		finish := inner.bindReconnectCancel(cancel)
		result := make(chan error, 1)
		go func() { result <- inner.healthProbeCarrierContext(ctx, time.Minute, nil) }()
		if !full {
			_ = waitHealthFrame(t, inner)
		} else {
			deadline := time.Now().Add(time.Second)
			for !inner.healthPending() && time.Now().Before(deadline) {
				time.Sleep(time.Millisecond)
			}
			if !inner.healthPending() {
				t.Fatal("probe did not start")
			}
		}
		inner.requestReconnect()
		select {
		case err := <-result:
			if !errors.Is(err, context.Canceled) {
				t.Fatalf("health probe returned %v", err)
			}
		case <-time.After(time.Second):
			t.Fatal("health probe ignored cancellation")
		}
		finish()
		if inner.healthPending() {
			t.Fatal("health reply left pending")
		}
	}
}
