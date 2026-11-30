package main

import (
	"errors"
	"net"
	"os"
	"os/exec"
	"strings"
	"testing"
	"time"
)

func testCoreListener(t *testing.T) net.Listener {
	t.Helper()
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = ln.Close() })
	return ln
}

func waitCoreResult(t *testing.T, result <-chan error) error {
	t.Helper()
	select {
	case err := <-result:
		return err
	case <-time.After(2 * time.Second):
		t.Fatal("listener did not stop")
		return nil
	}
}

func TestCoreListenerReturnsFatalCause(t *testing.T) {
	for i := 0; i < 50; i++ {
		ln := testCoreListener(t)
		fatal := make(chan error, 1)
		result := make(chan error, 1)
		cause := errors.New("test failure")
		fatal <- coreFailure{"HEALTH", cause}
		go func() { result <- serveCoreListener(ln, fatal, nil, func() {}, func(c net.Conn) { _ = c.Close() }) }()
		if err := waitCoreResult(t, result); !errors.Is(err, cause) || coreFailureReason(err) != "HEALTH" {
			t.Fatalf("fatal failure lost: %v", err)
		}
	}
}

func TestCoreListenerGracefulStop(t *testing.T) {
	ln := testCoreListener(t)
	signals := make(chan os.Signal, 1)
	result := make(chan error, 1)
	closed := make(chan struct{})
	go func() {
		result <- serveCoreListener(ln, nil, signals, func() { close(closed) }, func(c net.Conn) { _ = c.Close() })
	}()
	signals <- os.Interrupt
	if err := waitCoreResult(t, result); err != nil {
		t.Fatal(err)
	}
	select {
	case <-closed:
	default:
		t.Fatal("remote close not called")
	}
}

func TestCoreListenerUnexpectedCloseIsFailure(t *testing.T) {
	ln := testCoreListener(t)
	_ = ln.Close()
	err := serveCoreListener(ln, nil, nil, func() {}, func(c net.Conn) { _ = c.Close() })
	if err == nil || coreFailureReason(err) != "ACCEPT" {
		t.Fatalf("unexpected result %v", err)
	}
}

func TestCoreFatalProcessExit(t *testing.T) {
	if os.Getenv("MBOX_TEST_FATAL_EXIT") == "1" {
		logCoreFailure(coreFailure{"HEALTH", errors.New("test failure")})
		return
	}
	cmd := exec.Command(os.Args[0], "-test.run=^TestCoreFatalProcessExit$")
	cmd.Env = append(os.Environ(), "MBOX_TEST_FATAL_EXIT=1")
	output, err := cmd.CombinedOutput()
	var exit *exec.ExitError
	if !errors.As(err, &exit) || exit.ExitCode() != 1 || !strings.Contains(string(output), "CORE_FATAL_HEALTH") {
		t.Fatalf("expected exit 1 and fixed reason, got %v: %s", err, output)
	}
}

func TestCoreFailureReasonDoesNotExposeErrorText(t *testing.T) {
	if got := coreFailureReason(coreFailure{"secret-value", errors.New("secret")}); got != "INTERNAL" {
		t.Fatalf("unknown reason exported: %q", got)
	}
}
