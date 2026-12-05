package main

import (
	"bytes"
	"context"
	"fmt"
	"net/http"
	"net/http/httptest"
	"os"
	"testing"

	"github.com/RegSirius06/mbox/common/aptcpbridge"
	"github.com/RegSirius06/mbox/common/controlmeta"
	"github.com/RegSirius06/mbox/common/noise"
	"github.com/RegSirius06/mbox/common/wire"
)

// Exercise the real UP handler, not a direct call to activateMBD3Carrier.
// A closed pipe deliberately makes post-confirmation stream allocation fail.
// The fixture starts after resume authorization with synthetic keys.
func TestMBD3RefinementAuthenticatedPromotion(t *testing.T) {
	const oldID = "0123456789abcdef0123456789abcdef"
	const sid = "1123456789abcdef0123456789abcdef"
	s, _ := newTransportTestSession(t)
	key := bytes.Repeat([]byte{0x71}, 32)
	tx, err := noise.NewCipherState(key)
	if err != nil {
		t.Fatal(err)
	}
	s.crypto.up, err = noise.NewCipherState(key)
	if err != nil {
		t.Fatal(err)
	}
	s.crypto.controlKey[0] = 0x42
	pipe := aptcpbridge.NewPipeListener()
	_ = pipe.Close()
	m := &mbd3Origin{rootID: oldID, bound: true, activeID: oldID, activeGeneration: 1, nextGeneration: 2, pipe: pipe, ctx: context.Background()}
	old := &session{mbd3: m, mbd3CarrierID: oldID, mbd3Generation: 1, done: make(chan struct{})}
	s.mbd3, s.mbd3CarrierID, s.mbd3Generation = m, sid, 2
	sessionsMu.Lock()
	oldSessions, oldOrigins := sessions, mbd3Origins
	sessions = map[string]*session{oldID: old, sid: s}
	mbd3Origins = map[string]*mbd3Origin{oldID: m}
	sessionsMu.Unlock()
	oldBase, oldCamouflage := basePath, camouflage
	basePath, camouflage.UpPath = "/refinement", "/up/"
	queuedBefore := globalQueuedBytes.Load()
	globalQueuedBytes.Store(0)
	t.Cleanup(func() {
		closeSession(sid)
		closeSession(oldID)
		sessionsMu.Lock()
		sessions, mbd3Origins = oldSessions, oldOrigins
		sessionsMu.Unlock()
		basePath, camouflage = oldBase, oldCamouflage
		globalQueuedBytes.Store(queuedBefore)
	})

	padded, err := padTransportPlaintext(frameForTest(1, frameOpen, nil))
	if err != nil {
		t.Fatal(err)
	}
	record, _, err := wire.SealNoiseRecord(tx, sid, wire.DirectionUp, 1, 0, padded, 1024, 1024, true)
	if err != nil {
		t.Fatal(err)
	}
	tag := controlmeta.Tag(s.crypto.controlKey, http.MethodPost, "UP", 1, 0, "")
	var handler http.Handler = http.HandlerFunc(handleUp)
	var relaySecret []byte
	admitted := 0
	if os.Getenv("MBOX_MBD3_HOSTILE_RELAY") == "1" {
		relaySecret = installMBD3TestRelaySecret(t)
		handler = originAuthMiddleware(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			admitted++
			handleUp(w, r)
		}))
	}
	request := func(record []byte, tag string) int {
		t.Helper()
		body, err := wire.EncodeHTTPEnvelope(record)
		if err != nil {
			t.Fatal(err)
		}
		url := fmt.Sprintf("https://relay.invalid%s%s%s?seq=1&ack=0&cmac=%s", basePath, camouflage.UpPath, sid, tag)
		w := httptest.NewRecorder()
		r := httptest.NewRequest(http.MethodPost, url, bytes.NewReader(body))
		if relaySecret != nil {
			if err := signMBD3TestRelayRequest(r, relaySecret, body); err != nil {
				t.Fatal(err)
			}
		}
		before := admitted
		handler.ServeHTTP(w, r)
		if relaySecret != nil && admitted != before+1 {
			t.Fatal("request rejected before reaching the inner authentication gate")
		}
		return w.Code
	}
	assertState := func(g uint64, id string, counter uint64) {
		t.Helper()
		sessionsMu.Lock()
		gotG, gotID := m.activeGeneration, m.activeID
		sessionsMu.Unlock()
		s.crypto.mu.Lock()
		gotCounter := s.crypto.lastUpCounter
		s.crypto.mu.Unlock()
		if gotG != g || gotID != id || gotCounter != counter {
			t.Fatalf("generation=%d active=%q counter=%d; want %d/%q/%d", gotG, gotID, gotCounter, g, id, counter)
		}
	}
	if status := request(record, "invalid"); status != http.StatusNotFound {
		t.Fatalf("invalid control MAC: HTTP %d", status)
	}
	assertState(1, oldID, 0)
	tampered := append([]byte(nil), record...)
	tampered[len(tampered)-1] ^= 1
	if status := request(tampered, tag); status != http.StatusNotFound {
		t.Fatalf("invalid AEAD: HTTP %d", status)
	}
	assertState(1, oldID, 0)
	if status := request(record, tag); status != http.StatusOK && status != http.StatusNoContent {
		t.Fatalf("authenticated UP: HTTP %d", status)
	}
	assertState(2, sid, 1)
	select {
	case <-old.done:
	default:
		t.Fatal("old carrier not closed")
	}
	if status := request(record, tag); status != http.StatusOK && status != http.StatusNoContent {
		t.Fatalf("cached retry: HTTP %d", status)
	}
	assertState(2, sid, 1)
}
