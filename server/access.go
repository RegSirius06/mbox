package main

// Subscription policy is local to one Origin. The existing authenticated
// installation ID is the only device input taken from the transport.
import (
	"bufio"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"time"
)

type accessState struct {
	Period    *accessPeriod `json:"period,omitempty"`
	Version   int           `json:"version"`
	Exhausted bool          `json:"exhausted,omitempty"`
	Devices   int           `json:"device_limit"`
	Traffic   int64         `json:"traffic_limit_bytes"`
	Used      int64         `json:"traffic_used_bytes"`
	Bound     []binding     `json:"bound"`
}
type binding struct {
	Scope string `json:"scope"`
	ID    string `json:"id"`
}
type accessEntry struct {
	mu       sync.Mutex
	state    accessState
	reserved int64
}
type accessManager struct {
	dir     string
	records sync.Map
	now     func() int64 // Optional clock for deterministic policy tests.
}

var subscriptions accessManager

type accessQuery struct {
	Handle   string `json:"handle"`
	Scope    string `json:"scope"`
	ID       string `json:"id"`
	Activate bool   `json:"activate"`
}
type accessChange struct {
	ExpectedPeriod json.RawMessage `json:"expected_period,omitempty"`
	Period         *periodChange   `json:"period,omitempty"`
	PeriodDays     *int64          `json:"period_days,omitempty"`
	PeriodAnchor   *int64          `json:"period_anchor,omitempty"`
	Devices        *int            `json:"devices"`
	Traffic        *int64          `json:"bytes"`
	ResetDevices   bool            `json:"reset_devices"`
	ResetTraffic   bool            `json:"reset_traffic"`
}
type accessReport struct {
	PeriodAPI int           `json:"period_api"`
	Period    *accessPeriod `json:"period,omitempty"`
	Devices   int           `json:"device_limit"`
	Count     int           `json:"device_used"`
	Traffic   int64         `json:"traffic_limit_bytes"`
	Used      int64         `json:"traffic_used_bytes"`
	Reasons   []string      `json:"reasons"`
}

func validDigest(s string) bool {
	_, err := hex.DecodeString(s)
	return len(s) == 64 && err == nil && strings.ToLower(s) == s
}
func (a *accessState) valid() bool {
	if a.Period != nil && !a.Period.valid() {
		return false
	}
	if a.Devices < 0 || a.Devices > 64 || a.Traffic < 0 || a.Used < 0 || len(a.Bound) > 64 {
		return false
	}
	for _, b := range a.Bound {
		if !validDigest(b.Scope) || !validDigest(b.ID) {
			return false
		}
	}
	return true
}
func (m *accessManager) load(dir string) error {
	entries, err := os.ReadDir(dir)
	if err != nil {
		return err
	}
	m.dir = dir
	for _, f := range entries {
		if strings.HasPrefix(f.Name(), ".pending-") {
			continue
		}
		h := strings.TrimSuffix(f.Name(), ".json")
		if !validOpaqueAuthHandle(h) || f.Name() != h+".json" || strings.ToLower(h) != h || !f.Type().IsRegular() {
			return errors.New("invalid access record")
		}
		data, err := os.ReadFile(filepath.Join(dir, f.Name()))
		var s accessState
		if err != nil || json.Unmarshal(data, &s) != nil || s.Version != s.diskVersion() || !s.valid() {
			return errors.New("unreadable access policy")
		}
		m.records.Store(h, &accessEntry{state: s, reserved: s.Used})
	}
	return nil
}

// Reserve ahead on disk so a crash cannot refund transferred bytes. A clean
// shutdown checkpoints the exact count. Only quota-enabled accounts write.
func (m *accessManager) save(h string, s accessState) error {
	if !validOpaqueAuthHandle(h) || !s.valid() || m.dir == "" {
		return errors.New("invalid access state")
	}
	s.Version = s.diskVersion()
	f, err := os.CreateTemp(m.dir, ".pending-")
	if err != nil {
		return err
	}
	defer os.Remove(f.Name())
	if err = json.NewEncoder(f).Encode(s); err == nil {
		err = f.Sync()
	}
	if e := f.Close(); err == nil {
		err = e
	}
	if err != nil {
		return err
	}
	if err = os.Rename(f.Name(), filepath.Join(m.dir, h+".json")); err != nil {
		return err
	}
	dir, err := os.Open(m.dir)
	if err != nil {
		return err
	}
	defer dir.Close()
	return dir.Sync()
}

