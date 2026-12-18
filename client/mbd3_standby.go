package main

import (
	"context"
	"log"
	"net/http"
	"time"

	"github.com/RegSirius06/mbox/common/noise"
)

// The sole supervisor owns one dormant, authenticated physical carrier.
// A standby is never attached to APTCP and never carries application data.
const (
	mbd3StandbyMaxAge   = 3 * time.Minute
	mbd3StandbyRetry    = time.Minute
	mbd3StandbyInterval = 20 * time.Second
	mbd3StandbyTimeout  = 3 * time.Second
)

func mbd3StandbyUsable(t, current *tunnel, d mbd3Descriptor, opened, now time.Time) bool {
	if t == nil || current == nil || t == current || t.healthWake != nil ||
		d.Active == nil || !*d.Active || opened.IsZero() || now.Before(opened) ||
		now.Sub(opened) >= mbd3StandbyMaxAge || t.mbd3Path == current.mbd3Path ||
		t.mbd3Generation == 0 || t.mbd3Endpoint == "" {
		return false
	}
	select {
	case <-t.done:
		return false
	default:
	}
	switch t.mbd3Path {
	case "QUIC":
		return d.QUIC == t.mbd3Endpoint && d.QUICGeneration == t.mbd3Generation
	case "HTTPS":
		return d.HTTPS == t.mbd3Endpoint && d.HTTPSGeneration == t.mbd3Generation
	default:
		return false
	}
}

// An empty signed DOWN refreshes the existing Origin carrier without
// activation. A 204 alone does NOT prove authenticated remote liveness;
// only the usual APTCP RESUME and logical PING may mark it CONNECTED.
func mbd3StandbyDown(ctx context.Context, t *tunnel) bool {
	if t == nil || t.healthWake != nil || ctx.Err() != nil {
		return false
	}
	u, _, err := t.newDownRequestURL(base+camouflage.DownPath+t.sid, true)
	if err != nil {
		return false
	}
	body, status, err := t.requestRawContext(ctx, http.MethodGet, u, nil, false)
	return err == nil && ctx.Err() == nil && status == http.StatusNoContent && len(body) == 0
}

func (m *mbd3PathManager) dropStandby() {
	if m == nil || m.standby == nil {
		return
	}
	t := m.standby
	m.standby = nil
	m.standbyOpened = time.Time{}
	log.Printf("NET stage=MBD3 code=STANDBY_DROPPED_%s", t.mbd3Path)
	retireMBD3Carrier(t) // existing authenticated DETACH, never final CLOSE
}

func (m *mbd3PathManager) warmStandby(ctx context.Context, current *tunnel, root string, key [32]byte) {
	if m == nil {
		return
	}
	d, err := m.descriptor()
	now := mbd3WallNow()
	if ctx.Err() != nil || err != nil || current == nil {
		m.dropStandby()
		return
	}
	m.syncBurst(d, current.mbd3Path, now)
	if d.Active == nil || !*d.Active || root == "" || m.burstPaused(now) {
		m.dropStandby()
		return
	}
	// Never start background work on a carrier already known to be dead.
	select {
	case <-current.done:
		return
	default:
	}
	if m.standby != nil && !mbd3StandbyUsable(m.standby, current, d, m.standbyOpened, now) {
		m.dropStandby()
	}
	if m.standby != nil {
		if now.Before(m.standbyPing) {
			return
		}
		m.standbyPing = now.Add(mbd3StandbyInterval)
		pctx, cancel := context.WithTimeout(ctx, mbd3StandbyTimeout)
		ok := mbd3StandbyDown(pctx, m.standby)
		cancel()
		if !ok {
			log.Printf("NET stage=MBD3 code=STANDBY_DOWN_FAILED_%s", m.standby.mbd3Path)
			m.dropStandby()
			m.nextStandby = mbd3WallNow().Add(mbd3StandbyRetry)
		}
		return
	}
	// Do not run a separate QUIC OPEN retry loop while preflights fail.
	// Once QUIC responds, prepare it during the confirmation interval.
	if m.burstGeneration != 0 && m.confirmations == 0 {
		return
	}
	if now.Before(m.nextStandby) || ctx.Err() != nil {
		return
	}
	m.nextStandby = now.Add(mbd3StandbyRetry)
	cs, err := d.candidates()
	if err != nil {
		return
	}
	for _, candidate := range cs {
		if candidate.path == current.mbd3Path {
			candidate.http.CloseIdleConnections()
			continue
		}
		// Use the original root and existing ResumeProof; never create a second
		// logical session or issue another APTCP RESUME here.
		pctx, cancel := context.WithTimeout(ctx, mbd3StandbyTimeout)
		t, err := openTunnelHTTPPrepared(pctx, func() ([]byte, *noise.Handshake, error) {
			return buildOpenRequestWithKeys(deviceID, m.psk, m.pub, root, key, false)
		}, candidate.http)
		cancel()
		if err != nil {
			log.Printf("NET stage=MBD3 code=STANDBY_OPEN_FAILED_%s", candidate.path)
			candidate.http.CloseIdleConnections()
			continue
		}
		t.mbd3Path, t.mbd3Generation, t.mbd3Endpoint = candidate.path, candidate.generation, candidate.endpoint
		m.standby, m.standbyOpened = t, mbd3WallNow()
		m.standbyPing = m.standbyOpened.Add(mbd3StandbyInterval)
		// The protected gateway may have been replaced while OPEN was in flight.
		latest, err := m.descriptor()
		if ctx.Err() != nil || err != nil || !mbd3StandbyUsable(t, current, latest, m.standbyOpened, mbd3WallNow()) {
			m.dropStandby()
			continue
		}
		log.Printf("NET stage=MBD3 code=STANDBY_READY_%s", t.mbd3Path)
	}
}

// Manual reconnect, automatic reconnect and planned promotion all consume
// the same slot. The existing recovery loop is the only activation owner.
func (m *mbd3PathManager) takeStandby(ctx context.Context, current *tunnel) *tunnel {
	if m == nil || m.standby == nil {
		return nil
	}
	d, err := m.descriptor()
	if ctx.Err() != nil || err != nil || !mbd3StandbyUsable(m.standby, current, d, m.standbyOpened, mbd3WallNow()) {
		m.dropStandby()
		return nil
	}
	t := m.standby
	m.standby = nil
	m.standbyOpened = time.Time{}
	m.preferred = false
	m.retryOtherThan = t.mbd3Path
	m.nextStandby = time.Time{} // the new primary may prepare its own reserve
	log.Printf("NET stage=MBD3 code=STANDBY_USED_%s", t.mbd3Path)
	return t
}
