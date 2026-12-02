package aptcplab

import (
	"bytes"
	"context"
	"github.com/RegSirius06/mbox/common/aptcpbridge"
	"io"
	"net"
	"testing"
	"time"

	aptcp "github.com/Doctorgth/ptcp_go"
)

func await(t *testing.T, what string, f func() bool) {
	t.Helper()
	deadline := time.Now().Add(8 * time.Second)
	for time.Now().Before(deadline) {
		if f() {
			return
		}
		time.Sleep(10 * time.Millisecond)
	}
	t.Fatalf("timeout: %s", what)
}

func checkTransfer(t *testing.T, w io.Writer, r io.Reader, want []byte) {
	t.Helper()
	checkTransferExpected(t, w, r, want, want)
}

// Both carriers are real TCP connections, NOT QUIC/HTTPS yet. The same
// APTCP client and server socket must survive A -> offline -> B -> A.
func TestAPTCPLocalCarrierHandover(t *testing.T) {
	const timeout = 40 * time.Second
	srv := aptcp.NewServer("127.0.0.1", 0, timeout, nil)
	if err := srv.Start(); err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = srv.Close() })
	origin := srv.Addr().String()
	a, err := aptcpbridge.New()
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(a.Close)
	b, err := aptcpbridge.New()
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(b.Close)
	a.SetCarrier(aptcpbridge.TCPDial(origin))
	b.SetCarrier(aptcpbridge.TCPDial(origin))
	local, err := aptcpbridge.New()
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(local.Close)
	route := func(x *aptcpbridge.Bridge) func(context.Context) (net.Conn, error) {
		return aptcpbridge.TCPDial(x.Addr().String())
	}
	local.SetCarrier(route(a))
	client, err := aptcp.NewClient("127.0.0.1", local.Port(), timeout, nil)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = client.Close() })
	ctx, cancel := context.WithTimeout(context.Background(), 8*time.Second)
	defer cancel()
	if err := client.ConnectContext(ctx); err != nil {
		t.Fatal(err)
	}
	peer, err := srv.AcceptContext(ctx)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = peer.Close() })
	id := client.SessionID()
	if len(id) == 0 || !bytes.Equal(id, peer.SessionID()) {
		t.Fatal("initial ID mismatch")
	}
	checkTransfer(t, client, peer, bytes.Repeat([]byte("before-up"), 1024))
	checkTransfer(t, peer, client, bytes.Repeat([]byte("before-down"), 1024))
	for _, next := range []*aptcpbridge.Bridge{b, a} {
		local.SetCarrier(nil)
		await(t, "both sockets disconnected", func() bool {
			return client.State() == aptcp.StateDisconnectedWaiting && peer.State() == aptcp.StateDisconnectedWaiting
		})
		up, down := []byte("queued while offline up"), []byte("queued while offline down")
		if n, err := client.Write(up); err != nil || n != len(up) {
			t.Fatalf("offline up: %d %v", n, err)
		}
		if n, err := peer.Write(down); err != nil || n != len(down) {
			t.Fatalf("offline down: %d %v", n, err)
		}
		local.SetCarrier(route(next))
		await(t, "resumed", func() bool { return client.State() == aptcp.StateEstablished && peer.State() == aptcp.StateEstablished })
		if !bytes.Equal(id, client.SessionID()) || !bytes.Equal(id, peer.SessionID()) || srv.SessionsCount() != 1 {
			t.Fatal("logical session replaced")
		}
		// Append markers to the queued data; exact read detects loss or duplication.
		checkTransferExpected(t, client, peer, []byte("/up"), append(up, []byte("/up")...))
		checkTransferExpected(t, peer, client, []byte("/down"), append(down, []byte("/down")...))
	}
	await(t, "ACK queues drained", func() bool { return client.RetransBufferSize() == 0 && peer.RetransBufferSize() == 0 })
	ctx2, cancel2 := context.WithTimeout(context.Background(), 150*time.Millisecond)
	defer cancel2()
	extra, err := srv.AcceptContext(ctx2)
	if extra != nil {
		_ = extra.Close()
	}
	if err != context.DeadlineExceeded {
		t.Fatalf("unexpected second Accept: %v", err)
	}
}

func checkTransferExpected(t *testing.T, w io.Writer, r io.Reader, send, want []byte) {
	t.Helper()
	done := make(chan error, 1)
	go func() {
		n, err := w.Write(send)
		if err == nil && n != len(send) {
			err = io.ErrShortWrite
		}
		done <- err
	}()
	got := make([]byte, len(want))
	read := make(chan error, 1)
	go func() { _, err := io.ReadFull(r, got); read <- err }()
	timer := time.NewTimer(10 * time.Second)
	defer timer.Stop()
	for _, ch := range []chan error{done, read} {
		select {
		case err := <-ch:
			if err != nil {
				t.Fatal(err)
			}
		case <-timer.C:
			t.Fatal("transfer timeout")
		}
	}
	if !bytes.Equal(got, want) {
		t.Fatalf("data mismatch: %q != %q", got, want)
	}
}

// Expiry is wall-clock time in upstream: gating carrier dials does not pause it.
func TestAPTCPOfflineExpiry(t *testing.T) {
	const timeout = 3 * time.Second
	srv := aptcp.NewServer("127.0.0.1", 0, timeout, nil)
	if err := srv.Start(); err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = srv.Close() })
	local, err := aptcpbridge.New()
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(local.Close)
	local.SetCarrier(aptcpbridge.TCPDial(srv.Addr().String()))
	client, err := aptcp.NewClient("127.0.0.1", local.Port(), timeout, nil)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = client.Close() })
	ctx, cancel := context.WithTimeout(context.Background(), timeout)
	defer cancel()
	if err := client.ConnectContext(ctx); err != nil {
		t.Fatal(err)
	}
	peer, err := srv.AcceptContext(ctx)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = peer.Close() })
	local.SetCarrier(nil)
	await(t, "session expired", func() bool {
		return client.State() == aptcp.StateClosed && peer.State() == aptcp.StateClosed && srv.SessionsCount() == 0
	})
}
