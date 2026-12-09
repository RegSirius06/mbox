package main

import (
	"context"
	"log"
)

// SIGUSR2 is an explicit user request, not an ordinary health wake.
// The signal handler may cancel an operation but never owns a carrier.
func (t *tunnel) requestReconnect() {
	log.Print("NET stage=MBD3 code=MANUAL_RECONNECT_REQUESTED")
	t.reconnectMu.Lock()
	t.forceReconnect.Store(true)
	if t.reconnectCancel != nil {
		t.reconnectCancel()
	}
	t.reconnectMu.Unlock()
	t.pokeHealth()
}

// The single supervisor registers at most one operation at a time.
// A request made before registration cannot be lost. Finish unregisters
// before canceling, and the supervisor consumes forceReconnect at its
// existing retry gate. No new attempt runs until the old one has returned.
func (t *tunnel) bindReconnectCancel(cancel context.CancelFunc) func() {
	t.reconnectMu.Lock()
	t.reconnectCancel = cancel
	if t.forceReconnect.Load() {
		cancel()
	}
	t.reconnectMu.Unlock()
	return func() {
		t.reconnectMu.Lock()
		t.reconnectCancel = nil
		t.reconnectMu.Unlock()
		cancel()
	}
}
