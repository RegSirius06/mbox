// Package mbd3 contains the narrow adapter between authenticated MBox carrier
// streams and the pinned APTCP library. It does not implement retransmission.
package mbd3

import (
	"bytes"
	"crypto/hmac"
	"crypto/sha256"
	"encoding/binary"
	"errors"
	"io"
	"net"
	"time"
)

const (
	DefaultBuffer  = 5 * 1024 * 1024
	MinBuffer      = 64 * 1024
	MaxBuffer      = DefaultBuffer
	SessionTimeout = 35 * time.Minute
	// Upstream v1.1.0 uses a four-byte big-endian physical frame length.
	// Reject oversized incoming frames before they reach its allocator.
	MaxPhysicalFrame = 128 * 1024
	WriteChunk       = 16 * 1024
	MaxMuxPayload    = 64 * 1024
)

func BufferLimit(n int) (int, error) {
	if n == 0 {
		return DefaultBuffer, nil
	}
	if n < MinBuffer || n > MaxBuffer {
		return 0, errors.New("aptcp_buffer_bytes out of range (65536..5242880)")
	}
	return n, nil
}

// A single writer uses small chunks: the upstream buffer limit is a soft
// threshold. This is not a claim of a hard heap bound.
func Write(w io.Writer, p []byte) error {
	for len(p) > 0 {
		k := len(p)
		if k > WriteChunk {
			k = WriteChunk
		}
		n, err := w.Write(p[:k])
		if err != nil {
			return err
		}
		if n != k {
			return io.ErrShortWrite
		}
		p = p[n:]
	}
	return nil
}

func ReadMuxFrame(r io.Reader) ([]byte, error) {
	var h [9]byte
	if _, err := io.ReadFull(r, h[:]); err != nil {
		return nil, err
	}
	n := binary.BigEndian.Uint32(h[5:9])
	if n > MaxMuxPayload {
		return nil, errors.New("MBD3 mux payload exceeds limit")
	}
	p := make([]byte, 9+int(n))
	copy(p, h[:])
	_, err := io.ReadFull(r, p[9:])
	if err != nil {
		return nil, err
	}
	return p, nil
}

// Domain-separated capability ties the local APTCP peer to this Noise
// channel and its APTCP SessionID. Never transmit the Noise control key.
func Proof(key [32]byte, sid []byte, role string) []byte {
	h := hmac.New(sha256.New, key[:])
	h.Write([]byte("MBOX/MBD3/LOCAL-BINDING/v1\x00"))
	h.Write([]byte(role))
	h.Write([]byte{0})
	h.Write(sid)
	return h.Sum(nil)
}

// ResumeProof binds the root capability to the exact initiator ephemeral
// encoding. A disclosed proof for one OPEN cannot authorize another key.
func ResumeProof(key [32]byte, root string, ephemeral []byte) []byte {
	if len(root) != 32 || len(ephemeral) != 32 {
		return nil
	}
	binding := append([]byte(root), ephemeral...)
	return Proof(key, binding, "carrier-resume-v2")
}

// The caller bounds this exchange by closing the APTCP socket on timeout.
func Bind(rw io.ReadWriter, key [32]byte, sid []byte, client bool) error {
	if len(sid) != 16 {
		return errors.New("invalid APTCP session identity")
	}
	send, recv := "server", "client"
	if client {
		send, recv = recv, send
	}
	check := func() error {
		var p [32]byte
		if _, err := io.ReadFull(rw, p[:]); err != nil {
			return err
		}
		if !hmac.Equal(p[:], Proof(key, sid, recv)) {
			return errors.New("MBD3 local binding rejected")
		}
		return nil
	}
	if client {
		if err := Write(rw, Proof(key, sid, send)); err != nil {
			return err
		}
		return check()
	}
	if err := check(); err != nil {
		return err
	}
	return Write(rw, Proof(key, sid, send))
}

// Guard wraps the one physical writer into an APTCP endpoint, enforcing the
// pinned wire length before allocating or forwarding its body. The existing
// MBox stream worker serializes Write calls. No ACK/replay is implemented here.
type guardedConn struct {
	net.Conn
	header    [4]byte
	have      int
	remaining uint32
}

func Guard(c net.Conn) net.Conn { return &guardedConn{Conn: c} }
func (g *guardedConn) Write(p []byte) (int, error) {
	consumed := 0
	for len(p) > 0 {
		if g.remaining == 0 {
			n := copy(g.header[g.have:], p)
			g.have += n
			p = p[n:]
			consumed += n
			if g.have < 4 {
				continue
			}
			g.remaining = binary.BigEndian.Uint32(g.header[:])
			g.have = 0
			if g.remaining == 0 || g.remaining > MaxPhysicalFrame {
				return consumed, errors.New("MBD3 physical frame exceeds limit")
			}
			if err := Write(g.Conn, g.header[:]); err != nil {
				return consumed, err
			}
		}
		n := len(p)
		if uint32(n) > g.remaining {
			n = int(g.remaining)
		}
		if n == 0 {
			continue
		}
		if err := Write(g.Conn, p[:n]); err != nil {
			return consumed, err
		}
		g.remaining -= uint32(n)
		consumed += n
		p = p[n:]
	}
	return consumed, nil
}

// The pinned library logs full SessionIDs through the standard logger.
// Keep those lines out of exported diagnostics; MBox emits fixed stage codes.
type safeWriter struct{ dst io.Writer }

func (w safeWriter) Write(p []byte) (int, error) {
	if bytes.HasPrefix(p, []byte("PTCP:")) || bytes.Contains(p, []byte(" PTCP:")) {
		return len(p), nil
	}
	return w.dst.Write(p)
}
func SafeLogWriter(dst io.Writer) io.Writer { return safeWriter{dst} }
