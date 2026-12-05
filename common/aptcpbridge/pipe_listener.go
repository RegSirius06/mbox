package aptcpbridge

import (
	"context"
	"net"
	"sync"
)

// PipeListener hands a connection directly to an in-process acceptor.
// It creates no kernel socket, filesystem entry, or externally dialable name.
// Close stops new handoffs; accepted connections belong to their callers.
type PipeListener struct {
	incoming chan net.Conn
	done     chan struct{}
	once     sync.Once
}

func NewPipeListener() *PipeListener {
	return &PipeListener{incoming: make(chan net.Conn), done: make(chan struct{})}
}

func (l *PipeListener) Accept() (net.Conn, error) {
	select {
	case <-l.done:
		return nil, net.ErrClosed
	case c := <-l.incoming:
		select {
		case <-l.done:
			_ = c.Close()
			return nil, net.ErrClosed
		default:
			return c, nil
		}
	}
}

func (l *PipeListener) DialContext(ctx context.Context) (net.Conn, error) {
	if err := ctx.Err(); err != nil {
		return nil, err
	}
	select {
	case <-l.done:
		return nil, net.ErrClosed
	default:
	}
	a, b := net.Pipe()
	select {
	case <-ctx.Done():
		_ = a.Close()
		_ = b.Close()
		return nil, ctx.Err()
	case <-l.done:
		_ = a.Close()
		_ = b.Close()
		return nil, net.ErrClosed
	case l.incoming <- b:
		// The acceptor owns b once the handoff succeeds.
		if err := ctx.Err(); err != nil {
			_ = a.Close()
			return nil, err
		}
		select {
		case <-l.done:
			_ = a.Close()
			return nil, net.ErrClosed
		default:
			return a, nil
		}
	}
}

func (l *PipeListener) Close() error {
	l.once.Do(func() { close(l.done) })
	return nil
}

func (l *PipeListener) Addr() net.Addr { return pipeAddr{} }

type pipeAddr struct{}

func (pipeAddr) Network() string { return "pipe" }
func (pipeAddr) String() string  { return "in-process" }

var _ net.Listener = (*PipeListener)(nil)
