package main

import (
	"encoding/json"
	"errors"
	"sync"
)

var errControllerUnavailable = errors.New("desktop VPN service is not available on this platform yet")

type Snapshot struct {
	State       string
	Profile     string
	Location    string
	Transport   string
	Maintenance string
	Latency     string
	Download    string
	Upload      string
	Core        string
	HEV         string
	Guard       string
	Active      string // systemd target state, NOT proof of tunnel readiness
	Connected   bool   // demo only; the live CLI does not expose authenticated readiness
}

type Controller interface {
	Available() bool
	Snapshot() (Snapshot, error)
	Connect() error
	Disconnect() error
	Reconnect() error
	SelectProfile(string) error
	SetMaintenance(string) error
	SetTransport(string) error
}

type unavailableController struct{}

func (unavailableController) Available() bool { return false }
func (unavailableController) Snapshot() (Snapshot, error) {
	return Snapshot{State: "Service unavailable"}, errControllerUnavailable
}
func (unavailableController) Connect() error             { return errControllerUnavailable }
func (unavailableController) Disconnect() error          { return errControllerUnavailable }
func (unavailableController) Reconnect() error           { return errControllerUnavailable }
func (unavailableController) SelectProfile(string) error { return errControllerUnavailable }

func (unavailableController) SetMaintenance(string) error { return errControllerUnavailable }
func (unavailableController) SetTransport(string) error   { return errControllerUnavailable }

// This is an adapter to the existing CLI, not a second VPN implementation.
// Arguments are fixed and there is no shell or elevated GUI process.
type cliController struct {
	run func(...string) ([]byte, error)
}

func (c cliController) Available() bool { return true }
func (c cliController) Snapshot() (Snapshot, error) {
	raw, err := c.run("status", "--json")
	if err != nil {
		return Snapshot{}, err
	}
	var st struct {
		Active string `json:"active_state"`
		Scope  string `json:"scope"`
		Core   string `json:"core_state"`
		HEV    string `json:"hev_state"`
		Guard  string `json:"guard_state"`
	}
	if err := json.Unmarshal(raw, &st); err != nil {
		return Snapshot{}, errors.New("invalid CLI status response")
	}
	if st.Scope != "system-vpn-lab" {
		return Snapshot{}, errors.New("incompatible CLI status response")
	}
	var label string
	switch st.Active {
	case "inactive":
		label = "Service stopped"
	case "active":
		if st.Core == "active" && st.HEV == "active" && st.Guard == "active" {
			label = "Service running · tunnel unverified"
		} else {
			label = "Service active · components not ready"
		}
	case "activating":
		label = "Service starting"
	case "deactivating":
		label = "Service stopping"
	case "failed":
		label = "Service failed"
	default:
		return Snapshot{}, errors.New("unknown CLI service state")
	}
	return Snapshot{State: label, Active: st.Active, Core: st.Core, HEV: st.HEV, Guard: st.Guard}, nil
}
func (c cliController) operation(command string) error { _, err := c.run(command); return err }
func (c cliController) Connect() error                 { return c.operation("connect") }
func (c cliController) Disconnect() error              { return c.operation("disconnect") }
func (c cliController) Reconnect() error               { return c.operation("reconnect") }
func (c cliController) SelectProfile(string) error {
	return errors.New("profile selection is not implemented by the installed CLI")
}

func (c cliController) SetMaintenance(string) error {
	return errors.New("live maintenance editing is not implemented")
}
func (c cliController) SetTransport(string) error {
	return errors.New("live transport editing is not implemented")
}

type demoController struct {
	mu    sync.Mutex
	state Snapshot
}

func newDemoController() *demoController {
	return &demoController{state: Snapshot{Connected: true, Active: "active", State: "Connected via QUIC · DEMO", Profile: "The 1st VPN ever", Location: "Denmark · Cascade", Transport: "AUTO", Maintenance: "Active", Latency: "87 ms", Download: "24.8 Mbps", Upload: "3.2 Mbps", Core: "demo", HEV: "demo", Guard: "demo"}}
}
func (c *demoController) Available() bool { return true }
func (c *demoController) Snapshot() (Snapshot, error) {
	c.mu.Lock()
	defer c.mu.Unlock()
	return c.state, nil
}
func (c *demoController) Connect() error {
	c.mu.Lock()
	defer c.mu.Unlock()
	c.state.Connected = true
	c.state.Active = "active"
	c.setConnectedLabel()
	c.state.Latency = "87 ms"
	c.state.Download = "24.8 Mbps"
	c.state.Upload = "3.2 Mbps"
	return nil
}
func (c *demoController) Disconnect() error {
	c.mu.Lock()
	defer c.mu.Unlock()
	c.state.Connected = false
	c.state.Active = "inactive"
	c.state.State = "Disconnected · DEMO"
	c.state.Latency = ""
	c.state.Download = ""
	c.state.Upload = ""
	return nil
}
func (c *demoController) Reconnect() error {
	c.mu.Lock()
	defer c.mu.Unlock()
	if !c.state.Connected {
		return errors.New("demo connection is stopped")
	}
	c.setConnectedLabel()
	return nil
}
func (c *demoController) SelectProfile(name string) error {
	c.mu.Lock()
	defer c.mu.Unlock()
	c.state.Location = name
	return nil
}

func (c *demoController) setConnectedLabel() {
	carrier := "QUIC"
	if c.state.Transport == "HTTPS only" {
		carrier = "HTTPS"
	}
	c.state.State = "Connected via " + carrier + " · DEMO"
}
func (c *demoController) SetMaintenance(value string) error {
	if value != "Active" && value != "Passive" {
		return errors.New("invalid maintenance mode")
	}
	c.mu.Lock()
	defer c.mu.Unlock()
	c.state.Maintenance = value
	return nil
}
func (c *demoController) SetTransport(value string) error {
	if value != "AUTO" && value != "QUIC only" && value != "HTTPS only" {
		return errors.New("invalid transport policy")
	}
	c.mu.Lock()
	defer c.mu.Unlock()
	c.state.Transport = value
	if c.state.Connected {
		c.setConnectedLabel()
	}
	return nil
}
