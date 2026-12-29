package main

import (
	"bytes"
	"context"
	"crypto/tls"
	"io"
	"net"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/quic-go/quic-go/http3"
)

// Keep fourteen normal requests in flight, then issue the exact bodyless
// CLOSE form produced by existing clients. Leave room for a new OPEN too.
func TestGatewayCleanupDuringLoad(t *testing.T) {
	const dataSlots = maxConcurrent - 2
	paths := originPaths{"/open", "/up/", "/down/", "/close/"}
	cleanup := paths.close + strings.Repeat("a", 32) + "?cmac=" + strings.Repeat("A", 43)
	originURL, _ := loopbackURL("http://127.0.0.1:18449")
	entered := make(chan struct{}, maxConcurrent)
	release := make(chan struct{})
	upstream := &http.Client{Transport: slotTransport(func(r *http.Request) (*http.Response, error) {
		if r.URL.Path != paths.open {
			entered <- struct{}{}
			select {
			case <-release:
			case <-r.Context().Done():
				return nil, r.Context().Err()
			}
		}
		return &http.Response{StatusCode: 204, Body: http.NoBody, Header: make(http.Header)}, nil
	})}
	packet, err := net.ListenPacket("udp4", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	defer packet.Close()
	ca := makeTestQUICCA(t)
	file := filepath.Join(t.TempDir(), "ca.pem")
	if err := os.WriteFile(file, ca.pem, 0600); err != nil {
		t.Fatal(err)
	}
	srv := &http3.Server{
		TLSConfig: &tls.Config{Certificates: []tls.Certificate{makeTestQUICLeaf(t, ca, net.ParseIP("127.0.0.1"), false)}},
		Handler:   makeServerHandler(originURL, paths, make([]byte, 32), upstream),
	}
	go func() { _ = srv.Serve(packet) }()
	defer srv.Close()
	client, tr, err := quicHTTPClient(file)
	if err != nil {
		t.Fatal(err)
	}
	defer tr.Close()
	ctx, cancel := context.WithTimeout(context.Background(), 6*time.Second)
	defer cancel()
	request := func(method, path string) int {
		req, err := http.NewRequestWithContext(ctx, method, "https://"+packet.LocalAddr().String()+path, nil)
		if err != nil {
			return -1
		}
		r, err := client.Do(req)
		if err != nil {
			return -1
		}
		r.Body.Close()
		return r.StatusCode
	}
	result := make(chan int, dataSlots+1)
	hold := func(method, path string) {
		t.Helper()
		go func() { result <- request(method, path) }()
		select {
		case <-entered:
		case status := <-result:
			t.Fatalf("expected pending %s, got %d", method, status)
		case <-ctx.Done():
			t.Fatal(ctx.Err())
		}
	}
	for i := 0; i < dataSlots; i++ {
		hold("GET", "/down/session")
	}
	hold("POST", cleanup)
	if status := request("POST", cleanup); status != 503 {
		t.Fatalf("second cleanup displaced OPEN: %d", status)
	}
	if status := request("POST", paths.open); status != 204 {
		t.Fatalf("OPEN blocked: %d", status)
	}
	close(release)
	for range dataSlots + 1 {
		if status := <-result; status != 204 {
			t.Fatalf("in-flight request aborted: %d", status)
		}
	}
}

type deadlineWriter struct {
	*httptest.ResponseRecorder
	read, write time.Time
}

func (w *deadlineWriter) SetReadDeadline(d time.Time) error  { w.read = d; return nil }
func (w *deadlineWriter) SetWriteDeadline(d time.Time) error { w.write = d; return nil }

type timedOutBody struct{}

func (timedOutBody) Read([]byte) (int, error) { return 0, os.ErrDeadlineExceeded }

func TestBoundGatewayStream(t *testing.T) {
	paths := originPaths{"/open", "/up/", "/down/", "/close/"}
	h := makeServerHandler(nil, paths, make([]byte, 32), localHTTPClient())
	for _, tc := range []struct {
		path   string
		body   io.Reader
		status int
	}{
		{paths.open, timedOutBody{}, http.StatusRequestTimeout},
		{paths.close + strings.Repeat("a", 32) + "?cmac=" + strings.Repeat("A", 43), bytes.NewReader([]byte{1}), http.StatusRequestEntityTooLarge},
	} {
		w := &deadlineWriter{ResponseRecorder: httptest.NewRecorder()}
		r := httptest.NewRequest(http.MethodPost, tc.path, tc.body)
		r.ProtoMajor = 3
		r.ContentLength = 0
		start := time.Now()
		h.ServeHTTP(w, r)
		if !w.read.After(start) || w.write.Before(w.read) || w.write.After(time.Now().Add(21*time.Second)) || w.Code != tc.status {
			t.Fatalf("read deadline %v write deadline %v status %d", w.read, w.write, w.Code)
		}
	}
}
