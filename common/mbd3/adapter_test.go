package mbd3

import (
	"bytes"
	"encoding/binary"
	"io"
	"net"
	"testing"
	"time"
)

func TestBinding(t *testing.T) {
	for _, bad := range []bool{false, true} {
		a, b := net.Pipe()
		_ = a.SetDeadline(time.Now().Add(time.Second))
		_ = b.SetDeadline(time.Now().Add(time.Second))
		var k, k2 [32]byte
		k[0] = 1
		k2 = k
		if bad {
			k2[0] = 2
		}
		id := make([]byte, 16)
		ch := make(chan error, 1)
		go func() { defer b.Close(); ch <- Bind(b, k2, id, false) }()
		ce := Bind(a, k, id, true)
		_ = a.Close()
		se := <-ch
		if bad && (ce == nil || se == nil) {
			t.Fatal("wrong binding accepted")
		}
		if !bad && (ce != nil || se != nil) {
			t.Fatalf("binding %v %v", ce, se)
		}
	}
}
func TestGuard(t *testing.T) {
	a, b := net.Pipe()
	defer a.Close()
	defer b.Close()
	_ = a.SetDeadline(time.Now().Add(time.Second))
	_ = b.SetDeadline(time.Now().Add(time.Second))
	g := Guard(a)
	p := []byte{0, 0, 0, 3, 1, 2, 3, 0, 0, 0, 1, 7}
	got := make([]byte, len(p))
	ch := make(chan error, 1)
	go func() { _, e := io.ReadFull(b, got); ch <- e }()
	for _, x := range p {
		if n, e := g.Write([]byte{x}); n != 1 || e != nil {
			t.Fatalf("write %d %v", n, e)
		}
	}
	if e := <-ch; e != nil || !bytes.Equal(got, p) {
		t.Fatalf("data %x %v", got, e)
	}
	var h [4]byte
	binary.BigEndian.PutUint32(h[:], MaxPhysicalFrame+1)
	if _, e := g.Write(h[:]); e == nil {
		t.Fatal("oversized frame accepted")
	}
}
func TestReadMuxFrameRejectsOversize(t *testing.T) {
	var h [9]byte
	binary.BigEndian.PutUint32(h[5:], MaxMuxPayload+1)
	if _, e := ReadMuxFrame(bytes.NewReader(h[:])); e == nil {
		t.Fatal("oversize accepted")
	}
}
func TestSafeLogWriter(t *testing.T) {
	var b bytes.Buffer
	w := SafeLogWriter(&b)
	_, _ = w.Write([]byte("2026/12/01 00:00:00 PTCP: Session secret\n"))
	_, _ = w.Write([]byte("MBD3 authenticated\n"))
	if b.String() != "MBD3 authenticated\n" {
		t.Fatal(b.String())
	}
}
