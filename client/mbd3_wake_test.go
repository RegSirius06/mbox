package main

import (
	"context"
	"crypto/rand"
	"encoding/json"
	"errors"
	"net"
	"net/http"
	"os"
	"path/filepath"
	"testing"
	"time"

	"github.com/RegSirius06/mbox/common/noise"
)

func TestSuspendBoundsQUICProbe(t *testing.T) {
	for _, mode := range []string{"before", "pending", "full queue"} {
		t.Run(mode, func(t *testing.T) {
			t.Parallel()
			tun := newQueueTestTunnel()
			if mode == "before" {
				tun.wakeAfterSuspend()
			} else if mode == "full queue" {
				tun.upBytes = maxUpQueueBytes
			}
			start := time.Now()
			result := make(chan error, 1)
			go func() { result <- tun.probeHealth(healthTimeout, nil, true) }()
			if mode != "full queue" {
				_ = waitHealthFrame(t, tun)
			}
			if mode != "before" {
				tun.wakeAfterSuspend()
			}
			for i := 0; i < 10; i++ {
				tun.wakeAfterSuspend()
			}
			select {
			case err := <-result:
				if err == nil || time.Since(start) < wakeQUICBudget || tun.healthPending() {
					t.Fatal("invalid wake timeout or leaked probe")
				}
			case <-time.After(wakeQUICBudget + time.Second):
				close(tun.done)
				t.Fatal("wake left the ordinary 10s deadline in place")
			}
		})
	}
}

func TestSuspendKeepsFreshProofAndResumeBudget(t *testing.T) {
	tun := newQueueTestTunnel()
	result := make(chan error, 1)
	var old []byte
	for _, quic := range []bool{true, false, true} {
		if quic {
			tun.wakeAfterSuspend()
		}
		go func() { result <- tun.probeHealth(healthTimeout, nil, quic) }()
		nonce := waitHealthFrame(t, tun)
		tun.wakeAfterSuspend()
		tun.healthMu.Lock()
		shortened := tun.quicProbeTimer != nil
		tun.healthMu.Unlock()
		if shortened != quic {
			t.Fatal("wake altered the wrong probe")
		}
		tun.acceptHealthPong(0, old)
		select {
		case <-result:
			t.Fatal("stale PONG accepted")
		case <-time.After(5 * time.Millisecond):
		}
		tun.acceptHealthPong(0, nonce)
		if err := <-result; err != nil {
			t.Fatal(err)
		}
		old = nonce
	}
}

func TestRecoveryDoesNotWaitForStalledAlternative(t *testing.T) {
	cs := []mbd3Candidate{{path: "QUIC", http: &http.Client{}}, {path: "HTTPS", http: &http.Client{}}}
	for _, avoid := range []string{"", "QUIC", "HTTPS"} {
		want := "QUIC"
		if avoid == "QUIC" {
			want = "HTTPS"
		}
		ctx, cancel := context.WithTimeout(context.Background(), time.Second)
		canceled := make(chan struct{})
		got, err := raceMBD3Recovery(ctx, cs, func(ctx context.Context, c mbd3Candidate) error {
			if c.path == want {
				return nil
			}
			<-ctx.Done()
			close(canceled)
			return ctx.Err()
		}, "QUIC", avoid)
		cancel()
		if err != nil || got.path != want {
			t.Fatalf("ready %s blocked by alternative: %v", want, err)
		}
		select {
		case <-canceled:
		case <-time.After(time.Second):
			t.Fatal("losing probe not canceled")
		}
	}
}

func TestRecovery404OnlyCountsCompleteRounds(t *testing.T) {
	q := mbd3Candidate{path: "QUIC", http: &http.Client{}}
	h := mbd3Candidate{path: "HTTPS", http: &http.Client{}}
	missing := openHTTPStatusError(404)
	for _, tc := range []struct {
		name        string
		cs          []mbd3Candidate
		quic, https error
		want        string
		all404      bool
	}{
		{"QUIC only", []mbd3Candidate{q}, missing, nil, "", true},
		{"HTTPS only", []mbd3Candidate{h}, nil, missing, "", true},
		{"both refused", []mbd3Candidate{h, q}, missing, missing, "", true},
		{"working QUIC", []mbd3Candidate{h, q}, nil, missing, "QUIC", false},
		{"working HTTPS", []mbd3Candidate{q, h}, missing, nil, "HTTPS", false},
		{"partial failure", []mbd3Candidate{q, h}, missing, openHTTPStatusError(502), "", false},
		{"offline", []mbd3Candidate{q, h}, context.DeadlineExceeded, missing, "", false},
	} {
		t.Run(tc.name, func(t *testing.T) {
			var count int
			for i := 1; i <= 5; i++ {
				got, err := selectCarrier(context.Background(), tc.cs, func(_ context.Context, c mbd3Candidate) error {
					if c.path == "QUIC" {
						return tc.quic
					}
					return tc.https
				}, "", time.Second)
				if got.path != tc.want || errors.Is(err, errMBD3Preflight404) != tc.all404 {
					t.Fatalf("path %q err %v", got.path, err)
				}
				wait := recoveryDelay(err, &count)
				if (wait == 30*time.Second) != (tc.all404 && i >= 3) {
					t.Fatalf("round %d delay %v", i, wait)
				}
			}
			if recoveryDelay(context.Canceled, &count) != time.Second || count != 0 {
				t.Fatal("carried 404 delay across a different failure")
			}
		})
	}
}

func TestQUICRecoveryHintOnlyOnceOnPrivateSocket(t *testing.T) {
	old, id, device, route, headers := base, clientID, deviceID, egressID, camouflage.RequestHeaders
	defer func() {
		base, clientID, deviceID, egressID, camouflage.RequestHeaders = old, id, device, route, headers
	}()
	base = "https://gateway.invalid"
	clientID, deviceID, egressID = "phone", "00112233445566778899aabbccddeeff", "dk"
	camouflage.RequestHeaders = map[string]string{"X-Mbox-Fresh-Quic": "spoof"}
	socket := filepath.Join(t.TempDir(), "gateway")
	ln, err := net.Listen("unix", socket)
	if err != nil {
		t.Fatal(err)
	}
	hints := make(chan string, 4)
	server := http.Server{Handler: http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		hints <- r.Header.Get("X-Mbox-Fresh-Quic")
		http.NotFound(w, r)
	})}
	go func() { _ = server.Serve(ln) }()
	defer server.Close()
	d := mbd3Descriptor{Generation: 2, QUICGeneration: 1, QUIC: socket}
	keys, err := noise.GenerateKeypair(rand.Reader)
	if err != nil {
		t.Fatal(err)
	}
	m := mbd3PathManager{file: socket + ".json", psk: make([]byte, 32), pub: keys.Public}
	raw, err := json.Marshal(d)
	if err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(m.file, raw, 0600); err != nil {
		t.Fatal(err)
	}
	for i, want := range []string{"", "1", "", ""} {
		if i == 1 {
			m.freshQUIC = d.QUICGeneration
		} else if i == 3 {
			m.freshQUIC = d.QUICGeneration + 1 // a replacement gateway already has fresh sockets
		}
		if _, err := m.choose(context.Background()); !errors.Is(err, errMBD3Preflight404) {
			t.Fatalf("preflight %d: %v", i, err)
		}
		if got := <-hints; got != want {
			t.Fatalf("request %d hint %q want %q", i, got, want)
		}
	}
}
