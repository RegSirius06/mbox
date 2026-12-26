package main

import (
	"context"
	"errors"
	"testing"
	"time"

	"github.com/quic-go/quic-go"
)

func TestProtectedHandshakeFreshSocket(t *testing.T) {
	ctx, cancel := context.WithTimeout(context.Background(), 2*time.Second)
	defer cancel()
	firstDone := make(chan struct{})
	winner := new(quic.Conn)
	got, err := raceProtectedHandshake(ctx, time.Millisecond, func(c context.Context, small bool) (*quic.Conn, error) {
		if small {
			return winner, nil
		}
		defer close(firstDone)
		<-c.Done()
		return nil, c.Err()
	})
	if err != nil || got != winner {
		t.Fatal("stalled first socket prevented recovery", err)
	}
	select {
	case <-firstDone:
	case <-ctx.Done():
		t.Fatal("losing dial was not canceled")
	}
}

func TestProtectedHandshakeNoRetryOnImmediateFailure(t *testing.T) {
	blocked := errors.New("broker rejected socket")
	calls := make(chan bool, 2)
	dial := func(_ context.Context, small bool) (*quic.Conn, error) {
		calls <- small
		return nil, blocked
	}
	if _, err := raceProtectedHandshake(context.Background(), time.Hour, dial); err != blocked || len(calls) != 1 || <-calls {
		t.Fatal("expected one failed primary dial", err)
	}
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	if _, err := raceProtectedHandshake(ctx, time.Hour, dial); err != context.Canceled || len(calls) != 0 {
		t.Fatal("started dial after cancellation", err)
	}
}
