package main

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"log"
	"net"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"runtime"
	"sync"
	"sync/atomic"
	"time"
)

// Java supplies only app-private gateway coordinates; never dial a public
// address directly. The canonical base URL remains the imported HTTPS URL.
type mbd3Descriptor struct {
	Generation      uint64 `json:"generation"`
	HTTPSGeneration uint64 `json:"https_generation"`
	QUICGeneration  uint64 `json:"quic_generation"`
	HTTPS           string `json:"https"`
	Token           string `json:"token"`
	QUIC            string `json:"quic"`
	Failback        bool   `json:"failback"`
	Active          *bool  `json:"active"`
}
type mbd3Candidate struct {
	path, endpoint string
	generation     uint64
	http           *http.Client
}
type mbd3PathManager struct {
	file              string
	psk, pub          []byte
	preferred         bool
	previous          string
	freshQUIC         uint64
	retryOtherThan    string
	nextProbe         time.Time
	burstGeneration   uint64
	failures          int
	confirmations     int
	confirmGeneration uint64
	nextStandby       time.Time
	standby           *tunnel
	standbyOpened     time.Time
	standbyPing       time.Time
}

// Unknown/missing policy uses passive behavior on Android; CLI keeps its historical health policy.
func (m *mbd3PathManager) activeMaintenance() bool {
	if m == nil {
		return true
	}
	d, err := m.descriptor()
	return err == nil && (d.Active == nil || *d.Active)
}

func (m *mbd3PathManager) descriptor() (mbd3Descriptor, error) {
	var d mbd3Descriptor
	f, err := os.Open(m.file)
	if err != nil {
		return d, errors.New("MBD3 carrier descriptor unavailable")
	}
	defer f.Close()
	raw, err := io.ReadAll(io.LimitReader(f, 8193))
	if err != nil || len(raw) > 8192 {
		return d, errors.New("MBD3 invalid carrier descriptor")
	}
	if json.Unmarshal(raw, &d) != nil || d.Generation == 0 {
		return d, errors.New("MBD3 invalid carrier descriptor")
	}
	return d, nil
}

type mbd3QUICTransport struct {
	tr     *http.Transport
	origin *url.URL
	fresh  atomic.Bool
}

