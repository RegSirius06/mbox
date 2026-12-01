package main

import (
	"bufio"
	"errors"
	"io"
	"net"
	"sync"
	"sync/atomic"
	"time"

	flowctl "github.com/RegSirius06/mbox/common/flowctl"
	"github.com/RegSirius06/mbox/common/udpwire"
)

const (
	clientUDPReadyTimeout = 10 * time.Second
	maxClientUDPFlows     = 16
)

type localUDPFlow struct {
	conn      net.Conn
	writeQ    *flowctl.ByteQueue
	ready     chan struct{}
	readyOnce sync.Once
	readyOK   atomic.Bool
	closed    atomic.Bool
}

func (f *localUDPFlow) signalReady(ok bool) {
	if ok {
		f.readyOK.Store(true)
	}
	f.readyOnce.Do(func() { close(f.ready) })
}

// stopUDPFlows releases every local association immediately when the enclosing
// Noise/HTTP transport fails. A closed tunnel must not leave UDP sockets alive
// for the next read deadline (or offer a path outside the authenticated tunnel).
func (t *tunnel) stopUDPFlows() {
	t.streamsMu.Lock()
	ids := make([]uint32, 0, len(t.udpFlows))
	for id := range t.udpFlows {
		ids = append(ids, id)
	}
	t.streamsMu.Unlock()
	for _, id := range ids {
		t.closeUDPFlow(id, false)
	}
}

func (t *tunnel) closeUDPFlow(id uint32, notify bool) {
	t.streamsMu.Lock()
	f := t.udpFlows[id]
	if f != nil {
		delete(t.udpFlows, id)
	}
	t.streamsMu.Unlock()
	if f == nil {
		return
	}
	f.closed.Store(true)
	f.signalReady(false)
	f.writeQ.CloseAndDrain()
	_ = f.conn.Close()
	if notify {
		_ = t.queue(id, frameClose, nil)
	}
}

func (t *tunnel) localUDPWriter(id uint32, f *localUDPFlow) {
	defer t.streamWG.Done()
	for {
		payload, ok := f.writeQ.Pop(t.done)
		if !ok {
			return
		}
		_ = f.conn.SetWriteDeadline(time.Now().Add(localWriteTimeout))
		for len(payload) > 0 {
			n, err := f.conn.Write(payload)
			if err != nil || n == 0 {
				t.closeUDPFlow(id, true)
				return
			}
			payload = payload[n:]
		}
	}
}