func (m *accessManager) checkpoint() {
	m.records.Range(func(h, v any) bool {
		entry := v.(*accessEntry)
		entry.mu.Lock()
		defer entry.mu.Unlock()
		if entry.reserved != entry.state.Used && m.save(h.(string), entry.state) == nil {
			entry.reserved = entry.state.Used
		}
		return true
	})
}
func (s accessState) report() accessReport {
	out := accessReport{Devices: s.Devices, Count: len(s.Bound), Traffic: s.Traffic, Used: s.Used, Reasons: []string{}}
	out.PeriodAPI, out.Period = 1, s.Period
	if s.Period != nil && s.Period.End == 0 {
		out.Reasons = append(out.Reasons, "period_expired")
	}
	if s.Traffic > 0 && (s.Exhausted || s.Used >= s.Traffic) {
		out.Reasons = append(out.Reasons, "traffic_limit")
	}
	return out
}
func (m *accessManager) configure(h string, c accessChange) (accessReport, error) {
	if !validOpaqueAuthHandle(h) || m.dir == "" {
		return accessReport{}, errors.New("access policy unavailable")
	}
	raw, _ := m.records.LoadOrStore(h, &accessEntry{})
	e := raw.(*accessEntry)
	e.mu.Lock()
	defer e.mu.Unlock()
	now := m.unixTime()
	if err := m.rollLocked(h, e, now); err != nil {
		return accessReport{}, err
	}
	s := e.state
	// Explicit JSON null means "expect no schedule". Settle first so an
	// edit crossing a renewal cannot restore already consumed credits.
	if c.ExpectedPeriod != nil {
		var expected *accessPeriod
		if json.Unmarshal(c.ExpectedPeriod, &expected) != nil ||
			(expected == nil) != (s.Period == nil) ||
			(expected != nil && *expected != *s.Period) {
			return accessReport{}, errors.New("period changed; reload before editing")
		}
	}
	periodChanged, err := s.editPeriod(c, now)
	if err != nil {
		return accessReport{}, err
	}
	if c.ResetDevices {
		s.Bound = nil
	}
	if c.ResetTraffic {
		s.Exhausted = false
		s.Used = 0
	}
	if c.Devices != nil {
		s.Devices = *c.Devices
		if s.Devices == 0 {
			s.Bound = nil
		}
	}
	if c.Traffic != nil {
		if *c.Traffic != s.Traffic {
			s.Exhausted = false
		}
		s.Traffic = *c.Traffic
		if s.Traffic == 0 {
			s.Used = 0
		}
	}
	if s.Devices < len(s.Bound) {
		return accessReport{}, errors.New("release device slots first")
	}
	if periodChanged || c.Devices != nil || c.Traffic != nil || c.ResetDevices || c.ResetTraffic {
		if err := m.save(h, s); err != nil {
			return accessReport{}, err
		}
		e.state = s
		e.reserved = s.Used
	}
	return s.report(), nil
}
func (m *accessManager) query(q accessQuery) (accessReport, error) {
	if !validOpaqueAuthHandle(q.Handle) {
		return accessReport{}, errors.New("bad identity")
	}
	raw, ok := m.records.Load(q.Handle)
	if !ok {
		return accessState{}.report(), nil
	}
	e := raw.(*accessEntry)
	e.mu.Lock()
	defer e.mu.Unlock()
	if err := m.rollLocked(q.Handle, e, m.unixTime()); err != nil {
		return accessReport{}, err
	}
	s := e.state
	out := s.report()
	if s.Devices == 0 {
		return out, nil
	}
	b := binding{q.Scope, q.ID}
	for _, old := range s.Bound {
		if old == b {
			return out, nil
		}
	}
	switch {
	case !validDigest(q.Scope) || !validDigest(q.ID):
		out.Reasons = append(out.Reasons, "device_required")
	case len(s.Bound) >= s.Devices:
		out.Reasons = append(out.Reasons, "device_limit")
	case !q.Activate:
		out.Reasons = append(out.Reasons, "activate")
	case len(out.Reasons) == 0:
		s.Bound = append(s.Bound, b)
		disk := s
		disk.Used = e.reserved
		if err := m.save(q.Handle, disk); err != nil {
			return accessReport{}, err
		}
		e.state = s
		out = s.report()
	}
	return out, nil
}
func deviceTag(scope, id string) string {
	return fmt.Sprintf("%x", sha256.Sum256([]byte(scope+":"+id)))
}
func (m *accessManager) allow(h, device string, n int) bool {
	raw, ok := m.records.Load(h)
	if !ok {
		return true
	}
	e := raw.(*accessEntry)
	e.mu.Lock()
	defer e.mu.Unlock()
	if e.state.Period != nil {
		if err := m.rollLocked(h, e, m.unixTime()); err != nil || e.state.Period.End == 0 {
			return false
		}
	}
	s := &e.state
	if s.Devices > 0 {
		registered := false
		if validOpaqueAuthHandle(device) {
			for _, b := range s.Bound {
				if b.ID == deviceTag(b.Scope, device) {
					registered = true
					break
				}
			}
		}
		if !registered {
			return false
		}
	}
	if s.Traffic == 0 {
		return true
	}
	if s.Exhausted || s.Used >= s.Traffic || n < 0 {
		return false
	}
	if int64(n) > s.Traffic-s.Used {
		// Never forward a partial datagram or charge bytes we did not admit.
		s.Exhausted = true
		if m.save(h, *s) == nil {
			e.reserved = s.Used
		}
		return false
	}
	if n == 0 {
		return true
	}
	next := s.Used + int64(n)
	if next > e.reserved {
		disk := *s
		disk.Used = next + min(int64(64*1024-1), s.Traffic-next)
		if m.save(h, disk) != nil {
			return false
		}
		e.reserved = disk.Used
	}
	s.Used = next
	return true
}
func (s *session) allowTraffic(n int) bool {
	// Physical carrier bytes include replay, framing and keepalives. Bill only
	// logical stream traffic and UDP payload passing the upstream boundary.
	return s.mbd3 != nil || subscriptions.allow(s.clientID, s.deviceID, n)
}

