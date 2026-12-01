package main

import (
	"bufio"
	"encoding/binary"
	"github.com/RegSirius06/mbox/common/udpwire"
	"io"
	"net"
	"net/netip"
	"testing"
	"time"
)

// Test-only local SOCKS UDP relay. Echo raw SOCKS packets, never contact the
// public destination contained in the packet.
func mbd3ServeTestUDP(c net.Conn) {
	relay, e := net.ListenUDP("udp", &net.UDPAddr{IP: net.IPv4(127, 0, 0, 1)})
	if e != nil {
		return
	}
	defer relay.Close()
	reply := []byte{5, 0, 0, 1, 127, 0, 0, 1, 0, 0}
	binary.BigEndian.PutUint16(reply[8:], uint16(relay.LocalAddr().(*net.UDPAddr).Port))
	if _, e = c.Write(reply); e != nil {
		return
	}
	done := make(chan struct{})
	go func() {
		defer close(done)
		buf := make([]byte, 65536)
		for {
			n, p, e := relay.ReadFromUDP(buf)
			if e != nil {
				return
			}
			_, _ = relay.WriteToUDP(buf[:n], p)
		}
	}()
	var b [1]byte
	_, _ = c.Read(b[:])
	_ = relay.Close()
	<-done
}
func mbd3OpenTestUDP(t *testing.T, c net.Conn) *bufio.Reader {
	t.Helper()
	_ = c.SetDeadline(time.Now().Add(15 * time.Second))
	if _, e := c.Write([]byte{5, 1, 0}); e != nil {
		t.Fatal(e)
	}
	var greeting [2]byte
	if _, e := io.ReadFull(c, greeting[:]); e != nil || greeting != [2]byte{5, 0} {
		t.Fatalf("UDP greeting %x %v", greeting, e)
	}
	if _, e := c.Write([]byte{5, 5, 0, 1, 0, 0, 0, 0, 0, 0}); e != nil {
		t.Fatal(e)
	}
	var reply [10]byte
	if _, e := io.ReadFull(c, reply[:]); e != nil || reply[1] != 0 {
		t.Fatalf("HEV UDP open %x %v", reply, e)
	}
	return bufio.NewReader(c)
}
func mbd3UDPExchange(t *testing.T, c net.Conn, r *bufio.Reader, text string) {
	t.Helper()
	peer := netip.MustParseAddrPort("1.1.1.1:53")
	raw, e := udpwire.MarshalHEV(peer, []byte(text))
	if e != nil {
		t.Fatal(e)
	}
	// UDP is best effort; allow the first packet during handover to be lost.
	until := time.Now().Add(12 * time.Second)
	for time.Now().Before(until) {
		_ = c.SetDeadline(time.Now().Add(time.Second))
		if _, e = c.Write(raw); e != nil {
			t.Fatal(e)
		}
		if _, e = r.Peek(1); e != nil {
			if n, ok := e.(net.Error); ok && n.Timeout() {
				continue
			}
			t.Fatal(e)
		}
		_ = c.SetReadDeadline(time.Now().Add(3 * time.Second))
		p, b, e := udpwire.ReadHEV(r)
		if e != nil {
			t.Fatal(e)
		}
		if p == peer && string(b) == text {
			return
		}
	}
	t.Fatalf("UDP echo not received: %s", text)
}
func TestMBD3UDPRejectsInactiveCarrier(t *testing.T) {
	logical := &session{}
	m := &mbd3Origin{rootID: "udp-root", logical: logical, bound: true, activeID: "a"}
	a := &session{mbd3: m, mbd3CarrierID: "a"}
	b := &session{mbd3: m, mbd3CarrierID: "b"}
	sessionsMu.Lock()
	oldSessions, oldOrigins := sessions, mbd3Origins
	sessions = map[string]*session{"a": a, "b": b}
	mbd3Origins = map[string]*mbd3Origin{m.rootID: m}
	sessionsMu.Unlock()
	defer func() { sessionsMu.Lock(); sessions, mbd3Origins = oldSessions, oldOrigins; sessionsMu.Unlock() }()
	if activeMBD3UDPLogical(a) != logical || activeMBD3UDPLogical(b) != nil {
		t.Fatal("wrong active carrier")
	}
	sessionsMu.Lock()
	m.activeID = "b"
	sessionsMu.Unlock()
	if activeMBD3UDPLogical(a) != nil || activeMBD3UDPLogical(b) != logical {
		t.Fatal("old carrier accepted after handover")
	}
	sessionsMu.Lock()
	m.bound = false
	sessionsMu.Unlock()
	if activeMBD3UDPLogical(b) != nil {
		t.Fatal("unbound logical origin accepted")
	}
}
func mbd3WaitDatagram(t *testing.T, m *mbd3Origin) {
	t.Helper()
	until := time.Now().Add(8 * time.Second)
	for time.Now().Before(until) {
		sessionsMu.Lock()
		s := sessions[m.activeID]
		sessionsMu.Unlock()
		if s != nil && s.datagramLane.Load() != nil {
			return
		}
		time.Sleep(20 * time.Millisecond)
	}
	t.Fatal("authenticated DATAGRAM lane not attached")
}