// Reuse the already authenticated SOCKS greeting for HEV FWD UDP, but never
// forward CMD 0x05 to the remote TCP SOCKS proxy. The remote TCP stream is
// closed and an independent Noise-authenticated datagram flow is opened.
func (t *tunnel) handoffToUDP(oldID uint32, st *localStream, conn net.Conn) {
	t.streamsMu.Lock()
	select {
	case <-t.done:
		t.streamsMu.Unlock()
		_ = conn.Close()
		return
	default:
	}
	if t.streams[oldID] != st {
		t.streamsMu.Unlock()
		_ = conn.Close()
		return
	}
	delete(t.streams, oldID)
	if len(t.udpFlows) >= maxClientUDPFlows {
		t.streamsMu.Unlock()
		_ = conn.Close()
		_ = t.queue(oldID, frameClose, nil)
		return
	}
	id := t.nextID.Add(1)
	if id == 0 {
		t.streamsMu.Unlock()
		_ = conn.Close()
		_ = t.queue(oldID, frameClose, nil)
		return
	}
	f := &localUDPFlow{conn: conn, ready: make(chan struct{}), writeQ: flowctl.NewByteQueue(streamWriteQueueMaxBytes)}
	if t.udpFlows == nil {
		t.udpFlows = make(map[uint32]*localUDPFlow)
	}
	t.udpFlows[id] = f
	t.streamsMu.Unlock()
	st.closed.Store(true)
	st.writeQ.CloseAndDrain()
	st.wakeCreditWaiters()
	if err := t.queue(oldID, frameClose, nil); err != nil {
		t.closeUDPFlow(id, false)
		return
	}
	// The TCP stream and HEV UDP association share the local socket. A
	// previously popped SOCKS greeting response can still be in flight;
	// never interleave it with the HEV success reply or datagrams.
	if st.writerDone != nil {
		timer := time.NewTimer(clientUDPReadyTimeout)
		defer timer.Stop()
		select {
		case <-st.writerDone:
		case <-t.done:
			t.closeUDPFlow(id, false)
			return
		case <-timer.C:
			t.closeUDPFlow(id, false)
			return
		}
	}
	if t.udpMode == "datagrams" {
		// One-byte opt-in requires a rekey-capable origin; never send this
		// to legacy servers in the normal AUTO/STREAMS modes.
		if err := t.queue(id, frameUDPOpen, []byte{1}); err != nil {
			t.closeUDPFlow(id, false)
			return
		}
	} else if err := t.queue(id, frameUDPOpen, nil); err != nil {
		t.closeUDPFlow(id, false)
		return
	}
	timer := time.NewTimer(clientUDPReadyTimeout)
	defer timer.Stop()
	select {
	case <-f.ready:
	case <-t.done:
		t.closeUDPFlow(id, false)
		return
	case <-timer.C:
		t.closeUDPFlow(id, true)
		return
	}
	if !f.readyOK.Load() || f.closed.Load() {
		t.closeUDPFlow(id, false)
		return
	}
	// HEV expects an ordinary SOCKS5 success reply, then its private
	// bounded DATLEN/HDRLEN datagram stream follows over the *same* TCP fd.
	_ = conn.SetWriteDeadline(time.Now().Add(localWriteTimeout))
	err := writeHEVSuccess(conn)
	if err != nil {
		t.closeUDPFlow(id, true)
		return
	}
	// The first bytes sent to HEV MUST be the SOCKS success reply. In
	// particular, a fast UDP response received in the same DOWN batch as
	// READY must not race this reply onto the local TCP socket.
	if f.closed.Load() {
		return
	}
	t.streamWG.Add(1)
	go t.localUDPWriter(id, f)
	// Opening a UDP association is not traffic. The first actual packet
	// starts the on-demand DATAGRAM lane below.
	reader := bufio.NewReaderSize(conn, 4096)
	for {
		select {
		case <-t.done:
			t.closeUDPFlow(id, false)
			return
		default:
		}
		if f.closed.Load() {
			return
		}
		// A deadline while waiting for the *first* byte is harmless idle.
		// Once a datagram begins, timeout must terminate the flow rather
		// than trying to resync on attacker-controlled TCP bytes.
		_ = conn.SetReadDeadline(time.Now().Add(30 * time.Second))
		if _, err := reader.Peek(1); err != nil {
			var ne net.Error
			if errors.As(err, &ne) && ne.Timeout() {
				continue
			}
			t.closeUDPFlow(id, true)
			return
		}
		_ = conn.SetReadDeadline(time.Now().Add(5 * time.Second))
		peer, data, err := udpwire.ReadHEV(reader)
		if err != nil {
			t.closeUDPFlow(id, true)
			return
		}
		wire, err := udpwire.Marshal(udpwire.Datagram{FlowID: id, Peer: peer, Data: data})
		if err != nil {
			t.closeUDPFlow(id, true)
			return
		}
		// Count local UDP input, not confirmed remote delivery. DATAGRAM
		// congestion and strict mode may intentionally drop these packets.
		t.stats.upUDP.Add(1)
		t.stats.upUDPBytes.Add(uint64(len(data)))
		if t.mbd3Logical {
			t.sendMBD3UDP(id, wire)
			continue
		}
		// Debug-only strict mode: never put UDP data in reliable frames.
		if t.udpMode == "datagrams" {
			t.offerDatagramOnly(id, wire)
			continue
		}
		// AUTO starts on demand. STREAMS mode never starts DATAGRAM.
		if t.udpMode != "streams" {
			// Lane.Offer is nil-safe: an absent lane returns false, so AUTO
			// starts it on demand and keeps this first packet on reliable streams.
			if t.datagramLane.Load().Offer(id, wire) {
				continue
			}
			t.startDatagramLane()
		}
		if err = t.queue(id, frameUDPData, wire); err != nil {
			t.closeUDPFlow(id, false)
			return
		}
	}
}

func writeHEVSuccess(conn net.Conn) error {
	remaining := []byte{5, 0, 0, 1, 0, 0, 0, 0, 0, 0}
	for len(remaining) > 0 {
		n, err := conn.Write(remaining)
		if err != nil {
			return err
		}
		if n <= 0 {
			return io.ErrShortWrite
		}
		remaining = remaining[n:]
	}
	return nil
}
