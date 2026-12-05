package main

import (
	"context"
	"errors"
	"log"
	"sync"
	"time"

	aptcp "github.com/Doctorgth/ptcp_go"
	"github.com/RegSirius06/mbox/common/aptcpbridge"
	"github.com/RegSirius06/mbox/common/mbd3"
)

var serverAPTCPBuffer = mbd3.DefaultBuffer

// One local APTCP endpoint and one logical mux, bound to the authenticated
// account/device/egress of the enclosing Noise carrier. No global listener
// or external APTCP port is introduced. Cross-carrier attachment is #51.
type mbd3Origin struct {
	rootID     string
	activateMu sync.Mutex
	// fields below until detachedAt are protected by sessionsMu
	activeID         string
	activeGeneration uint64
	nextGeneration   uint64
	bound            bool
	closed           bool
	detachedAt       time.Time
	srv              *aptcp.Server
	pipe             *aptcpbridge.PipeListener
	logical          *session
	reserved         int
	ctx              context.Context
	cancel           context.CancelFunc
	mu               sync.Mutex
	peer             *aptcp.Socket
	stopped          bool
	once             sync.Once
}

func newMBD3Origin(id string, s *session) (*mbd3Origin, error) {
	// The upstream limit is soft; reserve both configured buffers plus room for
	// bounded frames. This is admission accounting, not an exact RSS guarantee.
	reserved := 2 * (serverAPTCPBuffer + mbd3.MaxPhysicalFrame)
	if !reserveGlobalQueued(reserved) {
		return nil, errors.New("MBD3 admission budget exhausted")
	}
	ln := aptcpbridge.NewPipeListener()
	srv := aptcp.NewServer("", 0, mbd3.SessionTimeout, nil)
	if err := srv.StartListener(ln); err != nil {
		_ = ln.Close()
		releaseGlobalQueued(reserved)
		return nil, err
	}
	ctx, cancel := context.WithCancel(context.Background())
	m := &mbd3Origin{rootID: id, srv: srv, pipe: ln, reserved: reserved, ctx: ctx, cancel: cancel,
		logical: &session{mbd3Logical: true, upstreamAddr: s.upstreamAddr, clientID: s.clientID, accountID: s.accountID, deviceID: s.deviceID, crypto: s.crypto, streams: make(map[uint32]*stream), downReady: make(chan struct{}, 1), done: make(chan struct{})}}
	m.logical.mbd3UDPOrigin = m
	return m, nil
}
func (m *mbd3Origin) stop(id string) {
	m.once.Do(func() {
		sessionsMu.Lock()
		m.closed = true
		if mbd3Origins[m.rootID] == m {
			delete(mbd3Origins, m.rootID)
		}
		carriers := map[string]*session{}
		for id, s := range sessions {
			if s.mbd3 == m {
				carriers[id] = s
				delete(sessions, id)
			}
		}
		sessionsMu.Unlock()
		m.cancel()
		for id, s := range carriers {
			closeSessionState(id, s)
		}
		m.mu.Lock()
		m.stopped = true
		p := m.peer
		m.mu.Unlock()
		closeSessionState(id, m.logical)
		if p != nil {
			_ = p.Close()
		}
		_ = m.srv.Close()
		releaseGlobalQueued(m.reserved)
	})
}
func (m *mbd3Origin) run(id string, outer *session) {
	// Registration precedes this worker; every failure closes only this carrier
	// and its own logical mux, never another logical session.
	defer m.stop(id)
	ctx, cancel := context.WithTimeout(m.ctx, 30*time.Second)
	defer cancel()
	p, err := m.srv.AcceptContext(ctx)
	if err != nil {
		return
	}
	m.mu.Lock()
	if m.stopped {
		m.mu.Unlock()
		_ = p.Close()
		return
	}
	m.peer = p
	m.mu.Unlock()
	p.SetBufferSizeLimit(serverAPTCPBuffer)
	stop := context.AfterFunc(ctx, func() { _ = p.Close() })
	err = mbd3.Bind(p, outer.crypto.controlKey, p.SessionID(), false)
	if !stop() && err == nil {
		err = context.DeadlineExceeded
	}
	if err != nil {
		return
	}
	cancel()
	if !markMBD3Bound(m) {
		return
	}
	log.Print("MBD3 code=APTCP_BOUND")
	// The origin accepts exactly one logical APTCP session per Noise carrier.
	// A later physical RESUME does not produce a new Accept.
	go func() {
		for {
			extra, err := m.srv.AcceptContext(m.ctx)
			if err != nil {
				return
			}
			_ = extra.Close()
		}
	}()
	go func() {
		defer p.Close()
		for {
			select {
			case <-m.logical.done:
				return
			case <-m.logical.downReady:
			}
			for {
				m.logical.mu.Lock()
				batch := popDownBatchLocked(m.logical, 64*1024+9)
				m.logical.mu.Unlock()
				if len(batch) == 0 {
					break
				}
				if err := mbd3.Write(p, batch); err != nil {
					return
				}
			}
		}
	}()
	for {
		frame, err := mbd3.ReadMuxFrame(p)
		if err != nil {
			return
		}
		if err = walkFrames(frame, func(streamID uint32, typ byte, payload []byte) error {
			if typ == frameUDPData {
				return errors.New("MBD3 UDP payload must use physical carrier")
			}
			if streamID == 0 && (typ != framePing || len(payload) != 16) {
				return errors.New("MBD3 invalid control frame")
			}
			return handleFrame(m.logical, streamID, typ, payload)
		}); err != nil {
			return
		}
	}
}
