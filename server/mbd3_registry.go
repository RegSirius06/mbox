package main

import (
	"crypto/hmac"
	"crypto/sha256"
	"time"

	"github.com/RegSirius06/mbox/common/mbd3"
)

// All registry and generation fields are protected by sessionsMu. A logical
// origin counts as one session even when it has no carrier or two candidates.
var mbd3Origins = map[string]*mbd3Origin{}

const maxMBD3Carriers = 3

func sameMBD3Identity(a, b *mbd3Origin) bool {
	x, y := a.logical.crypto, b.logical.crypto
	return x.clientID == y.clientID && x.accountID == y.accountID && x.deviceID == y.deviceID && x.egressID == y.egressID && x.authPSKHash == y.authPSKHash
}

// A fresh logical session may replace a same-device old origin, but only
// after completing the APTCP binding. A replayed Noise OPEN alone cannot
// terminate the working logical connection.
func markMBD3Bound(m *mbd3Origin) bool {
	sessionsMu.Lock()
	if m.closed || mbd3Origins[m.rootID] != m {
		sessionsMu.Unlock()
		return false
	}
	m.bound = true
	var replaced []*mbd3Origin
	for _, old := range mbd3Origins {
		if old != m && sameMBD3Identity(m, old) {
			old.closed = true // A concurrent policy reload must count only the new origin.
			replaced = append(replaced, old)
		}
	}
	sessionsMu.Unlock()
	for _, old := range replaced {
		old.stop(old.rootID)
	}
	return true
}

func findMBD3Resume(s *session) *mbd3Origin {
	sessionsMu.Lock()
	defer sessionsMu.Unlock()
	m := mbd3Origins[s.crypto.resumeRoot]
	if m == nil || !m.bound || m.closed || (!m.detachedAt.IsZero() && time.Since(m.detachedAt) >= mbd3.SessionTimeout) {
		return nil
	}
	root := m.logical.crypto
	if root.clientID != s.crypto.clientID || root.accountID != s.crypto.accountID ||
		root.deviceID != s.crypto.deviceID || root.egressID != s.crypto.egressID ||
		root.authPSKHash != s.crypto.authPSKHash || m.logical.upstreamAddr != s.upstreamAddr {
		return nil
	}
	if !hmac.Equal(s.crypto.resumeProof[:], mbd3.ResumeProof(root.controlKey, m.rootID, s.crypto.resumeEphemeral[:])) {
		return nil
	}
	return m
}

// activateMBD3Carrier is called with m.activateMu held across the physical
// OPEN/dial. Preparing/authenticating a candidate does not change the active
// carrier. An older generation can never supersede a newer active carrier.
func activateMBD3Carrier(s *session) bool {
	m := s.mbd3
	sessionsMu.Lock()
	if m.closed || mbd3Origins[m.rootID] != m || sessions[s.mbd3CarrierID] != s || s.mbd3Generation < m.activeGeneration {
		sessionsMu.Unlock()
		return false
	}
	// Lower generations can no longer activate. Abandoned candidates
	// must not occupy a slot until the regular session expiry.
	var retired []*session
	if s.mbd3Generation > m.activeGeneration {
		for id, peer := range sessions {
			if peer.mbd3 == m && peer.mbd3Generation < s.mbd3Generation {
				delete(sessions, id)
				retired = append(retired, peer)
			}
		}
	}
	m.activeID, m.activeGeneration = s.mbd3CarrierID, s.mbd3Generation
	m.detachedAt = time.Time{}
	sessionsMu.Unlock()
	for _, peer := range retired {
		closeSessionState(peer.mbd3CarrierID, peer)
	}
	return true
}

// Caller holds sessionsMu; removed carrier is no longer a valid generation.
func noteMBD3DetachLocked(id string, s *session) {
	if m := s.mbd3; m != nil && m.activeID == id {
		m.activeID = ""
		m.detachedAt = time.Now()
	}
}

func closeMBD3Explicit(id string, s *session) {
	m := s.mbd3
	m.activateMu.Lock()
	defer m.activateMu.Unlock()
	sessionsMu.Lock()
	active := !m.closed && m.activeID == id && sessions[id] == s
	sessionsMu.Unlock()
	if active {
		m.stop(m.rootID)
	} else {
		closeSession(id)
	}
}

func validMBD3Policy(m *mbd3Origin, p clientPolicy, ok bool) bool {
	c := m.logical.crypto
	return ok && clientPolicyActive(p) && p.AccountID == c.accountID && sha256.Sum256(p.PSK) == c.authPSKHash
}

func expireMBD3Origins(now time.Time) {
	sessionsMu.Lock()
	var expired []*mbd3Origin
	for _, m := range mbd3Origins {
		p, ok := getClientPolicy(m.logical.clientID)
		if !validMBD3Policy(m, p, ok) || (!m.detachedAt.IsZero() && now.Sub(m.detachedAt) >= mbd3.SessionTimeout) {
			m.closed = true // fence pending activations before releasing sessionsMu
			expired = append(expired, m)
		}
	}
	sessionsMu.Unlock()
	for _, m := range expired {
		m.stop(m.rootID)
	}
}

func closeAllMBD3Origins() {
	sessionsMu.Lock()
	all := make([]*mbd3Origin, 0, len(mbd3Origins))
	for _, m := range mbd3Origins {
		all = append(all, m)
	}
	sessionsMu.Unlock()
	for _, m := range all {
		m.stop(m.rootID)
	}
}
