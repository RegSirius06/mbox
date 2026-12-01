package main

// Only the registered, active, authenticated physical carrier may deliver
// payload for the bound logical association. Candidate OPENs are not enough.
func activeMBD3UDPLogical(s *session) *session {
	sessionsMu.Lock()
	defer sessionsMu.Unlock()
	m := s.mbd3
	if m == nil || m.closed || !m.bound || mbd3Origins[m.rootID] != m || m.activeID != s.mbd3CarrierID || sessions[m.activeID] != s {
		return nil
	}
	return m.logical
}

func (s *session) sendMBD3UDP(id uint32, payload []byte, f *udpFlow) {
	m := s.mbd3UDPOrigin
	sessionsMu.Lock()
	var outer *session
	if !m.closed && m.bound && mbd3Origins[m.rootID] == m {
		outer = sessions[m.activeID]
	}
	sessionsMu.Unlock()
	if outer == nil || outer.mbd3 != m {
		return
	}
	s.mu.Lock()
	valid := !s.closed && s.udpFlows[id] == f && !f.closed.Load()
	s.mu.Unlock()
	if !valid {
		return
	}
	if outer.datagramLane.Load().Offer(id, payload) {
		return
	}
	if f.datagramOnly {
		return
	}
	// Existing bounded physical DOWN queue. Never replay on a new carrier.
	_ = appendFrame(outer, id, frameUDPData, payload)
}
