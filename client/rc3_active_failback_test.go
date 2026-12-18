package main

import (
	"context"
	"encoding/json"
	"os"
	"path/filepath"
	"testing"
	"time"
)

func burstConfig() mbd3Descriptor {
	active := true
	return mbd3Descriptor{Generation: 1, Active: &active, Failback: true, HTTPS: "127.0.0.1:1234", HTTPSGeneration: 1, QUIC: "/gateway", QUICGeneration: 1}
}

func TestRC3ActiveProbeSchedule(t *testing.T) {
	d := burstConfig()
	m := &mbd3PathManager{}
	now := mbd3WallNow()
	m.syncBurst(d, "HTTPS", now)
	for burst := 0; burst < 2; burst++ {
		for i := 1; i <= 15; i++ {
			if delay := m.probeDelay(now, 20*time.Second); delay != 5*time.Second {
				t.Fatalf("round %d probe %d: %s", burst, i, delay)
			}
			now = now.Add(5 * time.Second)
			m.probeFailed(now, now.Add(time.Second))
			if m.failures != i || m.burstPaused(now) != (i == 15) {
				t.Fatalf("round %d probe %d failures=%d", burst, i, m.failures)
			}
		}
		end := now.Add(time.Second + 30*time.Minute)
		if !m.nextProbe.Equal(end) || m.probeDelay(now, 10*time.Second) != 10*time.Second ||
			m.probeDelay(end.Add(-time.Second), 20*time.Second) != time.Second || m.burstPaused(end) {
			t.Fatal("wrong pause or delayed carrier health")
		}
		now = end.Add(-5 * time.Second)
	}
}

func TestRC3ActiveNewGatewayAndConfirmation(t *testing.T) {
	d := burstConfig()
	now := mbd3WallNow()
	m := &mbd3PathManager{}
	m.syncBurst(d, "HTTPS", now)
	m.failures = 15
	m.nextProbe = now.Add(30 * time.Minute)
	d.Generation++
	m.syncBurst(d, "HTTPS", now)
	if !m.burstPaused(now) {
		t.Fatal("screen change restarted burst")
	}
	d.QUICGeneration++
	m.syncBurst(d, "HTTPS", now)
	if m.failures != 0 || m.probeDelay(now, time.Minute) != 5*time.Second {
		t.Fatal("handover retained pause")
	}
	if m.probeSucceeded(2, now) {
		t.Fatal("one reply promoted")
	}
	m.probeFailed(now, now)
	if m.probeSucceeded(2, now) {
		t.Fatal("failure did not clear confirmation")
	}
	d.QUICGeneration++
	m.syncBurst(d, "HTTPS", now)
	if m.probeSucceeded(3, now) || !m.probeSucceeded(3, now.Add(5*time.Second)) || !m.preferred {
		t.Fatal("need two fresh confirmations from one gateway")
	}
}

func TestRC3ActivePauseDoesNotBlockHandover(t *testing.T) {
	d := burstConfig()
	path := filepath.Join(t.TempDir(), "gateways.json")
	data, _ := json.Marshal(d)
	if err := os.WriteFile(path, data, 0600); err != nil {
		t.Fatal(err)
	}
	now := mbd3WallNow()
	m := &mbd3PathManager{file: path, burstGeneration: 1, failures: 15, nextProbe: now.Add(30 * time.Minute)}
	carrier := &tunnel{mbd3Path: "HTTPS", mbd3Endpoint: d.HTTPS, mbd3Generation: 1, done: make(chan struct{})}
	m.warmStandby(context.Background(), carrier, "root", [32]byte{})
	if !m.nextStandby.IsZero() || m.shouldReplace(context.Background(), carrier) || m.nextProbe != now.Add(30*time.Minute) {
		t.Fatal("standby or health check overrode pause")
	}
	carrier.mbd3Generation = 42
	if !m.shouldReplace(context.Background(), carrier) {
		t.Fatal("stale gateway pinned")
	}
}

func TestRC3ActiveScope(t *testing.T) {
	for _, mode := range []string{"passive", "https-only", "quic-only", "disabled", "desktop", "missing", "already-quic"} {
		d := burstConfig()
		path := "HTTPS"
		switch mode {
		case "passive":
			*d.Active = false
		case "https-only":
			d.QUIC = ""
		case "quic-only":
			d.HTTPS = ""
		case "disabled":
			d.Failback = false
		case "desktop":
			d.HTTPS = "direct"
		case "missing":
			d.Active = nil
		case "already-quic":
			path = "QUIC"
		}
		m := &mbd3PathManager{burstGeneration: 1, failures: 15, confirmations: 1}
		now := mbd3WallNow()
		m.syncBurst(d, path, now)
		if m.burstGeneration != 0 || m.confirmations != 0 || m.probeDelay(now, time.Minute) != time.Minute {
			t.Fatal(mode)
		}
	}
}
