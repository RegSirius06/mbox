package main

import (
	"crypto/rand"
	"crypto/subtle"
	"errors"
	"fmt"
	"log"
	"os"
	"time"
)

// framePing is already echoed by beta.4 servers inside the authenticated
// Noise channel. Stream ID zero is reserved for this connection-level probe.
// Neither the HTTP status nor the local SOCKS listener proves session health.
const (
	healthActiveInterval = 30 * time.Second
	healthIdleInterval   = 90 * time.Second
	healthTimeout        = 10 * time.Second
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

// Passive HTTPS must leave its idle health wait on real application traffic,
// not only on an Android screen-on signal. QUIC keeps its existing schedule.
func (t *tunnel) wakeHealthForTraffic() {
	if (t.mbd3Logical || (os.Getenv("MBOX_PASSIVE_HTTPS") == "1" && os.Getenv("MBOX_QUIC_UNIX") == "")) && !t.healthPending() {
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

func (t *tunnel) healthLoop() {
	// The authenticated OPEN is followed by one initial liveness probe.
	// Once HTTPS is fully idle, no timeout or keepalive is scheduled.
	probed := false
	for {
		if probed && os.Getenv("MBOX_PASSIVE_HTTPS") == "1" &&
			os.Getenv("MBOX_QUIC_UNIX") == "" && t.activeStreams() == 0 {
			if !waitForPassiveIdle(t.done, t.healthWake) {
				return
			}
		}
		if err := t.healthProbe(healthTimeout); err != nil {
			select {
			case <-t.done:
				return
			default:
				t.fail(coreFailure{"HEALTH", fmt.Errorf("MBox liveness: %w", err)})
				return
			}
		}
		// A bounded authenticated check also gives Android positive evidence
		// after wake-up. No public website probes or local-port shortcuts.
		log.Print("NET stage=MBOX_HEALTH code=OK")
		t.logStats()
		probed = true
		if os.Getenv("MBOX_PASSIVE_HTTPS") == "1" && os.Getenv("MBOX_QUIC_UNIX") == "" && t.activeStreams() == 0 {
			continue
		}
		interval := healthIdleInterval
		if t.activeStreams() > 0 {
			interval = healthActiveInterval
		}
		timer := time.NewTimer(jitterDuration(interval, 30))
		select {
		case <-t.done:
			timer.Stop()
			return
		case <-t.healthWake:
			if !timer.Stop() {
				select {
				case <-timer.C:
				default:
				}
			}
		case <-timer.C:
		}
	}
}
