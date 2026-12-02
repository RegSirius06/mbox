package main

import (
	"crypto/sha256"
	"log"
	"sort"
	"time"
)

const (
	sessionOpenRateTTL        = 2 * time.Minute
	maxSessionOpenRateEntries = 65536
)

// pruneSessionOpenRatesLocked bounds pre-auth identity state. Caller must hold
// sessionsMu. Security invariant: attacker-controlled identities cannot cause
// unbounded retention after their rate window is no longer useful.
func pruneSessionOpenRatesLocked(now time.Time) {
	cutoff := now.Add(-sessionOpenRateTTL)
	for key, r := range sessionOpenRates {
		if r.start.Before(cutoff) {
			delete(sessionOpenRates, key)
		}
	}
}

func getSession(id string) (*session, bool) {
	return lookupSession(id, true)
}

// Authentication must precede an activity timestamp refresh: otherwise a
// relay knowing a session ID can keep it alive forever with forged HTTP polls.
func lookupSession(id string, refresh bool) (*session, bool) {
	sessionsMu.Lock()
	s, ok := sessions[id]
	if !ok {
		sessionsMu.Unlock()
		return nil, false
	}
	clientID := s.clientID
	sessionsMu.Unlock()

	// Expiry is checked on every live HTTP transaction, not only by the
	// periodic cleanup ticker. A naturally expiring paid profile therefore
	// loses its active session on the next poll/POST without waiting a minute.
	if clientID != "" {
		p, policyOK := getClientPolicy(clientID)
		if !policyOK || !clientPolicyActive(p) || (s.mbd3 != nil && !validMBD3Policy(s.mbd3, p, policyOK)) {
			if s.mbd3 != nil {
				s.mbd3.stop(s.mbd3.rootID)
			} else {
				closeSession(id)
			}
			return nil, false
		}
	}

	s.mu.Lock()
	if s.closed {
		s.mu.Unlock()
		return nil, false
	}
	if refresh {
		s.lastSeen = time.Now()
	}
	s.mu.Unlock()
	return s, true
}

// Refresh only if it is still the same registered, live session. The caller
// must have verified the control MAC (or explicitly allowed legacy mode).
func refreshAuthenticatedSession(id string, expected *session) bool {
	sessionsMu.Lock()
	current, ok := sessions[id]
	if !ok || current != expected {
		sessionsMu.Unlock()
		return false
	}
	expected.mu.Lock()
	sessionsMu.Unlock()
	if expected.closed {
		expected.mu.Unlock()
		return false
	}
	expected.lastSeen = time.Now()
	expected.mu.Unlock()
	return true
}

