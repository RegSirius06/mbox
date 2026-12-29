package main

import (
	"context"
	"errors"
	"log"
	"sync"
	"sync/atomic"
	"time"

	aptcp "github.com/Doctorgth/ptcp_go"
	"github.com/RegSirius06/mbox/common/aptcpbridge"
	"github.com/RegSirius06/mbox/common/mbd3"
)

var serverAPTCPBuffer = mbd3.DefaultBuffer

// This subset of globalQueuedBytes is committed to APTCP, not traffic
// waiting in the shared queues.
var mbd3ReservedBytes atomic.Int64

func mbd3UDPQueueLimit() int64 {
	reserved := mbd3ReservedBytes.Load()
	return reserved + (int64(runtimeLimits.GlobalQueuedBytes)-reserved)*3/4
}

// One local APTCP endpoint and one logical mux, bound to the authenticated
// account/device/egress of the enclosing Noise carrier. No global listener
// or external APTCP port is introduced. Cross-carrier attachment is #51.
type mbd3Origin struct {
	rootID          string
	replacementOnly bool
	activateMu      sync.Mutex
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
	ctx              context.Context
	cancel           context.CancelFunc
	mu               sync.Mutex
	reserved         int
	peer             *aptcp.Socket
	stopped          bool
	once             sync.Once
}

func mbd3Reservation(buffer int) int { return 2 * (buffer + mbd3.MaxPhysicalFrame) }

func replacingBoundOrigin(s *session) bool {
	sessionsMu.Lock()
	defer sessionsMu.Unlock()
	candidate := &mbd3Origin{logical: s}
	for _, old := range mbd3Origins {
		if old.bound && !old.closed && sameMBD3Identity(candidate, old) {
			return true
		}
	}
	return false
}

// Keep a quarter of the shared budget available to traffic. As free space
// falls, divide what is left between several new arrivals instead of letting
// the first one take the last full pair of buffers. Never shrink a live socket.
// existing belongs to this same origin during a post-bind upgrade.
func reserveMBD3Buffers(existing int) int {
	limit := runtimeLimits.GlobalQueuedBytes
	full := mbd3Reservation(serverAPTCPBuffer)
	minimum := mbd3Reservation(mbd3.MinBuffer)
	for {
		used := globalQueuedBytes.Load()
		available := limit - limit/4 - int(used) + existing
		if available < minimum {
			return existing
		}
		target := min(full, max(minimum, (available/4)&^1))
		if target <= existing {
			return existing
		}
		if globalQueuedBytes.CompareAndSwap(used, used+int64(target-existing)) {
			return target
		}
	}
}

func newMBD3Origin(id string, s *session) (*mbd3Origin, error) {
	// Replacement may overlap its predecessor, but not take the space
	// required to complete the bind. Re-check the predecessor at registration.
	replacing := replacingBoundOrigin(s)
	reserved := 0
	if replacing {
		n := mbd3Reservation(mbd3.MinBuffer)
		if reserveGlobalQueuedWithHeadroom(n, mbd3.MaxPhysicalFrame+downOverheadReserve()) {
			reserved = n
		}
	} else {
		reserved = reserveMBD3Buffers(0)
	}
	if reserved == 0 {
		metricsCounters.openBufferRejects.Add(1)
		return nil, errors.New("MBD3 admission budget exhausted")
	}
	ln := aptcpbridge.NewPipeListener()
	srv := aptcp.NewServer("", 0, mbd3.SessionTimeout, nil)
	if err := srv.StartListener(ln); err != nil {
		_ = ln.Close()
		releaseGlobalQueued(reserved)
		return nil, err
	}
	mbd3ReservedBytes.Add(int64(reserved))
	ctx, cancel := context.WithCancel(context.Background())
	m := &mbd3Origin{rootID: id, srv: srv, pipe: ln, reserved: reserved, ctx: ctx, cancel: cancel,
		replacementOnly: replacing,
		logical:         &session{mbd3Logical: true, upstreamAddr: s.upstreamAddr, clientID: s.clientID, accountID: s.accountID, deviceID: s.deviceID, crypto: s.crypto, streams: make(map[uint32]*stream), downReady: make(chan struct{}, 1), done: make(chan struct{})}}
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
		reserved := m.reserved
		m.mu.Unlock()
		closeSessionState(id, m.logical)
		if p != nil {
			_ = p.Close()
		}
		_ = m.srv.Close()
		mbd3ReservedBytes.Add(-int64(reserved))
		releaseGlobalQueued(reserved)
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
	buffer := m.reserved/2 - mbd3.MaxPhysicalFrame
	m.mu.Unlock()
	p.SetBufferSizeLimit(buffer)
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
	if m.replacementOnly {
		m.mu.Lock()
		if !m.stopped {
			next := reserveMBD3Buffers(m.reserved)
			mbd3ReservedBytes.Add(int64(next - m.reserved))
			m.reserved = next
			buffer = next/2 - mbd3.MaxPhysicalFrame
			p.SetBufferSizeLimit(buffer)
		}
		m.mu.Unlock()
	}
	if buffer < serverAPTCPBuffer {
		metricsCounters.reducedBufferOpens.Add(1)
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
