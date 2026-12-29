package main

import (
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
// must have verified the control MAC.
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
	if s == nil || s.mbd3 == nil || s.crypto == nil || s.clientID == "" {
		return false
	}
	sessionsMu.Lock()
	newLogical := s.crypto.resumeRoot == ""
	replacing := false
	effectiveGlobal := len(mbd3Origins)
	count := 0
	for _, m := range mbd3Origins {
		if m.closed {
			effectiveGlobal--
			continue
		}
		if newLogical && sameMBD3Identity(s.mbd3, m) {
			if !m.bound {
				metricsCounters.openPendingRejects.Add(1)
				sessionsMu.Unlock()
				return false
			}
			// Old origin stays live until the replacement proves its logical bind.
			replacing = true
			effectiveGlobal--
			continue
		}
		if m.logical.accountID == s.accountID {
			count++
		}
	}
	m := s.mbd3
	// The old origin may have stopped since the smaller reservation was made.
	if newLogical && m.replacementOnly && !replacing {
		metricsCounters.openBufferRejects.Add(1)
		sessionsMu.Unlock()
		return false
	}
	// Do not overwrite another live carrier or wrap its generation number.
	if sessions[id] != nil || m.nextGeneration == ^uint64(0) {
		sessionsMu.Unlock()
		return false
	}
	if m.closed || (newLogical && mbd3Origins[m.rootID] != nil) || (!newLogical && (mbd3Origins[m.rootID] != m || !m.bound)) {
		sessionsMu.Unlock()
		return false
	}
	physical := 0
	var stale *session
	var staleID string
	// A healthy standby polls every 20 seconds. Only reclaim an idle
	// candidate when all slots are taken and a verified resume needs one.
	cutoff := time.Now().Add(-time.Minute)
	for sid, e := range sessions {
		if e.mbd3 != m {
			continue
		}
		physical++
		if sid != m.activeID && !newLogical {
			e.mu.Lock()
			last := e.lastSeen
			e.mu.Unlock()
			if last.Before(cutoff) {
				stale, staleID, cutoff = e, sid, last
			}
		}
	}
	if physical >= maxMBD3Carriers && stale == nil {
		metricsCounters.openCarrierRejects.Add(1)
		sessionsMu.Unlock()
		return false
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

	m.nextGeneration++
	s.mbd3CarrierID, s.mbd3Generation = id, m.nextGeneration
	if newLogical {
		mbd3Origins[m.rootID] = m
		m.activeID, m.activeGeneration = id, s.mbd3Generation
	}
	if physical >= maxMBD3Carriers {
		delete(sessions, staleID)
	}
	sessions[id] = s
	sessionsMu.Unlock()
	if physical >= maxMBD3Carriers {
		closeSessionState(staleID, stale)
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
	for id, m := range mbd3Origins {
		s := m.logical
		if m.closed || !affected(s.accountID) {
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
		// An unconfirmed OPEN must never displace a bound session on reload.
		sort.Slice(list, func(i, j int) bool {
			if list[i].origin.bound != list[j].origin.bound {
				return !list[i].origin.bound
			}
			return list[i].last.Before(list[j].last)
		})
		revoke = append(revoke, list[:len(list)-limit]...)
	}
	// Prevent a concurrent bind from promoting a candidate selected above
	// and tearing down its predecessor while stop waits for the registry.
	for _, item := range revoke {
		item.origin.closed = true
	}
	sessionsMu.Unlock()
	for _, item := range revoke {
		log.Printf("SESSION REVOKE %s", redactedSessionID(item.id))
		item.origin.stop(item.id)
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
