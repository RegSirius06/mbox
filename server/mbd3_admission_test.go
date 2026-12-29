package main

import (
	"bytes"
	"context"
	"crypto/rand"
	"crypto/sha256"
	"fmt"
	"io"
	"log"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"testing"
	"time"

	aptcp "github.com/Doctorgth/ptcp_go"
	"github.com/RegSirius06/mbox/common/mbd3"
	"github.com/RegSirius06/mbox/common/noise"
	"github.com/RegSirius06/mbox/common/wire"
)

func TestMBD3ReplacementAtBufferLimit(t *testing.T) {
	oldLog := log.Writer()
	log.SetOutput(mbd3.SafeLogWriter(oldLog))
	defer log.SetOutput(oldLog)
	oldS, oldO, oldR := sessions, mbd3Origins, sessionOpenRates
	oldLimits, oldBuffer, oldBytes := runtimeLimits, serverAPTCPBuffer, globalQueuedBytes.Swap(0)
	sessions, mbd3Origins, sessionOpenRates = map[string]*session{}, map[string]*mbd3Origin{}, map[string]rateWindow{}
	runtimeLimits.GlobalQueuedBytes, serverAPTCPBuffer = 64<<20, mbd3.DefaultBuffer
	t.Cleanup(func() {
		closeAllMBD3Origins()
		if n, reserved := globalQueuedBytes.Load(), mbd3ReservedBytes.Load(); n != 0 || reserved != 0 {
			t.Errorf("leaked %d bytes with %d reserved", n, reserved)
		}
		sessions, mbd3Origins, sessionOpenRates = oldS, oldO, oldR
		runtimeLimits, serverAPTCPBuffer = oldLimits, oldBuffer
		globalQueuedBytes.Store(oldBytes)
	})
	key := make([]byte, 32)
	installCredentialTestPolicies(t, map[string]clientPolicy{"phone": {AccountID: "phone", MaxSessions: 1, PSK: key}})
	for _, id := range []string{"phone", "a", "b", "c", "d", "e"} {
		s := testSessionForPolicy(t, id, id, id, key)
		if !registerSession(id, s) {
			t.Fatalf("register %s", id)
		}
	}
	used := globalQueuedBytes.Load()
	if used <= 0 || used != mbd3ReservedBytes.Load() || used > 48<<20 {
		t.Fatalf("reserved %d", used)
	}
	// UDP fallback must leave a quarter of the remaining space for TCP.
	phone := sessions["phone"]
	if err := appendFrame(phone, 1, frameUDPData, []byte("dns")); err != nil || phone.downBytes == 0 {
		t.Fatal("UDP fallback was starved by idle buffer reservations")
	}
	popDownBatchLocked(phone, 0)
	fill := (runtimeLimits.GlobalQueuedBytes - int(used)) * 3 / 4
	if !reserveGlobalQueued(fill) {
		t.Fatal("fixture allocation")
	}
	err := appendFrame(phone, 1, frameUDPData, []byte("dns"))
	releaseGlobalQueued(fill)
	if err != nil || phone.downBytes != 0 {
		t.Fatal("UDP used reserved queue headroom")
	}
	pressure := runtimeLimits.GlobalQueuedBytes*3/4 - int(used)
	if !reserveGlobalQueued(pressure) {
		t.Fatal("fixture pressure")
	}
	defer releaseGlobalQueued(pressure)
	used = globalQueuedBytes.Load()
	oldReserve := phone.mbd3.reserved
	if other, err := newMBD3Origin("other", &session{crypto: &cryptoState{clientID: "other"}}); err == nil {
		other.stop("other")
		t.Fatal("unrelated OPEN bypassed admission budget")
	}
	for _, good := range []bool{false, true} {
		id := fmt.Sprintf("retry-%t", good)
		s := &session{crypto: &cryptoState{clientID: "phone", accountID: "phone", authPSKHash: sha256.Sum256(key)},
			clientID: "phone", accountID: "phone", done: make(chan struct{}), lastSeen: time.Now()}
		m, err := newMBD3Origin(id, s)
		if err != nil {
			t.Fatal(err)
		}
		s.mbd3 = m
		if !registerSession(id, s) {
			m.stop(id)
			t.Fatal("same-device replacement rejected")
		}
		if sessions["phone"] == nil || globalQueuedBytes.Load() > int64(runtimeLimits.GlobalQueuedBytes) {
			t.Fatal("replacement displaced active session or exceeded budget before bind")
		}
		c, err := aptcp.NewClientWithDial(m.pipe.DialContext, mbd3.SessionTimeout)
		if err != nil {
			t.Fatal(err)
		}
		ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
		defer cancel()
		defer c.Close()
		stop := context.AfterFunc(ctx, func() { _ = c.Close() })
		defer stop()
		done := make(chan struct{})
		go func() { defer close(done); m.run(id, s) }()
		if err := c.ConnectContext(ctx); err != nil {
			t.Fatal(err)
		}
		bindKey := s.crypto.controlKey
		if !good {
			bindKey[0] ^= 1
		}
		err = mbd3.Bind(c, bindKey, c.SessionID(), true)
		if !good {
			if err == nil {
				t.Fatal("bad bind accepted")
			}
			select {
			case <-done:
			case <-ctx.Done():
				t.Fatal("failed bind did not shut down")
			}
			if sessions["phone"] == nil || globalQueuedBytes.Load() != used {
				t.Fatal("failed bind disturbed live root or leaked buffer")
			}
			continue
		}
		if err != nil {
			t.Fatal(err)
		}
		for {
			sessionsMu.Lock()
			ready := sessions["phone"] == nil && sessions[id] == s && m.bound
			sessionsMu.Unlock()
			m.mu.Lock()
			reserved := m.reserved
			m.mu.Unlock()
			if ready && reserved > mbd3Reservation(mbd3.MinBuffer) && globalQueuedBytes.Load() == used-int64(oldReserve)+int64(reserved) {
				break
			}
			select {
			case <-ctx.Done():
				t.Fatal("confirmed replacement did not restore buffer")
			case <-time.After(time.Millisecond):
			}
		}
		m.stop(id)
		<-done
	}
}