func (t *mbd3QUICTransport) RoundTrip(req *http.Request) (*http.Response, error) {
	if req == nil || req.URL == nil || !sameOrigin(t.origin, req.URL) {
		return nil, errors.New("MBD3 QUIC cross-origin request")
	}
	copyReq := req.Clone(req.Context())
	u := *req.URL
	u.Scheme = "http"
	u.Host = "127.0.0.1:18451"
	copyReq.URL = &u
	copyReq.Host = u.Host
	copyReq.Header.Del("X-Mbox-Fresh-Quic")
	if t.fresh.Swap(false) {
		copyReq.Header.Set("X-Mbox-Fresh-Quic", "1")
	}
	return t.tr.RoundTrip(copyReq)
}
func (t *mbd3QUICTransport) CloseIdleConnections() { t.tr.CloseIdleConnections() }
func (d mbd3Descriptor) candidates() ([]mbd3Candidate, error) {
	origin, err := url.Parse(base)
	if err != nil || origin.Scheme != "https" || origin.Hostname() == "" {
		return nil, errors.New("MBD3 Android requires HTTPS profile")
	}
	var out []mbd3Candidate
	makeClient := func(tr http.RoundTripper) *http.Client {
		return &http.Client{Transport: tr, Timeout: 15 * time.Second, CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse }}
	}
	if d.QUIC != "" {
		if d.QUICGeneration == 0 || !filepath.IsAbs(d.QUIC) || filepath.Clean(d.QUIC) != d.QUIC {
			return nil, errors.New("MBD3 invalid QUIC socket")
		}
		path := d.QUIC
		tr := &http.Transport{Proxy: nil, DisableCompression: true, DialContext: func(ctx context.Context, _, _ string) (net.Conn, error) {
			return (&net.Dialer{Timeout: 3 * time.Second}).DialContext(ctx, "unix", path)
		}, MaxIdleConnsPerHost: 8, IdleConnTimeout: 15 * time.Second}
		out = append(out, mbd3Candidate{"QUIC", path, d.QUICGeneration, makeClient(&mbd3QUICTransport{tr: tr, origin: origin})})
	}
	if d.HTTPS == "direct" {
		// Linux desktop opts into the existing direct Go HTTPS transport.
		// Android still requires the protected Cronet gateway; do not weaken it.
		if runtime.GOOS != "linux" || os.Getenv("MBOX_DESKTOP_DIRECT_HTTPS") != "1" || d.HTTPSGeneration == 0 || d.Token != "" {
			return nil, errors.New("MBD3 direct HTTPS candidate unavailable")
		}
		if os.Getenv("MBOX_HTTP_BRIDGE_ADDR") != "" || os.Getenv("MBOX_QUIC_UNIX") != "" {
			return nil, errors.New("MBD3 direct HTTPS cannot use an Android bridge")
		}
		c, err := newHTTPClient(base)
		if err != nil {
			return nil, err
		}
		out = append(out, mbd3Candidate{"HTTPS", d.HTTPS, d.HTTPSGeneration, c})
	} else if d.HTTPS != "" {
		host, _, err := net.SplitHostPort(d.HTTPS)
		if d.HTTPSGeneration == 0 || err != nil || net.ParseIP(host) == nil || !net.ParseIP(host).IsLoopback() || len(d.Token) == 0 || len(d.Token) > 512 {
			return nil, errors.New("MBD3 invalid Cronet gateway")
		}
		out = append(out, mbd3Candidate{"HTTPS", d.HTTPS, d.HTTPSGeneration, makeClient(&androidBridgeTransport{addr: d.HTTPS, token: d.Token, origin: origin})})
	}
	if len(out) == 0 {
		return nil, errors.New("MBD3 no protected gateways")
	}
	return out, nil
}

// Noise preflight uses a fresh ephemeral handshake. The Origin validates the
// account and route but registers no session. Only the winner opens a carrier.
// On-demand path latency is authenticated preflight RTT, not ICMP or egress RTT.
func (m *mbd3PathManager) measurePaths(ctx context.Context) {
	if m == nil {
		return
	}
	d, err := m.descriptor()
	if err != nil {
		log.Print("NET stage=MBD3 code=PATH_PROBE_UNAVAILABLE")
		return
	}
	cs, err := d.candidates()
	if err != nil {
		log.Print("NET stage=MBD3 code=PATH_PROBE_UNAVAILABLE")
		return
	}
	ctx, cancel := context.WithTimeout(ctx, 5*time.Second)
	defer cancel()
	for _, name := range []string{"QUIC", "HTTPS"} {
		found := false
		for _, c := range cs {
			if c.path == name {
				found = true
				break
			}
		}
		if !found {
			log.Printf("NET stage=MBD3 code=PATH_RTT path=%s ms=-1", name)
		}
	}
	var wg sync.WaitGroup
	for _, candidate := range cs {
		wg.Add(1)
		go func(c mbd3Candidate) {
			defer wg.Done()
			defer c.http.CloseIdleConnections()
			start := time.Now()
			if m.probe(ctx, c) != nil {
				log.Printf("NET stage=MBD3 code=PATH_RTT path=%s ms=-1", c.path)
			} else {
				log.Printf("NET stage=MBD3 code=PATH_RTT path=%s ms=%d", c.path, time.Since(start).Milliseconds())
			}
		}(candidate)
	}
	wg.Wait()
}

