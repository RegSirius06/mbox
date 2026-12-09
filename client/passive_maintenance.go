package main

import (
	"log"
	"time"
)

const passiveProofMaxAge = 60 * time.Second

// Wall time deliberately includes device suspend. A backwards wall-clock
// change makes a proof stale, never fresh indefinitely.
func passiveProofStale(last, now int64) bool {
	return last <= 0 || now < last || now-last >= int64(passiveProofMaxAge)
}

// A new TCP/UDP demand may arrive on an already-open flow. Notify the one
// logical supervisor, at most once until another authenticated proof arrives.
// This neither creates a timer nor bypasses the existing recovery backoff.
func (t *tunnel) wakeHealthForDemand() {
	if !t.mbd3Logical || !t.passiveMaintenance.Load() || t.passiveDemandPending.Load() {
		return
	}
	select {
	case <-t.done:
		return
	default:
	}
	if !passiveProofStale(t.lastHealthOK.Load(), mbd3WallNow().UnixNano()) || t.healthPending() {
		return
	}
	if t.passiveDemandPending.CompareAndSwap(false, true) {
		log.Print("NET stage=MBD3 code=PASSIVE_DEMAND_WAKE")
		t.pokeHealth()
	}
}

// This is a soft first-recovery preference, not a blacklist. A failed
// OPEN/RESUME keeps the existing alternate-path policy and Active is unchanged.
func passiveRecoveryPrefersQUIC(d mbd3Descriptor, previous, avoid string) bool {
	return d.Active != nil && !*d.Active && previous != "" && avoid == ""
}
