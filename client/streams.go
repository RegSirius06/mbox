package main

import (
	"encoding/binary"
	"errors"
	"fmt"
	flowctl "github.com/RegSirius06/mbox/common/flowctl"
	"github.com/RegSirius06/mbox/common/udpwire"
	"io"
	"log"
	"net"
	"time"
)

func frame(streamID uint32, typ byte, payload []byte) []byte {
	b := make([]byte, 9+len(payload))

	binary.BigEndian.PutUint32(b[0:4], streamID)
	b[4] = typ
	binary.BigEndian.PutUint32(b[5:9], uint32(len(payload)))

	copy(b[9:], payload)
	return b
}

// Stream and UDP flow IDs share one namespace. Saturate instead of wrapping:
// a delayed frame must never be routed to a later owner of the same ID.
func (t *tunnel) allocateStreamID() uint32 {
	for {
		id := t.nextID.Load()
		if id == ^uint32(0) {
			return 0
		}
		if t.nextID.CompareAndSwap(id, id+1) {
			return id + 1
		}
	}
}

func (t *tunnel) grantPeerCredit(id uint32, st *localStream, n int) error {
	if err := st.grantPeerAllowance(n); err != nil {
		return err
	}
	if err := t.queue(id, frameWindow, flowctl.EncodeWindowCredit(n)); err != nil {
		st.rollbackPeerAllowance(n)
		return err
	}
	return nil
}

func (t *tunnel) startLocalWriter(id uint32, st *localStream) {
	t.streamWG.Add(1)
	go func() {
		defer t.streamWG.Done()
		if st.writerDone != nil {
			defer close(st.writerDone)
		}
		t.localWriter(id, st)
	}()
}

func (t *tunnel) localWriter(id uint32, st *localStream) {
	for {
		payload, ok := st.writeQ.Pop(t.done)
		if !ok {
			if st.closed.Load() {
				t.closeLocal(id, false)
			}
			return
		}
		_ = st.conn.SetWriteDeadline(time.Now().Add(localWriteTimeout))
		written := 0
		var err error
		for written < len(payload) {
			var n int
			n, err = st.conn.Write(payload[written:])
			written += n
			if err != nil || n == 0 {
				if err == nil {
					err = io.ErrUnexpectedEOF
				}
				break
			}
		}
		if err != nil {
			t.closeLocal(id, true)
			return
		}
		if st.closed.Load() {
			continue // flush the tail without granting more credit after EOF
		}
		if err := t.grantPeerCredit(id, st, len(payload)); err != nil {
			t.closeLocal(id, false)
			return
		}
	}
}

func (t *tunnel) handleFrames(data []byte) error {
	for len(data) > 0 {
		if len(data) < 9 {
			return fmt.Errorf("short header")
		}
		id := binary.BigEndian.Uint32(data[:4])
		typ := data[4]
		n := binary.BigEndian.Uint32(data[5:9])
		data = data[9:]
		if uint64(n) > uint64(len(data)) {
			return fmt.Errorf("short payload")
		}
		if n > maxFramePayload {
			return fmt.Errorf("frame payload too large: %d", n)
		}
		payload := data[:n]
		data = data[n:]
		// The physical carrier only transports UDP payload. Association control
		// and application TCP belong to the independent logical mux.
		if typ == frameUDPData {
			if logical := t.mbd3UDPLogical.Load(); logical != nil {
				if logical.mbd3UDPCarrier.Load() == t {
					_ = logical.handleFrames(frame(id, typ, payload))
				}
				continue
			}
		}
		t.streamsMu.Lock()
		st := t.streams[id]
		uf := t.udpFlows[id]
		t.streamsMu.Unlock()
		switch typ {
		case frameUDPReady:
			if len(payload) != 0 {
				return fmt.Errorf("UDP READY must be empty")
			}
			if uf != nil && !uf.closed.Load() {
				uf.signalReady(true)
			}
		case frameUDPData:
			d, err := udpwire.Unmarshal(payload)
			if err != nil || d.FlowID != id {
				return fmt.Errorf("bad UDP return frame")
			}
			if uf == nil || uf.closed.Load() {
				continue
			}
			if !uf.readyOK.Load() {
				if t.mbd3Logical {
					continue
				} // independent lanes may reorder
				return fmt.Errorf("UDP response before ready")
			}
			wire, err := udpwire.MarshalHEV(d.Peer, d.Data)
			if err != nil {
				return err
			}
			if !uf.writeQ.TryPush(wire) {
				// UDP is best effort. Drop on local congestion without blocking
				// reliable DOWN delivery or terminating unrelated TCP streams.
				continue
			}
			t.stats.downUDP.Add(1)
			t.stats.downUDPBytes.Add(uint64(len(d.Data)))
		case frameData:
			if st == nil || st.closed.Load() {
				continue
			}
			if err := st.consumePeerAllowance(len(payload)); err != nil {
				return err
			}
			if !st.writeQ.TryPush(payload) {
				// A concurrent close can close the queue after lookup.
				// An actual credit/queue invariant violation remains fatal.
				t.streamsMu.Lock()
				stillCurrent := t.streams[id] == st
				t.streamsMu.Unlock()
				if !stillCurrent || st.closed.Load() {
					continue
				}
				return fmt.Errorf("local stream write queue overflow")
			}
			t.stats.downTCP.Add(uint64(len(payload)))
		case frameWindow:
			if st == nil || st.closed.Load() {
				continue
			}
			credit, err := flowctl.DecodeWindowCredit(payload)
			if err != nil {
				return err
			}
			if err := st.addSendCredit(credit); err != nil {
				return err
			}
		case frameClose:
			if len(payload) != 0 {
				return fmt.Errorf("CLOSE payload must be empty")
			}
			if t.mbd3Logical && st != nil {
				// A peer CLOSE follows the final DATA. Keep the stream counted
				// until the bounded writer has delivered those bytes to SOCKS.
				st.closed.Store(true)
				st.writeQ.Finish()
				st.wakeCreditWaiters()
			} else {
				t.closeLocal(id, false)
			}
			t.closeUDPFlow(id, false)
		case frameError:
			log.Printf("STREAM %d server error: %s", id, string(payload))
			t.closeLocal(id, false)
			t.closeUDPFlow(id, false)
		case framePing:
			t.acceptHealthPong(id, payload)
		case frameOpen, frameUDPOpen:
			return fmt.Errorf("server-initiated OPEN is not supported")
		default:
			return fmt.Errorf("unknown frame type %d", typ)
		}
	}
	return nil
}