func (m *mbd3PathManager) probe(ctx context.Context, c mbd3Candidate) (result error) {
	defer func() {
		if result != nil && ctx.Err() != context.Canceled {
			log.Printf("NET stage=MBD3 code=PREFLIGHT_FAILED_%s", c.path)
		}
	}()
	body, hs, err := buildOpenRequestWithKeys(deviceID, m.psk, m.pub, "", [32]byte{}, true)
	if err != nil {
		log.Printf("NET stage=MBD3 code=PREFLIGHT_BUILD_%s", c.path)
		return err
	}
	t := &tunnel{http: c.http}
	reply, status, err := t.requestOpenContext(ctx, "POST", base+camouflage.OpenPath, body)
	if err != nil || status != http.StatusOK {
		if ctx.Err() == nil {
			if status >= 100 && status < 600 && status != http.StatusOK {
				log.Printf("NET stage=MBD3 code=PREFLIGHT_HTTP_%d_%s", status, c.path)
				if err == nil {
					return openHTTPStatusError(status)
				}
			} else {
				log.Printf("NET stage=MBD3 code=PREFLIGHT_EXCHANGE_%s", c.path)
			}
		}
		return errors.New("MBD3 candidate unavailable")
	}
	_, _, err = finishClientHandshake(hs, reply)
	if err != nil {
		log.Printf("NET stage=MBD3 code=PREFLIGHT_REPLY_%s", c.path)
	}
	return err
}

// Cancellation reaches both local gateway socket types. Never issue competing
// APTCP RESUMEs: only the selected preflight winner is passed to openTunnelHTTP.
func raceMBD3Candidates(ctx context.Context, candidates []mbd3Candidate, probe func(context.Context, mbd3Candidate) error) (mbd3Candidate, error) {
	return raceMBD3Preferred(ctx, candidates, probe, "")
}

func raceMBD3Preferred(ctx context.Context, candidates []mbd3Candidate, probe func(context.Context, mbd3Candidate) error, previous string) (mbd3Candidate, error) {
	return raceMBD3Recovery(ctx, candidates, probe, previous, "")
}

func raceMBD3Recovery(ctx context.Context, candidates []mbd3Candidate, probe func(context.Context, mbd3Candidate) error, previous, avoid string) (mbd3Candidate, error) {
	// Cold starts collect both RTTs. In recovery a verified first choice
	// cannot be displaced, so a stalled alternative must not delay RESUME.
	firstChoice := ""
	if previous != "" {
		firstChoice = "QUIC"
		if avoid == "QUIC" {
			firstChoice = "HTTPS"
		}
	}
	return selectCarrier(ctx, candidates, probe, firstChoice, 5*time.Second)
}

var errMBD3Preflight404 = errors.New("all MBD3 preflights returned HTTP 404")

// Both authenticated measurements share a deadline. An HTTP response alone
// cannot win. QUIC has priority unless its last real OPEN/RESUME failed.
func selectCarrier(parent context.Context, cs []mbd3Candidate, probe func(context.Context, mbd3Candidate) error, firstChoice string, budget time.Duration) (winner mbd3Candidate, err error) {
	winner, _, err = selectCarrierPair(parent, cs, probe, firstChoice, budget)
	return winner, err
}

// Only timely, authenticated preflights can supply a second choice for a cold OPEN.
func selectCarrierPair(parent context.Context, cs []mbd3Candidate, probe func(context.Context, mbd3Candidate) error, firstChoice string, budget time.Duration) (winner, alternate mbd3Candidate, err error) {
	ctx, cancel := context.WithTimeout(parent, budget)
	deadline, _ := ctx.Deadline()
	type sample struct {
		candidate mbd3Candidate
		ms        int64
		notFound  bool
	}
	results := make(chan sample, len(cs))
	for _, c := range cs {
		go func(c mbd3Candidate) {
			start := time.Now()
			ms := int64(-1)
			probeErr := probe(ctx, c)
			timely := ctx.Err() == nil && time.Now().Before(deadline)
			if probeErr == nil && timely {
				ms = time.Since(start).Milliseconds()
			}
			results <- sample{c, ms, timely && probeErr == openHTTPStatusError(http.StatusNotFound)}
		}(c)
	}
	defer func() {
		cancel()
		for _, c := range cs {
			if c.http != nil && c.http != winner.http {
				c.http.CloseIdleConnections()
			}
		}
	}()
	readings := map[string]int64{"QUIC": -1, "HTTPS": -1}
	notFound := 0
collect:
	for range cs {
		var r sample
		select {
		case r = <-results:
		case <-ctx.Done():
			// A timely authenticated result can already be queued when the
			// timer wins select. Drain ready samples without extending the budget.
			select {
			case r = <-results:
			default:
				break collect
			}
		}
		c := r.candidate
		if r.notFound {
			notFound++
		}
		readings[c.path] = r.ms
		if r.ms < 0 {
			continue
		}
		if c.path == firstChoice {
			winner = c
			break collect
		}
		if winner.http == nil || c.path == "QUIC" {
			alternate, winner = winner, c
		} else {
			alternate = c
		}
	}
	if parent.Err() != nil {
		return mbd3Candidate{}, mbd3Candidate{}, parent.Err()
	}
	for _, name := range []string{"QUIC", "HTTPS"} {
		log.Printf("NET stage=MBD3 code=PATH_RTT path=%s ms=%d", name, readings[name])
	}
	if winner.http == nil {
		if notFound > 0 && notFound == len(cs) {
			return mbd3Candidate{}, mbd3Candidate{}, errMBD3Preflight404
		}
		// Workers can still be unwinding when the caller exits on a failed cold start.
		if ctx.Err() == context.DeadlineExceeded {
			log.Print("NET stage=MBD3 code=PREFLIGHT_DEADLINE")
		}
		return mbd3Candidate{}, mbd3Candidate{}, errors.New("MBD3 no authenticated carrier")
	}
	return winner, alternate, nil
}