// Separate endpoint for the subscription issuer. No administrative methods.
func startAccess(path string) (net.Listener, error) {
	dir := os.Getenv("MBOX_ACCESS_DIR")
	if dir == "" {
		return nil, nil
	}
	if err := subscriptions.load(dir); err != nil {
		return nil, err
	}
	name := filepath.Join(filepath.Dir(path), "subscriptions.sock")
	if st, err := os.Lstat(name); err == nil {
		if st.Mode()&os.ModeSocket == 0 {
			return nil, errors.New("unexpected subscription socket file")
		}
		if err = os.Remove(name); err != nil {
			return nil, err
		}
	}
	ln, err := net.Listen("unix", name)
	if err != nil {
		return nil, err
	}
	if err = os.Chmod(name, 0660); err != nil {
		ln.Close()
		return nil, err
	}
	go credentialAdminLoopWithHandler(ln, subscriptions.serve)
	return ln, nil
}

func (m *accessManager) serve(conn net.Conn) {
	defer conn.Close()
	conn.SetDeadline(time.Now().Add(3 * time.Second))
	line, err := bufio.NewReader(io.LimitReader(conn, 1024)).ReadBytes('\n')
	var q accessQuery
	if err != nil || json.Unmarshal(line, &q) != nil {
		return
	}
	result, err := m.query(q)
	if err == nil {
		json.NewEncoder(conn).Encode(result)
	}
}
