//go:build linux

package main

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"os/exec"
	"strings"
	"time"
)

const unit = "mbox-desktop.target"
const version = "1.1.0-alpha.1-dev"

type state struct {
	Active string `json:"active_state"`
	Sub    string `json:"sub_state"`
	PID    string `json:"main_pid"`
	Scope  string `json:"scope"`
	Core   string `json:"core_state"`
	HEV    string `json:"hev_state"`
	Guard  string `json:"guard_state"`
}

type runner func(name string, args ...string) ([]byte, error)

func command(name string, args ...string) ([]byte, error) {
	ctx, cancel := context.WithTimeout(context.Background(), 25*time.Second)
	defer cancel()
	return exec.CommandContext(ctx, name, args...).CombinedOutput()
}

type service struct {
	run runner
}

func (s service) status() (state, error) {
	st := state{Active: "unknown", Scope: "system-vpn-lab"}
	out, err := s.run("systemctl", "show", unit, "--property=LoadState,ActiveState,SubState,MainPID")
	fields := map[string]string{}
	for _, line := range strings.Split(string(out), "\n") {
		if k, v, ok := strings.Cut(line, "="); ok {
			fields[k] = v
		}
	}
	if fields["LoadState"] == "not-found" {
		st.Active = "inactive"
		st.Sub = "dead"
		st.PID = "0"
		return st, nil
	}
	if err != nil {
		return st, fmt.Errorf("cannot query system service: %w", err)
	}
	if fields["LoadState"] != "loaded" || fields["ActiveState"] == "" {
		return st, errors.New("unexpected service status")
	}
	st.Active = fields["ActiveState"]
	st.Sub = fields["SubState"]
	st.PID = "0"
	for _, item := range []struct {
		unit  string
		value *string
	}{{"mbox-core.service", &st.Core}, {"mbox-hev.service", &st.HEV}, {"mbox-net.service", &st.Guard}} {
		out, e := s.run("systemctl", "show", item.unit, "--property=ActiveState", "--value")
		if e != nil {
			return st, fmt.Errorf("cannot query %s: %w", item.unit, e)
		}
		*item.value = strings.TrimSpace(string(out))
	}
	if out, e := s.run("systemctl", "show", "mbox-core.service", "--property=MainPID", "--value"); e == nil {
		st.PID = strings.TrimSpace(string(out))
	}
	return st, nil
}

func (s service) control(args ...string) error {
	_, err := s.run("sudo", append([]string{"-n", "/usr/bin/systemctl"}, args...)...)
	if err != nil {
		return fmt.Errorf("operation failed; check administrator authorization and service logs: %w", err)
	}
	return nil
}
func (s service) connect(config string) error {
	if config != defaultConfig() {
		return errors.New("lab service uses the administrator-installed fixed runtime config")
	}
	return s.control("start", unit)
}
func (s service) disconnect() error { return s.control("stop", unit) }
func (s service) reconnect() error {
	return s.control("kill", "--kill-whom=main", "--signal=USR2", "mbox-core.service")
}
func defaultConfig() string { return "/etc/mbox-desktop/client.json" }
func usage(w io.Writer) {
	fmt.Fprintln(w, `MBox Desktop (experimental system VPN; isolated lab only)
  mbox [tui]
  mbox connect
  mbox disconnect
  mbox reconnect
  mbox status [--json]
  mbox logs [--follow]
  mbox version
Admin-managed profile and transport settings: /etc/mbox-desktop/.`)
}
func dispatch(s service, args []string, w io.Writer) error {
	if len(args) == 0 {
		return tui(s, defaultConfig())
	}
	switch args[0] {
	case "tui", "connect":
		if len(args) > 2 {
			return errors.New("too many arguments")
		}
		config := defaultConfig()
		if len(args) == 2 {
			config = args[1]
		}
		if args[0] == "tui" {
			return tui(s, config)
		}
		if err := s.connect(config); err != nil {
			return err
		}
		fmt.Fprintln(w, "Start requested; verify guard, core, HEV and actual tunnel traffic.")
	case "disconnect", "reconnect":
		if len(args) != 1 {
			return errors.New("unexpected arguments")
		}
		if args[0] == "disconnect" {
			return s.disconnect()
		}
		if err := s.reconnect(); err != nil {
			return err
		}

	case "status":
		if len(args) > 2 || len(args) == 2 && args[1] != "--json" {
			return errors.New("usage: mbox status [--json]")
		}
		st, err := s.status()
		if err != nil {
			return err
		}
		if len(args) == 2 {
			return json.NewEncoder(w).Encode(st)
		}
		fmt.Fprintf(w, "Target: %s (%s)\nCore: %s | HEV: %s | Guard: %s\nService state is not proof of tunnel readiness.\n", st.Active, st.Sub, st.Core, st.HEV, st.Guard)
	case "logs":
		if len(args) > 2 || len(args) == 2 && args[1] != "--follow" {
			return errors.New("usage: mbox logs [--follow]")
		}
		a := []string{"-u", "mbox-core.service", "-u", "mbox-hev.service", "-u", "mbox-quic.service", "-u", "mbox-net.service", "--no-pager", "-n", "100"}
		if len(args) == 2 {
			a = append(a, "--follow")
		}
		c := exec.Command("journalctl", a...)
		c.Stdout = w
		c.Stderr = os.Stderr
		return c.Run()
	case "version", "--version":
		if len(args) != 1 {
			return errors.New("unexpected arguments")
		}
		fmt.Fprintln(w, version)
	case "help", "--help", "-h":
		usage(w)
	default:
		return errors.New("unknown command; use mbox help")
	}
	return nil
}
func main() {
	if os.Geteuid() == 0 {
		fmt.Fprintln(os.Stderr, "Run MBox Desktop as an ordinary user.")
		os.Exit(1)
	}
	s := service{run: command}
	if err := dispatch(s, os.Args[1:], os.Stdout); err != nil {
		fmt.Fprintln(os.Stderr, "MBox:", err)
		os.Exit(1)
	}
}
