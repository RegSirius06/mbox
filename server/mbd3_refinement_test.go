package main

import "testing"

// The abstract ResumeActivated event is the first promotion of a generation,
// not every successful call of activateMBD3Carrier. Exercise the real registry
// and close/detach paths, including a stale candidate after replacement.
func TestMBD3RefinementActivationProjection(t *testing.T) {
	m := &mbd3Origin{rootID: "refinement-root", bound: true, activeGeneration: 1, nextGeneration: 3}
	a := &session{mbd3: m, mbd3CarrierID: "refinement-a", mbd3Generation: 2, done: make(chan struct{})}
	b := &session{mbd3: m, mbd3CarrierID: "refinement-b", mbd3Generation: 3, done: make(chan struct{})}
	sessionsMu.Lock()
	oldOrigins, oldSessions := mbd3Origins, sessions
	mbd3Origins = map[string]*mbd3Origin{m.rootID: m}
	sessions = map[string]*session{a.mbd3CarrierID: a, b.mbd3CarrierID: b}
	sessionsMu.Unlock()
	t.Cleanup(func() {
		sessionsMu.Lock()
		mbd3Origins, sessions = oldOrigins, oldSessions
		sessionsMu.Unlock()
	})

	promotions := 0
	activate := func(s *session, wantOK bool, wantGeneration uint64, wantID string) {
		t.Helper()
		m.activateMu.Lock()
		sessionsMu.Lock()
		before := m.activeGeneration
		sessionsMu.Unlock()
		ok := activateMBD3Carrier(s)
		sessionsMu.Lock()
		after, id := m.activeGeneration, m.activeID
		sessionsMu.Unlock()
		m.activateMu.Unlock()
		if ok != wantOK || after != wantGeneration || id != wantID || after < before {
			t.Fatalf("activation: ok=%v generation=%d id=%q; want %v/%d/%q", ok, after, id, wantOK, wantGeneration, wantID)
		}
		if after > before {
			if !ok {
				t.Fatal("rejected activation changed generation")
			}
			promotions++
		}
	}
	activate(a, true, 2, a.mbd3CarrierID)
	activate(a, true, 2, a.mbd3CarrierID)
	activate(b, true, 3, b.mbd3CarrierID)
	activate(a, false, 3, b.mbd3CarrierID)
	activate(b, true, 3, b.mbd3CarrierID)
	select {
	case <-a.done:
	default:
		t.Fatal("displaced carrier not closed")
	}
	closeSession(b.mbd3CarrierID)
	activate(b, false, 3, "")
	activate(a, false, 3, "")
	if promotions != 2 {
		t.Fatalf("got %d distinct promotions, want 2", promotions)
	}
}
