package aptcp

import (
	"context"
	"io"
	"net"
	"testing"
	"time"
)

func TestCustomTransport(t *testing.T) {
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	defer ln.Close()
	srv := NewServer("", 0, 10*time.Second, nil)
	if err = srv.StartListener(ln); err != nil {
		t.Fatal(err)
	}
	defer srv.Close()
	dial := func(ctx context.Context) (net.Conn, error) {
		return (&net.Dialer{}).DialContext(ctx, "tcp", ln.Addr().String())
	}
	client, err := NewClientWithDial(dial, 10*time.Second)
	if err != nil {
		t.Fatal(err)
	}
	defer client.Close()
	ctx, cancel := context.WithTimeout(context.Background(), 8*time.Second)
	defer cancel()
	if err = client.ConnectContext(ctx); err != nil {
		t.Fatal(err)
	}
	peer, err := srv.AcceptContext(ctx)
	if err != nil {
		t.Fatal(err)
	}
	defer peer.Close()
	check := func(value byte) {
		t.Helper()
		if _, err := client.Write([]byte{value}); err != nil {
			t.Fatal(err)
		}
		result := make(chan error, 1)
		go func() {
			var p [1]byte
			_, err := io.ReadFull(peer, p[:])
			if err == nil && p[0] != value {
				err = io.ErrUnexpectedEOF
			}
			result <- err
		}()
		select {
		case err := <-result:
			if err != nil {
				t.Fatal(err)
			}
		case <-ctx.Done():
			t.Fatal(ctx.Err())
		}
	}
	check(1)
	client.SimulateDisconnect()
	check(2)
}

func TestCustomTransportRejectsNil(t *testing.T) {
	if c, err := NewClientWithDial(nil, time.Second); err == nil {
		c.Close()
		t.Fatal("nil dialer accepted")
	}
	srv := NewServer("", 0, time.Second, nil)
	defer srv.Close()
	if err := srv.StartListener(nil); err == nil {
		t.Fatal("nil listener accepted")
	}
}
