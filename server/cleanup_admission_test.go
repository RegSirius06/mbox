package main

import (
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"github.com/RegSirius06/mbox/common/controlmeta"
)

// Exercise the signed request sent by v1.0.0, through both admission and
// handleClose. Occupy the data slots synchronously to avoid timing races.
func TestOriginCleanupDuringLoad(t *testing.T) {
	oldSecret, oldBase, oldClose := originAuthSecret, basePath, camouflage.ClosePath
	oldNonces, oldSweep := originNonces, originNonceNextSweep
	oldSessions, oldOrigins := sessions, mbd3Origins
	t.Cleanup(func() {
		originAuthSecret, basePath, camouflage.ClosePath = oldSecret, oldBase, oldClose
		originNonces, originNonceNextSweep = oldNonces, oldSweep
		sessions, mbd3Origins = oldSessions, oldOrigins
	})
	originAuthSecret, basePath, camouflage.ClosePath = make([]byte, 32), "/base", "/close/"
	originNonces = map[string]time.Time{}
	const sid = "0123456789abcdef0123456789abcdef"
	path := basePath + camouflage.ClosePath + sid + "?cmac="
	var h http.Handler
	serial := 0
	signed := func(url string, body []byte) *http.Request {
		serial++
		r := signedOriginRequest(t, http.MethodPost, url, body, time.Now(), fmt.Sprintf("%032x", serial))
		if body != nil {
			r.Body = io.NopCloser(strings.NewReader(string(body)))
		}
		return r
	}
	check := func(r *http.Request, want int) {
		t.Helper()
		w := httptest.NewRecorder()
		h.ServeHTTP(w, r)
		if w.Code != want {
			t.Fatalf("request %d got %d, want %d", serial, w.Code, want)
		}
	}
	depth := 0
	h = originAuthMiddlewareWithLimit(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/data" {
			handleClose(w, r)
			return
		}
		depth++
		defer func() { depth-- }()
		if depth < 14 {
			check(signed("/data", nil), 204)
		} else {
			check(signed(path+"bad", nil), 503)
			for _, purpose := range []string{"DETACH", "CLOSE"} {
				s := testSessionForPolicy(t, sid, "", "", nil)
				s.crypto.controlKey = [32]byte{1}
				sessions = map[string]*session{sid: s}
				mbd3Origins = map[string]*mbd3Origin{sid: s.mbd3}
				url := path + controlmeta.Tag(s.crypto.controlKey, http.MethodPost, purpose, 0, 0, "")
				invalid := signed(url, nil)
				invalid.Header.Set(originSignatureHeader, strings.Repeat("0", 64))
				check(invalid, 404)
				check(signed(url, []byte("unexpected")), 404)
				check(signed(path+strings.Repeat("A", 43), nil), 404)
				if sessions[sid] != s || s.closed {
					t.Fatal("invalid cleanup displaced a session")
				}
				check(signed(url, nil), 204)
				if !s.closed || sessions[sid] != nil || s.mbd3.closed != (purpose == "CLOSE") {
					t.Fatalf("incorrect %s lifecycle", purpose)
				}
				s.mbd3.stop(sid)
			}
		}
		w.WriteHeader(http.StatusNoContent)
	}), 16)
	check(signed("/data", nil), 204)
}
