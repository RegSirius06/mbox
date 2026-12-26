package main

import (
	"context"
	"crypto/tls"
	"net"
	"net/http"
	"net/http/httptest"
	"net/url"
	"os"
	"path/filepath"
	"sync/atomic"
	"testing"
	"time"

	"github.com/quic-go/quic-go"
	"github.com/quic-go/quic-go/http3"
)

// Model a NAT mapping that disappeared while the device was suspended.
// The old UDP peer gets no replies, but a fresh handshake still works.
type stalePeer struct {
	net.PacketConn
	drop atomic.Value
}

func (p *stalePeer) WriteTo(b []byte, addr net.Addr) (int, error) {
	if addr.String() == p.drop.Load() {
		return len(b), nil
	}
	return p.PacketConn.WriteTo(b, addr)
}

func TestQUICRecoveryAfterSilentPeer(t *testing.T) {
	ca := makeTestQUICCA(t)
	file := filepath.Join(t.TempDir(), "ca.pem")
	if err := os.WriteFile(file, ca.pem, 0600); err != nil {
		t.Fatal(err)
	}
	udp, err := net.ListenPacket("udp4", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	defer udp.Close()
	packet := &stalePeer{PacketConn: udp}
	leaf := makeTestQUICLeaf(t, ca, net.ParseIP("127.0.0.1"), false)
	var peer atomic.Value
	pending := make(chan struct{}, 1)
	server := &http3.Server{
		TLSConfig: &tls.Config{Certificates: []tls.Certificate{leaf}},
		Handler: http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			if r.Header.Get("X-Mbox-Fresh-Quic") != "" {
				t.Error("private recovery hint reached remote server")
			}
			peer.Store(r.RemoteAddr)
			if r.URL.Path == "/down/old" {
				pending <- struct{}{}
			}
			w.WriteHeader(http.StatusNoContent)
		}),
	}
	go func() { _ = server.Serve(packet) }()
	defer server.Close()
	client, tr, err := quicHTTPClient(file)
	if err != nil {
		t.Fatal(err)
	}
	// Like protectedQUICDial, allocate a new socket for each handshake.
	tr.Dial = quic.DialAddr
	pool := &recoverableHTTP3{}
	pool.current.Store(tr)
	client.Transport = pool
	defer pool.close()
	remote, _ := url.Parse("https://" + udp.LocalAddr().String())
	handler := makeClientHandler(remote, originPaths{open: "/session", up: "/up/", down: "/down/", close: "/close/"}, client)
	request := func(path string, fresh bool, timeout time.Duration) int {
		ctx, cancel := context.WithTimeout(context.Background(), timeout)
		defer cancel()
		ctx = context.WithValue(ctx, http.LocalAddrContextKey, &net.UnixAddr{Net: "unix"})
		req := httptest.NewRequest(http.MethodPost, path, nil).WithContext(ctx)
		if fresh {
			req.Header.Set("X-Mbox-Fresh-Quic", "1")
		}
		w := httptest.NewRecorder()
		handler.ServeHTTP(w, req)
		return w.Code
	}
	if request("/session", false, 2*time.Second) != 204 {
		t.Fatal("initial handshake failed")
	}
	packet.drop.Store(peer.Load())
	for i := 0; i < 2; i++ {
		if request("/session", false, 150*time.Millisecond) != 502 {
			t.Fatal("stale connection was not reproduced")
		}
	}
	// A DOWN or DETACH can still be unwinding when the recovery OPEN arrives.
	old := make(chan int, 1)
	go func() { old <- request("/down/old", false, 5*time.Second) }()
	select {
	case <-pending:
	case <-time.After(time.Second):
		t.Fatal("old request did not reach peer")
	}
	start := time.Now()
	if request("/session", true, 2*time.Second) != 204 {
		t.Fatal("recovery preflight reused the silent connection")
	}
	t.Logf("fresh HTTP/3 response after %v", time.Since(start))
	if request("/session", false, time.Second) != 204 {
		t.Fatal("recovered connection unusable")
	}
	select {
	case status := <-old:
		if status != 502 {
			t.Fatal("retired request succeeded")
		}
	case <-time.After(time.Second):
		t.Fatal("retired request still active")
	}
}