func (t *tunnel) closeLocal(id uint32, notify bool) {
	t.streamsMu.Lock()
	st := t.streams[id]
	if st != nil {
		delete(t.streams, id)
	}
	t.streamsMu.Unlock()
	if st == nil {
		return
	}
	// Only the goroutine that removed the stream owns this close.
	st.closed.Store(true)
	st.writeQ.CloseAndDrain()
	st.wakeCreditWaiters()
	_ = st.conn.Close()
	if notify {
		_ = t.queue(id, frameClose, nil)
	}
}

func (t *tunnel) handleLocal(conn net.Conn) { t.handleLocalStream(conn, false) }

func (t *tunnel) handleLocalStream(conn net.Conn, raw bool) {
	if raw {
		defer conn.Close()
	}
	t.streamsMu.Lock()
	if raw || t.mbd3Logical {
		select {
		case <-t.done:
			t.streamsMu.Unlock()
			_ = conn.Close()
			return
		default:
		}
	}
	if len(t.streams) >= maxClientStreams {
		t.streamsMu.Unlock()
		_ = conn.Close()
		return
	}
	id := t.allocateStreamID()
	if id == 0 {
		t.streamsMu.Unlock()
		_ = conn.Close()
		return
	}
	st := &localStream{conn: conn, writeQ: flowctl.NewByteQueue(streamWriteQueueMaxBytes), creditWake: make(chan struct{}, 1), writerDone: make(chan struct{})}
	wasIdle := len(t.streams) == 0 && len(t.udpFlows) == 0
	t.streams[id] = st
	t.streamsMu.Unlock()
	if raw {
		defer t.closeLocal(id, true)
	}
	if wasIdle {
		t.wakeHealthForTraffic()
	}
	t.startLocalWriter(id, st)
	if err := t.queue(id, frameOpen, nil); err != nil {
		t.closeLocal(id, false)
		return
	}
	if err := t.grantPeerCredit(id, st, streamInitialWindow); err != nil {
		t.closeLocal(id, true)
		return
	}
	// Fail-closed local SOCKS policy: native MBox carries only CONNECT.
	// HEV's "udp: tcp" is a UDP-over-TCP extension, not a UDP-disable
	// switch; never let an upstream SOCKS server interpret UDP/BIND here.
	if !raw {
		if err := guardSOCKSConnectWithUDP(conn, func(p []byte) error {
			return t.forwardLocalData(id, st, p)
		}, enableUDPClient); err != nil {
			if st.closed.Load() {
				return // the remote EOF is being flushed by the writer
			}
			if errors.Is(err, errHEVForwardUDPRequested) {
				t.handoffToUDP(id, st, conn)
				return
			}
			t.closeLocal(id, true)
			return
		}
	}
	buf := make([]byte, maxFramePayload)
	for {
		grant, ok := st.reserveSendCredit(len(buf), t.done)
		if !ok {
			return
		}
		n, err := conn.Read(buf[:grant])
		if st.closed.Load() {
			return
		}
		if n < grant {
			st.refundSendCredit(grant - n)
		}
		if n > 0 {
			payload := append([]byte(nil), buf[:n]...)
			if qerr := t.queue(id, frameData, payload); qerr != nil {
				t.closeLocal(id, false)
				return
			}
		}
		if err != nil {
			t.closeLocal(id, true)
			return
		}
	}
}
