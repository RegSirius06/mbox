package main

import (
    "testing"
    "time"
)

// A passive client is expected to lose the Origin session after five minutes.
// The scheduler must reclaim its resources without periodic client keepalives;
// a fresh, separately authenticated OPEN is then required on recovery.
func TestPassiveIdleExpiryReclaimsSessionAndRejectsOldID(t *testing.T) {
    now := time.Now()
    id := "expired-id"
    expired := &session{
        streams: make(map[uint32]*stream), udpFlows: make(map[uint32]*udpFlow),
        done: make(chan struct{}), upCache: make(map[uint64]cachedUpResponse),
        downReplay: make(map[uint64]cachedDownResponse),
        downReqSeen: make(map[uint64]struct{}), lastSeen: now.Add(-6*time.Minute),
    }
    healthy := &session{
        streams: make(map[uint32]*stream), udpFlows: make(map[uint32]*udpFlow),
        done: make(chan struct{}), upCache: make(map[uint64]cachedUpResponse),
        downReplay: make(map[uint64]cachedDownResponse),
        downReqSeen: make(map[uint64]struct{}), lastSeen: now.Add(-2*time.Minute),
    }
    sessionsMu.Lock()
    old := sessions
    sessions = map[string]*session{id: expired, "fresh-id": healthy}
    sessionsMu.Unlock()
    defer func() {
        sessionsMu.Lock(); sessions = old; sessionsMu.Unlock()
    }()
    expireSessionsAt(now)
    if _,ok := lookupSession(id, false); ok { t.Fatal("expired session incorrectly accepted") }
    select {
    case <-expired.done: // expected: released on idle expiry
    default: t.Fatal("expired session was not closed")
    }
    if _,ok := lookupSession("fresh-id", false); !ok { t.Fatal("healthy session incorrectly expired") }
    select {
    case <-healthy.done: t.Fatal("healthy session closed")
    default:
    }
    closeSession("fresh-id")
}