func registerSession(id string, s *session) bool {
	if serverDraining.Load() {
		log.Printf("SESSION OPEN REJECT reason=draining")
		return false
	}
	type replacedSession struct {
		id string
		s  *session
	}
	var replaced []replacedSession

	sessionsMu.Lock()

	// A device identity is authenticated inside the Noise OPEN payload. During
	// hard network loss the previous session cannot send /close, so atomically
	// replace only sessions belonging to the same client+device. Legacy clients
	// have an empty deviceID and keep the original session-limit semantics.
	replaceIDs := make(map[string]struct{})
	if s.deviceID != "" && s.mbd3 == nil {
		for existingID, existing := range sessions {
			if existing.accountID == s.accountID && existing.deviceID == s.deviceID && existing.mbd3 == nil {
				replaceIDs[existingID] = struct{}{}
			}
		}
	}

	newLogical := s.mbd3 == nil || s.crypto.resumeRoot == ""
	effectiveGlobal := len(mbd3Origins)
	count := 0
	for _, m := range mbd3Origins {
		if newLogical && s.mbd3 != nil && sameMBD3Identity(s.mbd3, m) {
			if !m.bound {
				sessionsMu.Unlock()
				return false
			}
			// Old origin stays live until the replacement proves its logical bind.
			effectiveGlobal--
			continue
		}
		if m.logical.accountID == s.accountID {
			count++
		}
	}
	for existingID, e := range sessions {
		if _, replacing := replaceIDs[existingID]; replacing || e.mbd3 != nil {
			continue
		}
		effectiveGlobal++
		if e.accountID == s.accountID {
			count++
		}
	}
	if s.mbd3 != nil {
		m := s.mbd3
		if m.closed || (newLogical && mbd3Origins[m.rootID] != nil) || (!newLogical && (mbd3Origins[m.rootID] != m || !m.bound)) {
			sessionsMu.Unlock()
			return false
		}
		physical := 0
		for _, e := range sessions {
			if e.mbd3 == m {
				physical++
			}
		}
		if physical >= maxMBD3Carriers {
			sessionsMu.Unlock()
			return false
		}
	}
	if newLogical && effectiveGlobal >= runtimeLimits.MaxSessionsGlobal {
		sessionsMu.Unlock()
		log.Printf("SESSION OPEN REJECT reason=max_sessions_global client=%s", redactedClientID(s.accountID))
		return false
	}
	limit := runtimeLimits.DefaultMaxSessionsPerClient
	if p, ok := getClientPolicy(s.clientID); ok && p.MaxSessions != 0 {
		limit = p.MaxSessions
	}
	if newLogical && limit >= 0 && count >= limit {
		sessionsMu.Unlock()
		log.Printf("SESSION OPEN REJECT reason=max_sessions_per_client client=%s active=%d limit=%d", redactedClientID(s.accountID), count, limit)
		return false
	}

	key := s.clientID
	if key == "" {
		key = "legacy"
	}
	now := time.Now()
	if _, exists := sessionOpenRates[key]; !exists && len(sessionOpenRates) >= maxSessionOpenRateEntries {
		pruneSessionOpenRatesLocked(now)
		if len(sessionOpenRates) >= maxSessionOpenRateEntries {
			sessionsMu.Unlock()
			log.Printf("SESSION OPEN REJECT reason=rate_state_capacity")
			return false
		}
	}
	r := sessionOpenRates[key]
	if r.start.IsZero() || now.Sub(r.start) >= time.Minute {
		r = rateWindow{start: now}
	}
	if r.count >= runtimeLimits.MaxSessionOpensPerMinute {
		sessionsMu.Unlock()
		log.Printf("SESSION OPEN REJECT reason=session_open_rate client=%s limit=%d", redactedClientID(s.accountID), runtimeLimits.MaxSessionOpensPerMinute)
		return false
	}
	r.count++
	sessionOpenRates[key] = r

	for existingID := range replaceIDs {
		existing := sessions[existingID]
		delete(sessions, existingID)
		replaced = append(replaced, replacedSession{id: existingID, s: existing})
	}
	if s.mbd3 != nil {
		m := s.mbd3
		m.nextGeneration++
		s.mbd3CarrierID, s.mbd3Generation = id, m.nextGeneration
		if newLogical {
			mbd3Origins[m.rootID] = m
			m.activeID, m.activeGeneration = id, s.mbd3Generation
		}
	}
	sessions[id] = s
	sessionsMu.Unlock()

	for _, old := range replaced {
		log.Printf("SESSION SUPERSEDE old=%s new=%s", redactedSessionID(old.id), redactedSessionID(id))
		closeSessionState(old.id, old.s)
	}
	return true
}

func revokeUnauthorizedSessions(policies map[string]clientPolicy) {
	revokeUnauthorizedSessionsForAccounts(policies, nil)
}