func (m *mbd3PathManager) candidates() ([]mbd3Candidate, error) {
	d, err := m.descriptor()
	if err != nil {
		return nil, err
	}
	return d.candidates()
}

func (m *mbd3PathManager) choose(ctx context.Context) (mbd3Candidate, error) {
	preferred := m.preferred
	m.preferred = false
	cs, err := m.candidates()
	if err != nil {
		return mbd3Candidate{}, err
	}
	if preferred {
		for _, c := range cs {
			if c.path == "QUIC" {
				pctx, cancel := context.WithTimeout(ctx, 5*time.Second)
				err := m.probe(pctx, c)
				cancel()
				if err == nil {
					for _, other := range cs {
						if other.http != c.http {
							other.http.CloseIdleConnections()
						}
					}
					return c, nil
				}
				break
			}
		}
		for _, c := range cs {
			c.http.CloseIdleConnections()
		}
		return mbd3Candidate{}, errors.New("MBD3 QUIC promotion no longer available")
	}
	// Cold start and recovery share the same preference. No cooldown blocks recovery.
	if m.freshQUIC != 0 {
		for _, c := range cs {
			if c.path == "QUIC" && c.generation == m.freshQUIC {
				c.http.Transport.(*mbd3QUICTransport).fresh.Store(true)
			}
		}
		m.freshQUIC = 0
	}
	return raceMBD3Recovery(ctx, cs, m.probe, m.previous, m.retryOtherThan)
}

func (m *mbd3PathManager) quicFailed(now time.Time) {
	m.confirmations = 0
	delays := [...]time.Duration{30 * time.Second, time.Minute, 2 * time.Minute, 5 * time.Minute}
	limit := 5 * time.Minute
	if m.activeMaintenance() {
		m.nextProbe = now.Add(activeProbeInterval)
		return
	}
	i := min(m.failures, len(delays)-1)
	m.nextProbe = now.Add(min(limit, jitterDuration(delays[i], 20)))
	if m.failures < len(delays) {
		m.failures++
	}
}

const (
	activeProbeInterval = 15 * time.Second
	activeProbeLimit    = 5
	activeProbePause    = 30 * time.Minute
)

// Android replaces the protected QUIC gateway on handover. Screen changes
// only rewrite the descriptor, so do not key the pause to d.Generation.
func (m *mbd3PathManager) syncBurst(d mbd3Descriptor, path string, now time.Time) {
	var generation uint64
	if path == "HTTPS" && d.Failback && d.Active != nil && *d.Active &&
		d.HTTPS != "" && d.HTTPS != "direct" && d.QUIC != "" {
		generation = d.QUICGeneration
	}
	if generation == m.burstGeneration {
		return
	}
	m.burstGeneration = generation
	m.failures, m.confirmations, m.confirmGeneration = 0, 0, 0
	m.nextProbe = time.Time{}
	m.nextStandby = time.Time{}
	if generation != 0 {
		m.nextProbe = now.Add(activeProbeInterval)
	}
}

