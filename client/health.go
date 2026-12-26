package main

import (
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
	wakeQUICBudget     = 1500 * time.Millisecond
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
	return t.probeHealth(timeout, carrierDone, false)
}

// Only a long Android suspend can shorten an ordinary QUIC health check.
// The same timer bounds queue backpressure and waiting for the matching PONG.
func (t *tunnel) wakeAfterSuspend() {
	t.healthMu.Lock()
	if t.quicProbeTimer != nil {
		if time.Until(t.quicProbeDue) > wakeQUICBudget {
			t.quicProbeTimer.Reset(wakeQUICBudget)
			t.quicProbeDue = time.Now().Add(wakeQUICBudget)
		}
	} else if t.healthReply == nil {
		t.fastWake = true
	}
	t.healthMu.Unlock()
}

func (t *tunnel) probeHealth(timeout time.Duration, carrierDone <-chan struct{}, quic bool) error {
	var nonce [16]byte
	if _, err := rand.Read(nonce[:]); err != nil {
		return fmt.Errorf("health nonce: %w", err)
	}
	ack := make(chan struct{}, 1)
	t.healthMu.Lock()
	t.healthNonce = nonce
	t.healthReply = ack
	if quic && t.fastWake {
		timeout = min(timeout, wakeQUICBudget)
	}
	t.fastWake = false
	timer := time.NewTimer(timeout)
	if quic {
		t.quicProbeDue = time.Now().Add(timeout)
		t.quicProbeTimer = timer
	}
	t.healthMu.Unlock()
	defer func() {
		t.healthMu.Lock()
		timer.Stop()
		if t.healthReply == ack {
			t.healthReply = nil
			t.quicProbeTimer = nil
		}
		t.healthMu.Unlock()
	}()
	if err := t.queueUntil(0, framePing, nonce[:], timer.C); err != nil {
		return err
	}
	select {
	case <-ack:
		return nil
	case <-carrierDone:
		return errors.New("carrier stopped")
	case <-t.done:
		return errors.New("session terminated")
	case <-timer.C:
		return errors.New("remote authenticated ping timed out")
	}
}
