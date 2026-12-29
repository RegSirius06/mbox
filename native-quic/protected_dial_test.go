package main

import (
	"context"
	"errors"
	"net"
	"os"
	"path/filepath"
	"syscall"
	"testing"
	"time"

	"github.com/quic-go/quic-go"
)

func TestProtectPacketSocketRequiresBrokerAndAck(t *testing.T) {
	udp, err := net.ListenUDP("udp4", nil)
	if err != nil {
		t.Fatal(err)
	}
	defer udp.Close()
	if err := protectPacketSocket(context.Background(), udp, "", ""); err == nil {
		t.Fatal("missing bridge must fail")
	}
	socket := filepath.Join(t.TempDir(), "protect.sock")
	broker, err := net.ListenUnix("unix", &net.UnixAddr{Name: socket, Net: "unix"})
	if err != nil {
		t.Fatal(err)
	}
	defer broker.Close()
	token := "0123456789abcdef0123456789abcdef"
	outcome := make(chan error, 1)
	go func() {
		conn, err := broker.AcceptUnix()
		if err != nil {
			outcome <- err
			return
		}
		defer conn.Close()
		buf := make([]byte, 128)
		control := make([]byte, 128)
		n, oobn, _, _, err := conn.ReadMsgUnix(buf, control)
		if err != nil {
			outcome <- err
			return
		}
		if string(buf[:n]) != token {
			outcome <- syscall.EINVAL
			return
		}
		messages, err := syscall.ParseSocketControlMessage(control[:oobn])
		if err != nil {
			outcome <- err
			return
		}
		if len(messages) != 1 {
			outcome <- syscall.EINVAL
			return
		}
		fds, err := syscall.ParseUnixRights(&messages[0])
		if err != nil || len(fds) != 1 {
			outcome <- syscall.EINVAL
			return
		}
		syscall.Close(fds[0])
		_, err = conn.Write([]byte{0})
		outcome <- err
	}()
	if err := protectPacketSocket(context.Background(), udp, socket, token); err != nil {
		t.Fatal(err)
	}
	if err := <-outcome; err != nil {
		t.Fatal(err)
	}
	if _, err := os.Stat(socket); err != nil {
		t.Fatal(err)
	}
}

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

// Simulate an Android broker stuck in bindSocket after accepting a descriptor.
func TestCanceledBrokerWait(t *testing.T) {
	peer, local := net.Pipe()
	defer peer.Close()
	defer local.Close()
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	result := make(chan error, 1)
	go func() { result <- waitForProtectionAck(ctx, local) }()
	cancel()
	select {
	case err := <-result:
		if !errors.Is(err, context.Canceled) {
			t.Fatalf("unexpected ACK result %v", err)
		}
	case <-time.After(time.Second):
		t.Fatal("canceled dial retained the pending broker connection")
	}
}