func TestMBD3AdmissionHeadroomAndLostPredecessor(t *testing.T) {
	oldS, oldO, oldR := sessions, mbd3Origins, sessionOpenRates
	oldLimits, oldBuffer, oldBytes := runtimeLimits, serverAPTCPBuffer, globalQueuedBytes.Swap(0)
	sessions, mbd3Origins, sessionOpenRates = map[string]*session{}, map[string]*mbd3Origin{}, map[string]rateWindow{}
	t.Cleanup(func() {
		closeAllMBD3Origins()
		sessions, mbd3Origins, sessionOpenRates = oldS, oldO, oldR
		runtimeLimits, serverAPTCPBuffer = oldLimits, oldBuffer
		if n := globalQueuedBytes.Swap(oldBytes); n != 0 {
			t.Errorf("leaked %d bytes", n)
		}
	})
	serverAPTCPBuffer = mbd3.DefaultBuffer
	minimum := mbd3Reservation(mbd3.MinBuffer)
	runtimeLimits.GlobalQueuedBytes = 8 << 20
	capacity := runtimeLimits.GlobalQueuedBytes * 3 / 4
	if !reserveGlobalQueued(capacity - minimum + 1) {
		t.Fatal("fixture allocation")
	}
	defer releaseGlobalQueued(capacity - minimum)
	if m, err := newMBD3Origin("first", &session{crypto: &cryptoState{}}); err == nil {
		m.stop("first")
		t.Fatal("admitted origin without room for the smallest buffers")
	}
	releaseGlobalQueued(1)
	key := make([]byte, 32)
	old := testSessionForPolicy(t, "old", "phone", "account", key)
	sessions["old"], mbd3Origins["old"] = old, old.mbd3
	if old.mbd3.reserved != minimum || globalQueuedBytes.Load() != int64(capacity) {
		t.Fatal("incorrect reservation at exact minimum")
	}
	next := testSessionForPolicy(t, "next", "phone", "account", key)
	next.mbd3.bound = false
	if next.mbd3.reserved != mbd3Reservation(mbd3.MinBuffer) {
		t.Fatal("replacement exhausted queue budget")
	}
	old.mbd3.stop("old")
	if registerSession("next", next) {
		t.Fatal("registered reduced reservation without a live predecessor")
	}
}

