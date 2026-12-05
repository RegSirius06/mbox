package main

import (
	"bytes"
	"crypto/rand"
	"encoding/pem"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"net/http/httputil"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"sync/atomic"
	"testing"
	"time"

	"github.com/RegSirius06/mbox/common/originauth"
	mboxwire "github.com/RegSirius06/mbox/common/wire"
)

// A lab relay has only the outer signing key, never the Noise credentials.
func installMBD3TestRelaySecret(t *testing.T) []byte {
	t.Helper()
	secret := make([]byte, 32)
	if _, err := rand.Read(secret); err != nil {
		t.Fatal(err)
	}
	oldSecret := originAuthSecret
	originAuthSecret = secret
	originNonceMu.Lock()
	oldNonces, oldSweep := originNonces, originNonceNextSweep
	originNonces, originNonceNextSweep = make(map[string]time.Time), time.Time{}
	originNonceMu.Unlock()
	t.Cleanup(func() {
		originAuthSecret = oldSecret
		originNonceMu.Lock()
		originNonces, originNonceNextSweep = oldNonces, oldSweep
		originNonceMu.Unlock()
	})
	return secret
}

func signMBD3TestRelayRequest(r *http.Request, secret, body []byte) error {
	ts, nonce, sig, err := originauth.SignRequest(secret, r.Method, r.URL.Path, r.URL.RawQuery, body, time.Now())
	if err != nil {
		return err
	}
	r.Header.Set(originauth.TimestampHeader, ts)
	r.Header.Set(originauth.NonceHeader, nonce)
	r.Header.Set(originauth.SignatureHeader, sig)
	return nil
}

// Use a genuine TLS-terminating reverse proxy and the real Origin auth gate.
// This is not the REG.RU FastCGI process. All sockets bind loopback.
func newMBD3TestHostileRelay(t *testing.T, mux http.Handler, dir string, marker []byte) *httptest.Server {
	t.Helper()
	secret := installMBD3TestRelaySecret(t)
	origin := httptest.NewServer(originAuthMiddleware(mux))
	t.Cleanup(origin.Close)
	target, err := url.Parse(origin.URL)
	if err != nil {
		t.Fatal(err)
	}
	proxy := httputil.NewSingleHostReverseProxy(target)
	var up, down atomic.Uint64
	// Snapshot paths before any fixture globals are restored.
	upPath, downPath := basePath+camouflage.UpPath, basePath+camouflage.DownPath
	inspect := func(body []byte) bool {
		if bytes.Contains(body, marker) {
			t.Error("payload marker exposed in outer HTTP body")
		}
		decoded, err := mboxwire.DecodeHTTPEnvelope(body)
		if err != nil {
			return false
		}
		if bytes.Contains(decoded, marker) {
			t.Error("payload marker exposed in decoded HTTP envelope")
		}
		return len(decoded) > 0
	}
	const limit = 16 << 20
	proxy.ModifyResponse = func(r *http.Response) error {
		body, err := io.ReadAll(io.LimitReader(r.Body, limit+1))
		_ = r.Body.Close()
		if err != nil {
			return err
		}
		if len(body) > limit {
			return fmt.Errorf("relay fixture response exceeds limit")
		}
		if inspect(body) && (strings.HasPrefix(r.Request.URL.Path, downPath) || strings.HasPrefix(r.Request.URL.Path, upPath)) {
			down.Add(1)
		}
		r.Body = io.NopCloser(bytes.NewReader(body))
		return nil
	}
	relay := httptest.NewTLSServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.TLS == nil {
			t.Error("relay did not terminate TLS")
			w.WriteHeader(http.StatusBadRequest)
			return
		}
		body, err := io.ReadAll(io.LimitReader(r.Body, limit+1))
		_ = r.Body.Close()
		if err != nil || len(body) > limit {
			w.WriteHeader(http.StatusBadRequest)
			return
		}
		if inspect(body) && strings.HasPrefix(r.URL.Path, upPath) {
			up.Add(1)
		}
		if err := signMBD3TestRelayRequest(r, secret, body); err != nil {
			t.Error(err)
			w.WriteHeader(http.StatusInternalServerError)
			return
		}
		r.Body = io.NopCloser(bytes.NewReader(body))
		r.ContentLength = int64(len(body))
		proxy.ServeHTTP(w, r)
	}))
	t.Cleanup(func() {
		relay.Close()
		t.Logf("TLS relay inspected decoded UP=%d DOWN=%d envelopes", up.Load(), down.Load())
		if up.Load() == 0 || down.Load() == 0 {
			t.Error("missing observed bidirectional transport envelopes")
		}
	})
	certPath := filepath.Join(dir, "relay-test-ca.pem")
	if err := os.WriteFile(certPath, pem.EncodeToMemory(&pem.Block{Type: "CERTIFICATE", Bytes: relay.Certificate().Raw}), 0600); err != nil {
		t.Fatal(err)
	}
	// The subprocess still performs normal certificate/hostname verification.
	t.Setenv("SSL_CERT_FILE", certPath)
	return relay
}
