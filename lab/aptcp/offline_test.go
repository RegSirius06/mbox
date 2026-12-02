package aptcplab

import (
	"bytes"
	"context"
	"errors"
	"github.com/RegSirius06/mbox/common/aptcpbridge"
	"io"
	"net"
	"sync/atomic"
	"testing"
	"time"

	aptcp "github.com/Doctorgth/ptcp_go"
)

// Full physical-network loss is distinct from a carrier handover. The
// supervisor closes the logical client, waits for a network event and creates
// a new client. Existing application TCP connections cannot survive Close.
func TestAPTCPExplicitOfflineRestart(t *testing.T) {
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
	var dials atomic.Int64
	carrier := func(ctx context.Context) (net.Conn, error) {
		dials.Add(1)
		return aptcpbridge.TCPDial(srv.Addr().String())(ctx)
	}
	connect := func() (*aptcp.Client, *aptcp.Socket) {
		t.Helper()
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
		return client, peer
	}
	local.SetCarrier(carrier)
	old, oldPeer := connect()
	oldID := old.SessionID()
	checkTransfer(t, old, oldPeer, []byte("before loss"))

	// Stop carrier first, then terminate APTCP; no signed CLOSE is assumed
	// to arrive at the origin while the physical network is unavailable.
	local.SetCarrier(nil)
	if err := old.Close(); err != nil {
		t.Fatal(err)
	}
	if old.State() != aptcp.StateClosed {
		t.Fatal("old logical client still alive")
	}
	if _, err := old.Write([]byte("must not send")); !errors.Is(err, aptcp.ErrClosed) {
		t.Fatalf("write after Close: %v", err)
	}
	if _, err := old.Read(make([]byte, 1)); !errors.Is(err, io.EOF) {
		t.Fatalf("read after Close: %v", err)
	}
	before := dials.Load()
	// Use server expiry as the simulated event wait, not a recovery poll in
	// production. A new connection must not be initiated during this period.
	await(t, "old origin session cleaned up", func() bool {
		return oldPeer.State() == aptcp.StateClosed && srv.SessionsCount() == 0
	})
	if got := dials.Load(); got != before {
		t.Fatalf("unexpected external carrier dials: %d -> %d", before, got)
	}
	// Simulated Android network-available event.
	local.SetCarrier(carrier)
	fresh, freshPeer := connect()
	if bytes.Equal(oldID, fresh.SessionID()) || !bytes.Equal(fresh.SessionID(), freshPeer.SessionID()) {
		t.Fatal("expected a fresh logical session on both sides")
	}
	if srv.SessionsCount() != 1 {
		t.Fatal("unexpected number of origin sessions")
	}
	checkTransfer(t, fresh, freshPeer, []byte("after loss up"))
	checkTransfer(t, freshPeer, fresh, []byte("after loss down"))
}

// Characterize, rather than silently treat a soft threshold as a strict
// memory cap. The pinned upstream permits one small write to cross the limit.
// A future upstream fix may block the second write until reconnect instead.
func TestAPTCPBufferLimitCharacterization(t *testing.T) {
	const timeout = 15 * time.Second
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
	carrier := aptcpbridge.TCPDial(srv.Addr().String())
	local.SetCarrier(carrier)
	client, err := aptcp.NewClient("127.0.0.1", local.Port(), timeout, nil)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = client.Close() })
	client.SetBufferSizeLimit(10)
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
	await(t, "both sides disconnected", func() bool {
		return client.State() == aptcp.StateDisconnectedWaiting && peer.State() == aptcp.StateDisconnectedWaiting
	})
	if n, err := client.Write([]byte("123456")); err != nil || n != 6 {
		t.Fatalf("first write: %d %v", n, err)
	}
	second := make(chan error, 1)
	go func() {
		n, err := client.Write([]byte("789012"))
		if err == nil && n != 6 {
			err = io.ErrShortWrite
		}
		second <- err
	}()
	finished := false
	select {
	case err := <-second:
		if err != nil {
			t.Fatal(err)
		}
		finished = true
		t.Logf("buffer threshold=10 queued=%d (soft overshoot if >10)", client.RetransBufferSize())
	case <-time.After(250 * time.Millisecond):
		t.Logf("second write blocked; queued=%d", client.RetransBufferSize())
	}
	local.SetCarrier(carrier)
	if !finished {
		select {
		case err := <-second:
			if err != nil {
				t.Fatal(err)
			}
		case <-ctx.Done():
			t.Fatal("second write did not resume")
		}
	}
	checkTransferExpected(t, client, peer, []byte("!"), []byte("123456789012!"))
	await(t, "ACK queue drained", func() bool { return client.RetransBufferSize() == 0 })
}