func (m *mbd3PathManager) burstPaused(now time.Time) bool {
	return m.burstGeneration != 0 && m.failures >= activeProbeLimit && now.Before(m.nextProbe)
}

func (m *mbd3PathManager) probeDelay(now time.Time, normal time.Duration) time.Duration {
	if m == nil || m.burstGeneration == 0 {
		return normal
	}
	// Never delay normal health checks or start concurrent probes.
	return min(normal, max(0, m.nextProbe.Sub(now)))
}

func (m *mbd3PathManager) probeFailed(start, end time.Time) {
	if m.burstGeneration == 0 {
		m.quicFailed(end)
		return
	}
	m.confirmations = 0
	if m.failures >= activeProbeLimit {
		m.failures = 0 // the previous pause elapsed before this attempt
	}
	m.failures++
	if m.failures >= activeProbeLimit {
		m.nextProbe = end.Add(activeProbePause)
	} else {
		m.nextProbe = start.Add(activeProbeInterval)
	}
}

func (m *mbd3PathManager) shouldReplace(ctx context.Context, current *tunnel) bool {
	d, err := m.descriptor()
	if err != nil {
		return false // retain a working carrier while the descriptor is unavailable
	}
	m.syncBurst(d, current.mbd3Path, mbd3WallNow())
	endpoint, generation := d.HTTPS, d.HTTPSGeneration
	if current.mbd3Path == "QUIC" {
		endpoint, generation = d.QUIC, d.QUICGeneration
	}
	if endpoint == "" || endpoint != current.mbd3Endpoint || generation != current.mbd3Generation {
		return true
	}
	if current.mbd3Path != "HTTPS" || !d.Failback || d.QUIC == "" {
		return false
	}
	if m.nextProbe.IsZero() {
		delay := 30 * time.Second
		if m.activeMaintenance() {
			delay = 10 * time.Second
		}
		m.nextProbe = mbd3WallNow().Add(delay)
		return false
	}
	// Switching to active maintenance must not inherit a five-minute passive cooldown.
	if m.burstGeneration == 0 && m.activeMaintenance() {
		if limit := mbd3WallNow().Add(time.Minute); m.nextProbe.After(limit) {
			m.nextProbe = limit
		}
	}
	if mbd3WallNow().Before(m.nextProbe) {
		return false
	}
	now := mbd3WallNow()
	cs, err := d.candidates()
	if err != nil {
		m.probeFailed(now, mbd3WallNow())
		return false
	}
	defer func() {
		for _, c := range cs {
			c.http.CloseIdleConnections()
		}
	}()
	for _, c := range cs {
		if c.path == "QUIC" {
			pctx, cancel := context.WithTimeout(ctx, 5*time.Second)
			e := m.probe(pctx, c)
			cancel()
			if e == nil {
				log.Print("NET stage=MBD3 code=FAILBACK_PROBE_OK")
				return m.probeSucceeded(c.generation, mbd3WallNow())
			}
			log.Print("NET stage=MBD3 code=FAILBACK_PROBE_FAILED")
		}
	}
	m.probeFailed(now, mbd3WallNow())
	return false
}

func (m *mbd3PathManager) probeSucceeded(generation uint64, now time.Time) bool {
	if m.confirmGeneration != generation {
		m.confirmations = 0
	}
	m.confirmGeneration = generation
	m.confirmations++
	if m.burstGeneration != 0 {
		m.failures = 0
		m.nextProbe = now.Add(activeProbeInterval)
	}
	if m.confirmations < 2 {
		if m.burstGeneration == 0 {
			m.nextProbe = now.Add(10 * time.Second)
		}
		return false
	}
	if m.burstGeneration == 0 {
		m.quicFailed(now)
	} else {
		m.confirmations = 0
	}
	m.preferred = true
	return true
}
