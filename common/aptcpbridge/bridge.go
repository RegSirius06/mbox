package aptcpbridge

import (
	"context"
	"io"
	"net"
	"sync"
)

// Bridge exposes one local TCP endpoint for one logical APTCP client.
// A carrier dial must return an ordered full-duplex stream and honor ctx
// during establishment. The Bridge does not retry, buffer or replay data.
type Bridge struct {
	ln     net.Listener
	mu     sync.Mutex
	ctx    context.Context
	cancel context.CancelFunc
	dial   func(context.Context) (net.Conn, error)
	closed bool
	done   chan struct{}
}

func New() (*Bridge, error) {
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		return nil, err
	}
	ctx, cancel := context.WithCancel(context.Background())
	b := &Bridge{ln: ln, ctx: ctx, cancel: cancel, done: make(chan struct{})}
	go b.serve()
	return b, nil
}

func (b *Bridge) Port() int { return b.ln.Addr().(*net.TCPAddr).Port }

// setCarrier invalidates the old physical connection, not the APTCP session.
// nil means no external carrier may be dialed (offline or recovery pause).
func (b *Bridge) SetCarrier(dial func(context.Context) (net.Conn, error)) {
	b.mu.Lock()
	defer b.mu.Unlock()
	if b.closed {
		return
	}
	b.cancel()
	b.ctx, b.cancel = context.WithCancel(context.Background())
	b.dial = dial
}

func (b *Bridge) serve() {
	defer close(b.done)
	for {
		local, err := b.ln.Accept()
		if err != nil {
			return
		}
		b.mu.Lock()
		ctx, dial := b.ctx, b.dial
		b.mu.Unlock()
		if dial == nil || ctx.Err() != nil {
			_ = local.Close()
			continue
		}
		// Closing the old local socket is the signal that makes APTCP resume.
		stop := context.AfterFunc(ctx, func() { _ = local.Close() })
		remote, err := dial(ctx)
		if err != nil || remote == nil {
			if remote != nil {
				_ = remote.Close()
			}
			_ = local.Close()
			stop()
			continue
		}
		if ctx.Err() == nil {
			relay(ctx, local, remote)
		}
		_ = local.Close()
		_ = remote.Close()
		stop()
	}
}

// A failure/EOF in either direction invalidates this entire physical stream.
func relay(ctx context.Context, a, b net.Conn) {
	closeBoth := func() { _ = a.Close(); _ = b.Close() }
	stop := context.AfterFunc(ctx, closeBoth)
	defer stop()
	done := make(chan struct{})
	go func() { defer close(done); _, _ = io.Copy(b, a); closeBoth() }()
	_, _ = io.Copy(a, b)
	closeBoth()
	<-done
}

func (b *Bridge) Close() {
	b.mu.Lock()
	if !b.closed {
		b.closed = true
		b.cancel()
		_ = b.ln.Close()
	}
	b.mu.Unlock()
	<-b.done
}

func TCPDial(addr string) func(context.Context) (net.Conn, error) {
	return func(ctx context.Context) (net.Conn, error) {
		return (&net.Dialer{}).DialContext(ctx, "tcp", addr)
	}
}

func (b *Bridge) Addr() net.Addr { return b.ln.Addr() }
