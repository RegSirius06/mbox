package main

import "testing"

func TestDemoControllerLifecycle(t *testing.T) {
	c := newDemoController()
	st, err := c.Snapshot()
	if err != nil || !st.Connected {
		t.Fatalf("initial demo snapshot = %+v, %v", st, err)
	}
	if err := c.Disconnect(); err != nil {
		t.Fatal(err)
	}
	st, _ = c.Snapshot()
	if st.Connected {
		t.Fatal("demo disconnect did not update state")
	}
	if err := c.Connect(); err != nil {
		t.Fatal(err)
	}
	st, _ = c.Snapshot()
	if !st.Connected {
		t.Fatal("demo connect did not update state")
	}
	if err := c.SelectProfile("Finland"); err != nil {
		t.Fatal(err)
	}
	st, _ = c.Snapshot()
	if st.Location != "Finland" {
		t.Fatalf("profile = %q, want Finland", st.Location)
	}
}

func TestUnavailableControllerFailsClosed(t *testing.T) {
	c := unavailableController{}
	if c.Available() {
		t.Fatal("unavailable controller reports available")
	}
	if err := c.Connect(); err == nil {
		t.Fatal("connect unexpectedly succeeded")
	}
}

func TestCLIServiceStateNeverClaimsConnection(t *testing.T) {
	c := cliController{run: func(args ...string) ([]byte, error) {
		if len(args) != 2 || args[0] != "status" || args[1] != "--json" {
			t.Fatalf("unexpected command %v", args)
		}
		return []byte(`{"scope":"system-vpn-lab","active_state":"active","core_state":"active","hev_state":"active","guard_state":"active"}`), nil
	}}
	st, err := c.Snapshot()
	if err != nil || st.Active != "active" || st.Connected || st.State != "Service running · tunnel unverified" {
		t.Fatalf("bad state: %+v %v", st, err)
	}
}
func TestCLIControlCommands(t *testing.T) {
	var got []string
	c := cliController{run: func(args ...string) ([]byte, error) {
		if len(args) != 1 {
			t.Fatalf("unexpected args %v", args)
		}
		got = append(got, args[0])
		return nil, nil
	}}
	for _, fn := range []func() error{c.Connect, c.Reconnect, c.Disconnect} {
		if err := fn(); err != nil {
			t.Fatal(err)
		}
	}
	if len(got) != 3 || got[0] != "connect" || got[1] != "reconnect" || got[2] != "disconnect" {
		t.Fatalf("commands: %v", got)
	}
	if err := c.SelectProfile("abc"); err == nil {
		t.Fatal("unsupported operation succeeded")
	}
}
func TestCLIRejectsUnknownStatus(t *testing.T) {
	for _, raw := range []string{`{}`, `{"scope":"other","active_state":"active"}`, `{"scope":"system-vpn-lab","active_state":"unexpected"}`, `not json`} {
		c := cliController{run: func(...string) ([]byte, error) { return []byte(raw), nil }}
		if _, err := c.Snapshot(); err == nil {
			t.Fatalf("accepted %q", raw)
		}
	}
}

func TestDemoSettings(t *testing.T) {
	c := newDemoController()
	if err := c.SetMaintenance("Passive"); err != nil {
		t.Fatal(err)
	}
	if err := c.SetTransport("HTTPS only"); err != nil {
		t.Fatal(err)
	}
	st, _ := c.Snapshot()
	if st.Maintenance != "Passive" || st.Transport != "HTTPS only" || st.State != "Connected via HTTPS · DEMO" {
		t.Fatalf("settings: %+v", st)
	}
	if err := c.Disconnect(); err != nil {
		t.Fatal(err)
	}
	if err := c.SetTransport("QUIC only"); err != nil {
		t.Fatal(err)
	}
	st, _ = c.Snapshot()
	if st.Connected || st.State != "Disconnected · DEMO" {
		t.Fatalf("settings reconnected: %+v", st)
	}
	if err := c.Connect(); err != nil {
		t.Fatal(err)
	}
	st, _ = c.Snapshot()
	if st.State != "Connected via QUIC · DEMO" {
		t.Fatal(st.State)
	}
	if c.SetTransport("wrong") == nil || c.SetMaintenance("wrong") == nil {
		t.Fatal("invalid setting accepted")
	}
}
func TestLiveSettingsUnavailable(t *testing.T) {
	c := cliController{run: func(...string) ([]byte, error) { t.Fatal("unsupported setting executed CLI"); return nil, nil }}
	if c.SetMaintenance("Active") == nil || c.SetTransport("AUTO") == nil {
		t.Fatal("unsupported setting succeeded")
	}
}
