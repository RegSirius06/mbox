package main

import (
	"bufio"
	"bytes"
	"context"
	"encoding/binary"
	"encoding/json"
	"io"
	"net"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"sync"
	"testing"
	"time"
)

// Local doubles exercise both existing Go gateway adapters without claiming
// that the device's Cronet or QUIC network stack was tested.
type mbd3TestGateways struct {
	descriptor, quic, https string
	generation              uint64
	qs                      *http.Server
	hl                      net.Listener
	acceptDone              chan struct{}
	wg                      sync.WaitGroup
	once                    sync.Once
}

func newMBD3TestGateways(t *testing.T, handler http.Handler) *mbd3TestGateways {
	t.Helper()
	// Unix socket path limit on Linux: use a short temp directory rather than the
	// long Go test subdirectory name.
	dir, err := os.MkdirTemp("", "mbd3gw-")
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { os.RemoveAll(dir) })
	g := &mbd3TestGateways{descriptor: filepath.Join(dir, "carriers.json"), quic: filepath.Join(dir, "q.sock")}
	q, err := net.Listen("unix", g.quic)
	if err != nil {
		t.Fatal(err)
	}
	qs := &http.Server{Handler: handler, ReadHeaderTimeout: 5 * time.Second}
	g.qs = qs
	go qs.Serve(q)
	t.Cleanup(g.close)
	h, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	g.https = h.Addr().String()
	// All active connections are bounded by deadlines, client cancellation, and
	// listener shutdown. The bridge only accepts the fixed test token.
	g.hl = h
	g.acceptDone = make(chan struct{})
	go func() {
		defer close(g.acceptDone)
		for {
			c, e := h.Accept()
			if e != nil {
				return
			}
			g.wg.Add(1)
			go func() { defer g.wg.Done(); serveMBD3TestBridge(c, handler) }()
		}
	}()
	return g
}
func (g *mbd3TestGateways) close() {
	g.once.Do(func() {
		if g.hl != nil {
			g.hl.Close()
			<-g.acceptDone
			g.wg.Wait()
		}
		if g.qs != nil {
			ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
			defer cancel()
			_ = g.qs.Shutdown(ctx)
		}
	})
}
func (g *mbd3TestGateways) selectPath(t *testing.T, path string) {
	t.Helper()
	g.generation++
	d := map[string]any{"generation": g.generation, "failback": false}
	if path == "QUIC" {
		d["quic"] = g.quic
		d["quic_generation"] = g.generation
	} else {
		d["https"] = g.https
		d["https_generation"] = g.generation
		d["token"] = "test-only"
	}
	raw, err := json.Marshal(d)
	if err != nil {
		t.Fatal(err)
	}
	if err = os.WriteFile(g.descriptor+".tmp", raw, 0600); err != nil {
		t.Fatal(err)
	}
	if err = os.Rename(g.descriptor+".tmp", g.descriptor); err != nil {
		t.Fatal(err)
	}
}
func serveMBD3TestBridge(c net.Conn, handler http.Handler) {
	defer c.Close()
	_ = c.SetDeadline(time.Now().Add(20 * time.Second))
	r := bufio.NewReader(c)
	read16 := func() (string, bool) {
		var n uint16
		if binary.Read(r, binary.BigEndian, &n) != nil || n > 4096 {
			return "", false
		}
		b := make([]byte, n)
		_, e := io.ReadFull(r, b)
		return string(b), e == nil
	}
	read32 := func(max uint32) ([]byte, bool) {
		var n uint32
		if binary.Read(r, binary.BigEndian, &n) != nil || n > max {
			return nil, false
		}
		b := make([]byte, n)
		_, e := io.ReadFull(r, b)
		return b, e == nil
	}
	var magic uint32
	if binary.Read(r, binary.BigEndian, &magic) != nil || magic != 0x4d425231 {
		return
	}
	token, ok := read16()
	if !ok || token != "test-only" {
		return
	}
	method, ok := read16()
	if !ok {
		return
	}
	path, ok := read32(8192)
	if !ok {
		return
	}
	var count uint16
	if binary.Read(r, binary.BigEndian, &count) != nil || count > 64 {
		return
	}
	headers := make(http.Header)
	for i := 0; i < int(count); i++ {
		k, ok := read16()
		if !ok {
			return
		}
		v, ok := read16()
		if !ok {
			return
		}
		headers.Add(k, v)
	}
	body, ok := read32(8 << 20)
	if !ok {
		return
	}
	req, err := http.NewRequest(method, "http://127.0.0.1"+string(path), bytes.NewReader(body))
	if err != nil {
		return
	}
	req.Header = headers
	rr := httptest.NewRecorder()
	handler.ServeHTTP(rr, req)
	resp := rr.Result()
	defer resp.Body.Close()
	out, err := io.ReadAll(io.LimitReader(resp.Body, (8<<20)+1))
	if err != nil || len(out) > 8<<20 {
		return
	}
	w := bufio.NewWriter(c)
	_ = binary.Write(w, binary.BigEndian, uint32(0x4d425331))
	_ = binary.Write(w, binary.BigEndian, uint16(resp.StatusCode))
	for _, s := range []string{"", "", "h2"} {
		_ = binary.Write(w, binary.BigEndian, uint16(len(s)))
		_, _ = w.WriteString(s)
	}
	_ = binary.Write(w, binary.BigEndian, uint32(len(out)))
	_, _ = w.Write(out)
	_ = w.Flush()
}
