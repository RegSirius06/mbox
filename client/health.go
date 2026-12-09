package main

import (
	"context"
	"crypto/rand"
	"crypto/subtle"
	"errors"
	"fmt"
	"time"
)

// framePing is already echoed by beta.4 servers inside the authenticated
// Noise channel. Stream ID zero is reserved for this connection-level probe.
// Neither the HTTP status nor the local SOCKS listener proves session health.
const (
	healthIdleInterval = 90 * time.Second
	healthTimeout      = 10 * time.Second
)

func (t *tunnel) pokeHealth() {
	if t.healthWake == nil {
		return
	}
	select {
	case t.healthWake <- struct{}{}:
	default:
	}
}

// An authenticated ping may be awaiting a DOWN record even with no streams.
func (t *tunnel) healthPending() bool {
	t.healthMu.Lock()
	defer t.healthMu.Unlock()
	return t.healthReply != nil
}

// Application traffic wakes only the logical health worker, never a carrier.
func (t *tunnel) wakeHealthForTraffic() {
	if t.mbd3Logical && !t.healthPending() {
		t.pokeHealth()
	}
}

// Only the current physical carrier may wake its logical health worker.
func (t *tunnel) wakeMBD3HealthOnFailure() {
	if inner := t.mbd3UDPLogical.Load(); inner != nil && inner.mbd3UDPCarrier.Load() == t && !inner.healthPending() {
		inner.pokeHealth()
	}
}

func (t *tunnel) acceptHealthPong(id uint32, payload []byte) {
	if id != 0 || len(payload) != 16 {
		return
	}
	t.healthMu.Lock()
	defer t.healthMu.Unlock()
	if t.healthReply != nil && subtle.ConstantTimeCompare(payload, t.healthNonce[:]) == 1 {
		select {
		case t.healthReply <- struct{}{}:
		default:
		}
	}
}

func (t *tunnel) healthProbe(timeout time.Duration) error { return t.healthProbeCarrier(timeout, nil) }
func (t *tunnel) healthProbeCarrier(timeout time.Duration, carrierDone <-chan struct{}) error {
	return t.healthProbeCarrierContext(context.Background(), timeout, carrierDone)
}

func (t *tunnel) healthProbeCarrierContext(ctx context.Context, timeout time.Duration, carrierDone <-chan struct{}) error {
	if err := ctx.Err(); err != nil {
		return err
	}
	var nonce [16]byte
	if _, err := rand.Read(nonce[:]); err != nil {
		return fmt.Errorf("health nonce: %w", err)
	}
	ack := make(chan struct{}, 1)
	t.healthMu.Lock()
	t.healthNonce = nonce
	t.healthReply = ack
	t.healthMu.Unlock()
	defer func() {
		t.healthMu.Lock()
		if t.healthReply == ack {
			t.healthReply = nil
		}
		t.healthMu.Unlock()
	}()
	timer := time.NewTimer(timeout)
	defer timer.Stop()
	if err := t.queueUntilContext(ctx, 0, framePing, nonce[:], timer.C); err != nil {
		return err
	}
	select {
	case <-ctx.Done():
		return ctx.Err()
	case <-ack:
		if err := ctx.Err(); err != nil {
			return err
		}
		if t.mbd3Logical {
			t.lastHealthOK.Store(mbd3WallNow().UnixNano())
			t.passiveDemandPending.Store(false)
		}
		return nil
	case <-carrierDone:
		return errors.New("carrier stopped")
	case <-t.done:
		return errors.New("session terminated")
	case <-timer.C:
		return errors.New("remote authenticated ping timed out")
	}
}
