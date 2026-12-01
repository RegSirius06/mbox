package aptcplab

import (
	"context"
	"io"
	"net"
	"strconv"
	"testing"
	"time"
)

func dialLocal(t *testing.T, b *bridge) net.Conn {
	t.Helper()
	c, err := net.DialTimeout("tcp", net.JoinHostPort("127.0.0.1", strconv.Itoa(b.port())), time.Second)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = c.Close() })
	_ = c.SetDeadline(time.Now().Add(3 * time.Second))
	return c
}

func TestBridgeSwitchAndOffline(t *testing.T) {
	b, err := newBridge()
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(b.close)
	// Offline: local TCP accepts, then closes; no external dial.
	c := dialLocal(t, b)
	if _, err := c.Read(make([]byte, 1)); err != io.EOF {
		t.Fatalf("offline read: %v", err)
	}
	for _, value := range []byte{'A', 'B'} {
		started := make(chan struct{})
		b.setCarrier(func(ctx context.Context) (net.Conn, error) {
			a, z := net.Pipe()
			go func() { defer z.Close(); close(started); _, _ = z.Write([]byte{value}); _, _ = io.Copy(io.Discard, z) }()
			return a, nil
		})
		c = dialLocal(t, b)
		<-started
		var data [1]byte
		if _, err := io.ReadFull(c, data[:]); err != nil || data[0] != value {
			t.Fatalf("carrier %c: %q %v", value, data, err)
		}
		b.setCarrier(nil)
		if _, err := c.Read(data[:]); err != io.EOF {
			t.Fatalf("old carrier remains open: %v", err)
		}
	}
}

func TestBridgeCancelsPendingDial(t *testing.T) {
	b, err := newBridge()
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(b.close)
	started, finished := make(chan struct{}), make(chan struct{})
	b.setCarrier(func(ctx context.Context) (net.Conn, error) {
		close(started)
		<-ctx.Done()
		close(finished)
		return nil, ctx.Err()
	})
	c := dialLocal(t, b)
	select {
	case <-started:
	case <-time.After(time.Second):
		t.Fatal("dial did not start")
	}
	b.setCarrier(nil)
	select {
	case <-finished:
	case <-time.After(time.Second):
		t.Fatal("dial not canceled")
	}
	if _, err := c.Read(make([]byte, 1)); err != io.EOF {
		t.Fatalf("local not closed: %v", err)
	}
}
