package aptcpbridge

import (
	"context"
	"errors"
	"io"
	"net"
	"sync"
	"testing"
	"time"
)

func TestPipeListenerTransfer(t *testing.T) {
	l := NewPipeListener()
	defer l.Close()
	ctx, cancel := context.WithTimeout(context.Background(), time.Second)
	defer cancel()
	if l.Addr().Network() != "pipe" {
		t.Fatal("unexpected network endpoint")
	}
	if c, err := (&net.Dialer{}).DialContext(ctx, l.Addr().Network(), l.Addr().String()); err == nil {
		c.Close()
		t.Fatal("in-process address externally dialable")
	}
	result := make(chan error, 1)
	go func() {
		c, err := l.Accept()
		if err != nil {
			result <- err
			return
		}
		defer c.Close()
		_ = c.SetDeadline(time.Now().Add(time.Second))
		var p [1]byte
		if _, err = io.ReadFull(c, p[:]); err == nil {
			_, err = c.Write(p[:])
		}
		result <- err
	}()
	c, err := l.DialContext(ctx)
	if err != nil {
		t.Fatal(err)
	}
	defer c.Close()
	_ = c.SetDeadline(time.Now().Add(time.Second))
	if _, err = c.Write([]byte{42}); err != nil {
		t.Fatal(err)
	}
	var p [1]byte
	if _, err = io.ReadFull(c, p[:]); err != nil || p[0] != 42 {
		t.Fatalf("echo: %v %v", p, err)
	}
	if err = <-result; err != nil {
		t.Fatal(err)
	}
}

func TestPipeListenerCancelAndClose(t *testing.T) {
	l := NewPipeListener()
	ctx, cancel := context.WithTimeout(context.Background(), 20*time.Millisecond)
	defer cancel()
	if c, err := l.DialContext(ctx); !errors.Is(err, context.DeadlineExceeded) {
		if c != nil {
			c.Close()
		}
		t.Fatalf("unaccepted dial: %v", err)
	}
	result := make(chan error, 1)
	go func() {
		c, err := l.Accept()
		if c != nil {
			c.Close()
		}
		result <- err
	}()
	_ = l.Close()
	_ = l.Close()
	select {
	case err := <-result:
		if !errors.Is(err, net.ErrClosed) {
			t.Fatal(err)
		}
	case <-time.After(time.Second):
		t.Fatal("accept not unblocked")
	}
	if c, err := l.DialContext(context.Background()); !errors.Is(err, net.ErrClosed) {
		if c != nil {
			c.Close()
		}
		t.Fatalf("dial after close: %v", err)
	}
}

func TestPipeListenerCloseUnblocksDial(t *testing.T) {
	l := NewPipeListener()
	result := make(chan error, 1)
	go func() {
		c, err := l.DialContext(context.Background())
		if c != nil {
			c.Close()
		}
		result <- err
	}()
	_ = l.Close()
	select {
	case err := <-result:
		if !errors.Is(err, net.ErrClosed) {
			t.Fatal(err)
		}
	case <-time.After(time.Second):
		t.Fatal("dial not unblocked")
	}
}

func TestPipeListenerConcurrentClose(t *testing.T) {
	l := NewPipeListener()
	ctx, cancel := context.WithTimeout(context.Background(), time.Second)
	defer cancel()
	var wg sync.WaitGroup
	for i := 0; i < 32; i++ {
		wg.Add(2)
		go func() {
			defer wg.Done()
			c, err := l.Accept()
			if c != nil {
				_ = c.Close()
			}
			if err != nil && !errors.Is(err, net.ErrClosed) {
				t.Error(err)
			}
		}()
		go func() {
			defer wg.Done()
			c, err := l.DialContext(ctx)
			if c != nil {
				_ = c.Close()
			}
			if err != nil && !errors.Is(err, net.ErrClosed) {
				t.Error(err)
			}
		}()
	}
	_ = l.Close()
	done := make(chan struct{})
	go func() { wg.Wait(); close(done) }()
	select {
	case <-done:
	case <-ctx.Done():
		t.Fatal("handoffs remained blocked after close")
	}
}

func TestPipeListenerAcceptedOwnership(t *testing.T) {
	l := NewPipeListener()
	ctx, cancel := context.WithTimeout(context.Background(), time.Second)
	defer cancel()
	peer := make(chan net.Conn, 1)
	go func() { c, _ := l.Accept(); peer <- c }()
	c, err := l.DialContext(ctx)
	if err != nil {
		t.Fatal(err)
	}
	defer c.Close()
	p := <-peer
	if p == nil {
		t.Fatal("missing accepted connection")
	}
	defer p.Close()
	_ = l.Close()
	_ = c.SetDeadline(time.Now().Add(time.Second))
	_ = p.SetDeadline(time.Now().Add(time.Second))
	result := make(chan error, 1)
	go func() { _, err := p.Write([]byte{7}); result <- err }()
	var data [1]byte
	if _, err := io.ReadFull(c, data[:]); err != nil || data[0] != 7 {
		t.Fatalf("accepted connection changed on listener close: %v %v", data, err)
	}
	if err := <-result; err != nil {
		t.Fatal(err)
	}
	_ = p.Close()
	if _, err := c.Read(data[:]); err != io.EOF {
		t.Fatalf("peer close: %v", err)
	}
}