// accountFilter nil means full reload; otherwise only accounts changed by an
// incremental credential transaction are inspected. Session revocation remains
// synchronous with the administrative request.
func revokeUnauthorizedSessionsForAccounts(policies map[string]clientPolicy, accountFilter map[string]struct{}) {
	type active struct {
		id       string
		last     time.Time
		clientID string
		origin   *mbd3Origin
	}
	var revoke []active
	byClient := map[string][]active{}
	sessionsMu.Lock()
	affected := func(account string) bool {
		if accountFilter == nil {
			return true
		}
		_, ok := accountFilter[account]
		return ok
	}
	for id, s := range sessions {
		if s.mbd3 != nil || !affected(s.accountID) || s.clientID == "" {
			continue
		}
		p, ok := policies[s.clientID]
		if !ok || !clientPolicyActive(p) || p.AccountID != s.accountID || sha256.Sum256(p.PSK) != s.crypto.authPSKHash {
			revoke = append(revoke, active{id: id})
			continue
		}
		s.mu.Lock()
		last := s.lastSeen
		s.mu.Unlock()
		byClient[s.accountID] = append(byClient[s.accountID], active{id: id, last: last, clientID: s.clientID})
	}
	for id, m := range mbd3Origins {
		s := m.logical
		if !affected(s.accountID) {
			continue
		}
		p, ok := policies[s.clientID]
		item := active{id: id, origin: m, clientID: s.clientID, last: m.detachedAt}
		if !validMBD3Policy(m, p, ok) {
			revoke = append(revoke, item)
			continue
		}
		if carrier := sessions[m.activeID]; carrier != nil {
			carrier.mu.Lock()
			item.last = carrier.lastSeen
			carrier.mu.Unlock()
		}
		byClient[s.accountID] = append(byClient[s.accountID], item)
	}
	for _, list := range byClient {
		limit := runtimeLimits.DefaultMaxSessionsPerClient
		if p, ok := policies[list[0].clientID]; ok && p.MaxSessions != 0 {
			limit = p.MaxSessions
		}
		if limit < 0 || len(list) <= limit {
			continue
		}
		sort.Slice(list, func(i, j int) bool { return list[i].last.Before(list[j].last) })
		revoke = append(revoke, list[:len(list)-limit]...)
	}
	sessionsMu.Unlock()
	for _, item := range revoke {
		log.Printf("SESSION REVOKE %s", redactedSessionID(item.id))
		if item.origin != nil {
			item.origin.stop(item.id)
		} else {
			closeSession(item.id)
		}
	}
}

func closeSession(id string) {
	sessionsMu.Lock()
	s, ok := sessions[id]
	if ok {
		delete(sessions, id)
		noteMBD3DetachLocked(id, s)
	}
	sessionsMu.Unlock()
	if !ok {
		return
	}
	closeSessionState(id, s)
}

func closeSessionState(id string, s *session) {
	if s == nil {
		return
	}
	s.downCommitMu.Lock()
	defer s.downCommitMu.Unlock()
	s.mu.Lock()
	if s.closed {
		s.mu.Unlock()
		return
	}
	s.closed = true
	ids := make([]uint32, 0, len(s.streams))
	for id := range s.streams {
		ids = append(ids, id)
	}
	udpIDs := make([]uint32, 0, len(s.udpFlows))
	for id := range s.udpFlows {
		udpIDs = append(udpIDs, id)
	}
	queued := s.downBytes
	// Replay accounting is ownership-based: release the exact reservation
	// attached to each entry, not an estimate or ciphertext length.
	for _, r := range s.downReplay {
		queued += r.reservedBytes
	}
	for i := range s.downFrames {
		s.downFrames[i] = nil
	}
	s.downFrames = nil
	s.downBytes = 0
	for seq, r := range s.downReplay {
		r.body = nil
		delete(s.downReplay, seq)
	}
	s.downReplayBytes = 0
	s.mu.Unlock()
	if queued > 0 {
		releaseGlobalQueued(queued)
	}
	s.closeOnce.Do(func() { close(s.done) })
	for _, streamID := range ids {
		closeStream(s, streamID, false)
	}
	for _, id := range udpIDs {
		closeUDPFlow(s, id, nil, false)
	}
	if s.mbd3Logical {
		log.Print("MBD3 code=LOGICAL_CLOSED")
	} else {
		log.Printf("SESSION CLOSE %s", redactedSessionID(id))
	}
}
