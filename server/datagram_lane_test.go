package main

import (
	"bytes"
	"io"
	"net"
	"net/netip"
	"testing"
	"time"

	"github.com/RegSirius06/mbox/common/dgram"
	"github.com/RegSirius06/mbox/common/noise"
	"github.com/RegSirius06/mbox/common/udpwire"
)

func TestOriginDatagramAssociationAndReplay(t *testing.T) {
	s, sent := serverUDPFixtures(t)
	sid := "fa123456789abcde0123456789abcdef"
	up, err := noise.NewCipherState(bytes.Repeat([]byte{0x51}, 32))
	if err != nil {
		t.Fatal(err)
	}
	s.crypto.up = up
	sessionsMu.Lock()
	if sessions[sid] != nil {
		sessionsMu.Unlock()
		t.Fatal("fixture collision")
	}
	sessions[sid] = s
	sessionsMu.Unlock()
	defer func() { sessionsMu.Lock(); delete(sessions, sid); sessionsMu.Unlock() }()
	id := uint32(25)
	if err = handleFrame(s, id, frameUDPOpen, nil); err != nil {
		t.Fatal(err)
	}
	waitUDPFlowReady(t, s, id)
	attach := dgram.AttachEpoch(up.DatagramSecret(), sid, 1)
	start := func(request []byte, expect bool) (net.Conn, <-chan struct{}) {
		a, b := net.Pipe()
		_ = a.SetDeadline(time.Now().Add(3 * time.Second))
		done := make(chan struct{})
		go func() { serveOriginDatagram(b); close(done) }()
		if err := dgram.WriteFull(a, request); err != nil {
			a.Close()
			t.Fatal(err)
		}
		var got [32]byte
		_, err := io.ReadFull(a, got[:])
		if expect {
			if err != nil || !dgram.VerifyAcceptEpoch(s.crypto.down.DatagramSecret(), sid, 1, got[:]) {
				a.Close()
				t.Fatal("attach rejected", err)
			}
		} else {
			if err == nil {
				a.Close()
				t.Fatal("unauthorized/replay attach accepted")
			}
			a.Close()
		}
		return a, done
	}
	invalid := append([]byte(nil), attach...)
	invalid[len(invalid)-1] ^= 1
	_, badDone := start(invalid, false)
	<-badDone
	c, done := start(attach, true)
	defer c.Close()
	deadline := time.Now().Add(time.Second)
	for s.datagramLane.Load() == nil && time.Now().Before(deadline) {
		time.Sleep(time.Millisecond)
	}
	if s.datagramLane.Load() == nil {
		t.Fatal("lane not installed")
	}
	tx, _ := dgram.NewRecordEpoch(up.DatagramSecret(), sid, "up", 1)
	rx, _ := dgram.NewRecordEpoch(s.crypto.down.DatagramSecret(), sid, "down", 1)
	peer := netip.MustParseAddrPort("1.1.1.1:53")
	wire, err := udpwire.Marshal(udpwire.Datagram{FlowID: id, Peer: peer, Data: []byte("dns")})
	if err != nil {
		t.Fatal(err)
	}
	p, err := tx.Seal(wire)
	if err != nil {
		t.Fatal(err)
	}
	if err = dgram.WritePacket(c, p); err != nil {
		t.Fatal(err)
	}
	if err = dgram.WritePacket(c, p); err != nil {
		t.Fatal(err)
	}
	select {
	case w := <-sent:
		dst, data, e := udpwire.UnmarshalSOCKS5(w)
		if e != nil || dst != peer || string(data) != "dns" {
			t.Fatal("wrong SOCKS UDP")
		}
	case <-time.After(time.Second):
		t.Fatal("no SOCKS UDP")
	}
	record, err := dgram.ReadPacket(c)
	if err != nil {
		t.Fatal(err)
	}
	raw, err := rx.Open(record)
	if err != nil {
		t.Fatal(err)
	}
	d, err := udpwire.Unmarshal(raw)
	if err != nil || !bytes.Equal(d.Data, []byte("dns")) {
		t.Fatal("bad down", err)
	}
	select {
	case <-sent:
		t.Fatal("replay emitted to SOCKS")
	case <-time.After(50 * time.Millisecond):
	}
	// Unknown association and non-public target must not emit a SOCKS packet.
	for _, bad := range []udpwire.Datagram{{FlowID: id + 1, Peer: peer, Data: []byte{1}}, {FlowID: id, Peer: netip.MustParseAddrPort("127.0.0.1:53"), Data: []byte{2}}} {
		raw, _ := udpwire.Marshal(bad)
		p, _ := tx.Seal(raw)
		if e := dgram.WritePacket(c, p); e != nil {
			t.Fatal(e)
		}
	}
	select {
	case <-sent:
		t.Fatal("invalid datagram emitted to SOCKS")
	case <-time.After(50 * time.Millisecond):
	}
	c.Close()
	select {
	case <-done:
	case <-time.After(time.Second):
		t.Fatal("origin lane leaked")
	}
	if s.datagramLane.Load() != nil {
		t.Fatal("stale lane")
	}
	_, replayDone := start(attach, false)
	<-replayDone
}

