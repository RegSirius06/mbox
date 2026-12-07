package main

import (
	"context"
	"encoding/json"
	"errors"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strconv"
	"testing"
	"time"

	"github.com/RegSirius06/mbox/common/controlmeta"
)

func TestRC2UnifiedRetryWake(t *testing.T) {
	for _, source := range []string{"manual", "wake", "traffic", "cancelled"} {
		t.Run(source, func(t *testing.T) {
			inner := &tunnel{healthWake: make(chan struct{}, 1)}
			ctx, cancel := context.WithTimeout(context.Background(), 100*time.Millisecond)
			defer cancel()
			switch source {
			case "manual":
				inner.forceReconnect.Store(true)
			case "wake":
				inner.recoveryWake.Store(true)
			case "traffic":
				// An ordinary health wake carries no explicit reconnect request.
			case "cancelled":
				inner.forceReconnect.Store(true)
				cancel()
			}
			inner.healthWake <- struct{}{}
			want := source == "manual" || source == "wake"
			if got := waitMBD3Retry(ctx, inner, time.Minute); got != want {
				t.Fatalf("retry=%v want %v", got, want)
			}
			if want && (inner.forceReconnect.Load() || inner.recoveryWake.Load()) {
				t.Fatal("explicit request was not consumed")
			}
		})
	}
}

func TestRC2UnifiedAlternateAfterFailure(t *testing.T) {
	for _, avoid := range []string{"QUIC", "HTTPS"} {
		t.Run(avoid, func(t *testing.T) {
			for _, alternativeFails := range []bool{false, true} {
				cs := []mbd3Candidate{{path: "QUIC", http: &http.Client{}}, {path: "HTTPS", http: &http.Client{}}}
				got, err := raceMBD3Recovery(context.Background(), cs, func(ctx context.Context, c mbd3Candidate) error {
					if c.path == avoid {
						return nil
					}
					if alternativeFails {
						return errors.New("unavailable")
					}
					select {
					case <-time.After(20 * time.Millisecond):
						return nil
					case <-ctx.Done():
						return ctx.Err()
					}
				}, avoid, avoid)
				if err != nil || got.path == "" || (got.path == avoid) != alternativeFails {
					t.Fatalf("alternate=%v got %s: %v", alternativeFails, got.path, err)
				}
			}
		})
	}
}

func TestRC2UnifiedStandbyFreshProtectedAndDormant(t *testing.T) {
	active := true
	d := mbd3Descriptor{Active: &active, HTTPS: "127.0.0.1:1234", HTTPSGeneration: 2, QUIC: "/tmp/quic.sock", QUICGeneration: 3}
	q := &tunnel{mbd3Path: "QUIC"}
	h := &tunnel{mbd3Path: "HTTPS", mbd3Endpoint: d.HTTPS, mbd3Generation: 2, done: make(chan struct{})}
	now := mbd3WallNow()
	if !mbd3StandbyUsable(h, q, d, now, now) {
		t.Fatal("fresh standby rejected")
	}
	for _, tc := range []struct {
		name  string
		alter func()
	}{
		{"passive", func() { active = false }},
		{"generation", func() { d.HTTPSGeneration++ }},
		{"endpoint", func() { d.HTTPS = "127.0.0.1:9999" }},
		{"started workers", func() { h.healthWake = make(chan struct{}, 1) }},
		{"same path", func() { q.mbd3Path = "HTTPS" }},
	} {
		t.Run(tc.name, func(t *testing.T) {
			oldD, oldActive, oldWake, oldPath := d, active, h.healthWake, q.mbd3Path
			tc.alter()
			if mbd3StandbyUsable(h, q, d, now, now) {
				t.Fatal("invalid standby accepted")
			}
			d, active, h.healthWake, q.mbd3Path = oldD, oldActive, oldWake, oldPath
		})
	}
	if mbd3StandbyUsable(h, q, d, now.Add(-mbd3StandbyMaxAge), now) || mbd3StandbyUsable(h, q, d, now.Add(time.Second), now) {
		t.Fatal("stale or future timestamp accepted")
	}
	d.Active = nil
	if mbd3StandbyUsable(h, q, d, now, now) {
		t.Fatal("unknown policy accepted")
	}
	d.Active = &active
	close(h.done)
	if mbd3StandbyUsable(h, q, d, now, now) {
		t.Fatal("closed standby accepted")
	}
}

