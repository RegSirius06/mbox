//go:build linux

package main

import (
	"bytes"
	"errors"
	"strings"
	"testing"
)

func TestServiceLifecycle(t *testing.T) {
	var calls []string
	active := false
	s := service{run: func(n string, a ...string) ([]byte, error) {
		calls = append(calls, n+" "+strings.Join(a, " "))
		if n == "sudo" {
			switch a[2] {
			case "start":
				active = true
			case "stop":
				active = false
			case "kill":
				if !active {
					t.Fatal("reconnect while inactive")
				}
			default:
				t.Fatal(a)
			}
			return nil, nil
		}
		if n != "systemctl" {
			t.Fatal(n)
		}
		if a[1] != unit {
			if active {
				return []byte("active\n"), nil
			}
			return []byte("inactive\n"), nil
		}
		if active {
			return []byte("LoadState=loaded\nActiveState=active\nSubState=active\nMainPID=0\n"), nil
		}
		return []byte("LoadState=loaded\nActiveState=inactive\nSubState=dead\nMainPID=0\n"), nil
	}}
	var out bytes.Buffer
	if err := dispatch(s, []string{"connect"}, &out); err != nil {
		t.Fatal(err)
	}
	if !active || calls[0] != "sudo -n /usr/bin/systemctl start mbox-desktop.target" {
		t.Fatal(calls)
	}
	if err := dispatch(s, []string{"status", "--json"}, &out); err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(out.String(), `"scope":"system-vpn-lab"`) {
		t.Fatal(out.String())
	}
	if err := s.reconnect(); err != nil {
		t.Fatal(err)
	}
	if !active {
		t.Fatal("reconnect stopped service")
	}
	if err := dispatch(s, []string{"disconnect"}, &out); err != nil {
		t.Fatal(err)
	}
	if active {
		t.Fatal("disconnect did not stop")
	}
	if err := s.connect("/tmp/untrusted.json"); err == nil {
		t.Fatal("arbitrary config accepted")
	}
}
func TestInput(t *testing.T) {
	if action('q') != "quit" || action('d') != "disconnect" || action('r') != "reconnect" || action('D') != "" {
		t.Fatal("unsafe key map")
	}
	var d keyDecoder
	var got []byte
	for _, b := range []byte("\x1b[D\x1b[C\x1b[200~cdqry\x1b[201~q") {
		if d.accept(b) {
			got = append(got, b)
		}
	}
	if string(got) != "q" {
		t.Fatalf("unexpected commands: %q", got)
	}
}
func TestTheme(t *testing.T) {
	if accent("MBox", false) != "MBox" || accent("MBox", true) != "\x1b[36mMBox\x1b[39m" {
		t.Fatal("theme not inherited")
	}
}
func TestStatusError(t *testing.T) {
	s := service{run: func(string, ...string) ([]byte, error) { return nil, errors.New("bus unavailable") }}
	st, err := s.status()
	if err == nil || st.Active != "unknown" {
		t.Fatal(st, err)
	}
}