// Legacy epoch-0 attaches are rejected; current lanes rekey with monotonic
// nonzero epochs. Replays must not open another lane or reset counters.
func TestOriginDatagramReattachWithRekey(t *testing.T) {
	s, _ := serverUDPFixtures(t)
	sid := "ab123456789abcde0123456789abcdef"
	up, err := noise.NewCipherState(bytes.Repeat([]byte{0x71}, 32))
	if err != nil {
		t.Fatal(err)
	}
	s.crypto.up = up
	sessionsMu.Lock()
	sessions[sid] = s
	sessionsMu.Unlock()
	defer func() { sessionsMu.Lock(); delete(sessions, sid); sessionsMu.Unlock() }()
	secretUp := up.DatagramSecret()
	secretDown := s.crypto.down.DatagramSecret()
	try := func(request []byte, epoch uint32, expected bool) {
		a, b := net.Pipe()
		_ = a.SetDeadline(time.Now().Add(800 * time.Millisecond))
		done := make(chan struct{})
		go func() { serveOriginDatagram(b); close(done) }()
		if err := dgram.WriteFull(a, request); err != nil {
			t.Fatal(err)
		}
		var response [dgram.ProofSize]byte
		_, err := io.ReadFull(a, response[:])
		if expected {
			valid := dgram.VerifyAcceptEpoch(secretDown, sid, epoch, response[:])
			if err != nil || !valid {
				t.Fatalf("epoch %d failed: %v", epoch, err)
			}
		} else if err == nil {
			t.Fatalf("replay accepted at epoch %d", epoch)
		}
		a.Close()
		select {
		case <-done:
		case <-time.After(2 * time.Second):
			t.Fatal("lane stuck")
		}
	}
	old := make([]byte, dgram.AttachSize)
	copy(old, sid)
	try(old, 0, false)
	try(dgram.AttachEpoch(secretUp, sid, 1), 1, true)
	try(dgram.AttachEpoch(secretUp, sid, 1), 1, false)
	try(dgram.AttachEpoch(secretUp, sid, 3), 3, true)
	try(dgram.AttachEpoch(secretUp, sid, 2), 2, false)
	if s.datagramEpoch != 3 {
		t.Fatalf("epoch=%d", s.datagramEpoch)
	}
}

// A delayed proof for epoch 1 must not replace the lane for epoch 2.
func TestOriginDatagramDelayedProofCannotReplaceNewerLane(t *testing.T) {
	s, _ := serverUDPFixtures(t)
	sid := "cb123456789abcde0123456789abcdef"
	up, err := noise.NewCipherState(bytes.Repeat([]byte{0x73}, 32))
	if err != nil {
		t.Fatal(err)
	}
	s.crypto.up = up
	sessionsMu.Lock()
	sessions[sid] = s
	sessionsMu.Unlock()
	defer func() { sessionsMu.Lock(); delete(sessions, sid); sessionsMu.Unlock() }()
	start := func(epoch uint32) (net.Conn, <-chan struct{}) {
		a, b := net.Pipe()
		t.Cleanup(func() { a.Close(); b.Close() })
		_ = a.SetDeadline(time.Now().Add(3 * time.Second))
		done := make(chan struct{})
		go func() { serveOriginDatagram(b); close(done) }()
		if err := dgram.WriteFull(a, dgram.AttachEpoch(up.DatagramSecret(), sid, epoch)); err != nil {
			t.Fatal(err)
		}
		return a, done
	}
	a, done1 := start(1)
	deadline := time.Now().Add(time.Second)
	for {
		s.mu.Lock()
		epoch := s.datagramEpoch
		s.mu.Unlock()
		if epoch == 1 {
			break
		}
		if time.Now().After(deadline) {
			t.Fatal("first epoch not reserved")
		}
		time.Sleep(time.Millisecond)
	}
	b, done2 := start(2)
	var proof [dgram.ProofSize]byte
	if _, err := io.ReadFull(b, proof[:]); err != nil {
		t.Fatal(err)
	}
	deadline = time.Now().Add(time.Second)
	for s.datagramLane.Load() == nil && time.Now().Before(deadline) {
		time.Sleep(time.Millisecond)
	}
	current := s.datagramLane.Load()
	if current == nil {
		t.Fatal("newer lane not installed")
	}
	if _, err := io.ReadFull(a, proof[:]); err != nil {
		t.Fatal(err)
	}
	select {
	case <-done1:
	case <-time.After(time.Second):
		t.Fatal("stale lane survived")
	}
	if s.datagramLane.Load() != current {
		t.Fatal("stale epoch replaced current lane")
	}
	b.Close()
	select {
	case <-done2:
	case <-time.After(time.Second):
		t.Fatal("new lane leaked")
	}
}