func TestMBD3PolicyReloadPreservesBoundSession(t *testing.T) {
	oldS, oldO := sessions, mbd3Origins
	sessions, mbd3Origins = map[string]*session{}, map[string]*mbd3Origin{}
	defer func() { closeAllMBD3Origins(); sessions, mbd3Origins = oldS, oldO }()
	key := make([]byte, 32)
	for _, id := range []string{"live", "pending", "retired"} {
		s := testSessionForPolicy(t, id, "phone", "account", key)
		s.mbd3.bound = id != "pending"
		if id == "retired" {
			// Bind has fenced the displaced origin but stop has not run yet.
			s.mbd3.closed = true
			s.lastSeen = time.Now().Add(time.Hour)
		}
		sessions[id], mbd3Origins[id] = s, s.mbd3
	}
	revokeUnauthorizedSessions(map[string]clientPolicy{"phone": {PSK: key, AccountID: "account", MaxSessions: 1}})
	if sessions["live"] == nil || sessions["pending"] != nil {
		t.Fatal("reload did not preserve only the current bound session")
	}
}

type failedOpenWriter struct{ *httptest.ResponseRecorder }

func (failedOpenWriter) Write([]byte) (int, error) { return 0, io.ErrClosedPipe }

func newPhoneOpen(t *testing.T) (*http.Request, []byte) {
	t.Helper()
	oldEgress, oldKey, oldLimiter, oldRates := egressConfigFile, serverStaticPrivate, preAuthLimiter, sessionOpenRates
	t.Cleanup(func() {
		egressConfigFile, serverStaticPrivate, preAuthLimiter, sessionOpenRates = oldEgress, oldKey, oldLimiter, oldRates
	})
	sessionOpenRates = map[string]rateWindow{}
	egressConfigFile = filepath.Join(t.TempDir(), "egress.json")
	if err := os.WriteFile(egressConfigFile, []byte(`{"exits":[{"id":"dk","name":"test","upstream":"127.0.0.1:2080"}]}`), 0600); err != nil {
		t.Fatal(err)
	}
	preAuthLimiter = newHandshakeLimiter(4, 4)
	kp, err := noise.GenerateKeypair(rand.Reader)
	if err != nil {
		t.Fatal(err)
	}
	serverStaticPrivate = kp.Private
	key := make([]byte, 32)
	installCredentialTestPolicies(t, map[string]clientPolicy{"phone": {PSK: key, AccountID: "phone"}})
	hs, err := noise.NewInitiator(key, kp.Public, wire.NoisePrologue("phone"), rand.Reader)
	if err != nil {
		t.Fatal(err)
	}
	payload := append([]byte("MBD3"), make([]byte, 16)...)
	msg, _, _, err := hs.WriteMessage(append(payload, 2, 'd', 'k'))
	if err != nil {
		t.Fatal(err)
	}
	body, err := wire.EncodeHTTPEnvelope(append([]byte("\x05phone"), msg...))
	if err != nil {
		t.Fatal(err)
	}
	return httptest.NewRequest(http.MethodPost, "/open", bytes.NewReader(body)), key
}

func TestPhoneOpenWithSixReservations(t *testing.T) {
	req, key := newPhoneOpen(t)
	limits, buffer := runtimeLimits, serverAPTCPBuffer
	t.Cleanup(func() { runtimeLimits, serverAPTCPBuffer = limits, buffer })
	runtimeLimits.GlobalQueuedBytes, serverAPTCPBuffer = 64<<20, mbd3.DefaultBuffer
	for _, id := range []string{"phone", "a", "b", "c", "d", "e"} {
		s := testSessionForPolicy(t, id, id, id, key)
		s.crypto.deviceID, s.crypto.egressID = "00000000000000000000000000000000", "dk"
		if !registerSession(id, s) {
			t.Fatalf("register %s", id)
		}
	}
	defer closeAllMBD3Origins()
	rec := httptest.NewRecorder()
	handleOpen(rec, req)
	if rec.Code != http.StatusOK {
		t.Fatalf("same-device OPEN returned HTTP %d", rec.Code)
	}
}