func TestRC2UnifiedStandbySingleUse(t *testing.T) {
	active := true
	d := mbd3Descriptor{Generation: 1, Active: &active, QUIC: "/tmp/quic.sock", QUICGeneration: 1}
	f := filepath.Join(t.TempDir(), "carriers.json")
	raw, err := json.Marshal(d)
	if err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(f, raw, 0600); err != nil {
		t.Fatal(err)
	}
	prepared := &tunnel{mbd3Path: "QUIC", mbd3Endpoint: d.QUIC, mbd3Generation: 1, done: make(chan struct{})}
	m := &mbd3PathManager{file: f, standby: prepared, standbyOpened: mbd3WallNow(), preferred: true}
	current := &tunnel{mbd3Path: "HTTPS"}
	if got := m.takeStandby(context.Background(), current); got != prepared || got.healthWake != nil || m.preferred || m.retryOtherThan != "QUIC" {
		t.Fatal("standby not consumed exactly once, still dormant")
	}
	if m.takeStandby(context.Background(), current) != nil {
		t.Fatal("standby reused")
	}
}

func TestRC2UnifiedStandbySignedDown(t *testing.T) {
	oldBase, oldCamo := base, camouflage
	defer func() { base, camouflage = oldBase, oldCamo }()
	camouflage.DownPath, camouflage.DownMaxBytes = "/down/", 8192
	camouflage.BatchMinBytes = 4096
	carrier := newTunnelState()
	carrier.sid = "0123456789abcdef0123456789abcdef"
	carrier.crypto = &cryptoState{}
	carrier.crypto.controlKey[0] = 0x42
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		q := r.URL.Query()
		seq, e := strconv.ParseUint(q.Get("seq"), 10, 64)
		if e != nil || r.Method != http.MethodGet || r.URL.Path != camouflage.DownPath+carrier.sid || q.Get("ack") != "0" ||
			!controlmeta.Verify(carrier.crypto.controlKey, r.Method, "DOWN", seq, 0, q.Get("max"), q.Get("cmac")) {
			t.Error("invalid signed DOWN")
			w.WriteHeader(http.StatusBadRequest)
			return
		}
		switch seq {
		case 1:
			w.WriteHeader(http.StatusNoContent)
		case 2:
			_, _ = w.Write([]byte("unexpected record"))
		default:
			w.WriteHeader(http.StatusGone)
		}
	}))
	defer server.Close()
	base, carrier.http = server.URL, server.Client()
	ctx, cancel := context.WithTimeout(context.Background(), 2*time.Second)
	defer cancel()
	if !mbd3StandbyDown(ctx, carrier) {
		t.Fatal("empty DOWN rejected")
	}
	if mbd3StandbyDown(ctx, carrier) || mbd3StandbyDown(ctx, carrier) {
		t.Fatal("payload or missing session accepted")
	}
	carrier.healthWake = make(chan struct{}, 1)
	if mbd3StandbyDown(ctx, carrier) || carrier.downReqSeq.Load() != 3 {
		t.Fatal("active carrier used as standby")
	}
}

func TestRC2UnifiedStandbyDetachNotClose(t *testing.T) {
	oldBase, oldCamo := base, camouflage
	defer func() { base, camouflage = oldBase, oldCamo }()
	camouflage.ClosePath = "/close/"
	carrier := newTunnelState()
	carrier.mbd3Path = "HTTPS"
	carrier.sid = "0123456789abcdef0123456789abcdef"
	carrier.crypto = &cryptoState{}
	carrier.crypto.controlKey[0] = 0x43
	calls := make(chan struct{}, 2)
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		tag := r.URL.Query().Get("cmac")
		if r.Method != http.MethodPost || r.URL.Path != camouflage.ClosePath+carrier.sid ||
			!controlmeta.Verify(carrier.crypto.controlKey, r.Method, "DETACH", 0, 0, "", tag) ||
			controlmeta.Verify(carrier.crypto.controlKey, r.Method, "CLOSE", 0, 0, "", tag) {
			t.Error("standby used final CLOSE or invalid DETACH")
			w.WriteHeader(http.StatusBadRequest)
			return
		}
		calls <- struct{}{}
		w.WriteHeader(http.StatusNoContent)
	}))
	defer server.Close()
	base, carrier.http = server.URL, server.Client()
	m := &mbd3PathManager{standby: carrier, standbyOpened: mbd3WallNow()}
	m.dropStandby()
	m.dropStandby()
	if m.standby != nil || len(calls) != 1 {
		t.Fatal("standby cleanup not single-use")
	}
	select {
	case <-carrier.done:
	default:
		t.Fatal("standby was not retired")
	}
}