func TestMBD3FailedOpenWriteReleasesReservation(t *testing.T) {
	req, _ := newPhoneOpen(t)
	before, queued := metricsCounters.openCanceled.Load(), globalQueuedBytes.Load()
	handleOpen(failedOpenWriter{httptest.NewRecorder()}, req)
	if metricsCounters.openCanceled.Load() != before+1 || globalQueuedBytes.Load() != queued {
		t.Fatal("undeliverable OPEN occupied an admission slot")
	}
}

func TestMBD3ConcurrentBufferAdmission(t *testing.T) {
	oldLimits, oldBuffer, oldBytes := runtimeLimits, serverAPTCPBuffer, globalQueuedBytes.Swap(0)
	defer func() {
		runtimeLimits, serverAPTCPBuffer = oldLimits, oldBuffer
		globalQueuedBytes.Store(oldBytes)
	}()
	for _, tc := range []struct{ limit, buffer, want int }{
		{64 << 20, mbd3.DefaultBuffer, 12},
		{8 << 20, mbd3.DefaultBuffer, 2},
		{8 << 20, mbd3.MinBuffer, 16},
	} {
		runtimeLimits.GlobalQueuedBytes, serverAPTCPBuffer = tc.limit, tc.buffer
		results := make(chan int, 64)
		for i := 0; i < cap(results); i++ {
			go func() { results <- reserveMBD3Buffers(0) }()
		}
		count, total := 0, 0
		for i := 0; i < cap(results); i++ {
			n := <-results
			if n == 0 {
				continue
			}
			if n < mbd3Reservation(mbd3.MinBuffer) || n > mbd3Reservation(tc.buffer) || n%2 != 0 {
				t.Errorf("invalid reservation %d", n)
			}
			total += n
			count++
		}
		if count < tc.want || total > tc.limit*3/4 || int64(total) != globalQueuedBytes.Load() || tc.limit*3/4-total >= mbd3Reservation(mbd3.MinBuffer) {
			t.Errorf("admitted %d origins using %d of %d bytes", count, total, tc.limit)
		}
		releaseGlobalQueued(total)
	}
}

func TestMBD3ReclaimsOnlyObsoleteCandidates(t *testing.T) {
	oldS, oldO, oldR := sessions, mbd3Origins, sessionOpenRates
	sessions, mbd3Origins, sessionOpenRates = map[string]*session{}, map[string]*mbd3Origin{}, map[string]rateWindow{}
	defer func() {
		closeAllMBD3Origins()
		sessions, mbd3Origins, sessionOpenRates = oldS, oldO, oldR
	}()
	root := testSessionForPolicy(t, "root", "phone", "account", make([]byte, 32))
	root.lastSeen = time.Now().Add(-3 * time.Minute)
	if !registerSession("root", root) {
		t.Fatal("register root")
	}
	m := root.mbd3
	candidate := func() *session {
		return &session{mbd3: m, clientID: "phone", accountID: "account", crypto: &cryptoState{resumeRoot: "root"}, lastSeen: time.Now(), done: make(chan struct{})}
	}
	a, b, c := candidate(), candidate(), candidate()
	if !registerSession("a", a) || !registerSession("b", b) || registerSession("c", c) {
		t.Fatal("did not respect carrier limit with live candidates")
	}
	a.lastSeen = time.Now().Add(-2 * time.Minute)
	if !registerSession("c", c) || !a.closed || root.closed || b.closed || len(sessions) != 3 || m.activeID != "root" {
		t.Fatal("stale candidate blocked resume or active carrier was evicted")
	}
	m.activateMu.Lock()
	defer m.activateMu.Unlock()
	if !activateMBD3Carrier(c) || !b.closed || !root.closed || c.closed || len(sessions) != 1 || activateMBD3Carrier(b) {
		t.Fatal("obsolete generations survived promotion")
	}
}
