package main

import (
	"errors"
	"fmt"
	"log"
	"net"
	"os"
)

// Local diagnostics only: reason codes are never part of the wire protocol.
type coreFailure struct {
	reason string
	err    error
}

func (e coreFailure) Error() string { return e.err.Error() }
func (e coreFailure) Unwrap() error { return e.err }

func coreFailureReason(err error) string {
	var failure coreFailure
	if errors.As(err, &failure) {
		switch failure.reason {
		case "CONFIG", "OPEN", "LISTEN", "ACCEPT", "HEALTH", "UP_SESSION_LOST",
			"DOWN_SESSION_LOST", "UP_UNAVAILABLE", "DOWN_UNAVAILABLE", "DOWN_PROTOCOL",
			"DOWN_AUTH", "DOWN_ORDER", "DOWN_MEMORY", "DOWN_FRAME":
			return failure.reason
		}
	}
	return "INTERNAL"
}

func logCoreFailure(err error) {
	log.Printf("NET stage=PROCESS code=CORE_FATAL_%s", coreFailureReason(err))
	log.Fatalf("FATAL: %v", err)
}

// Keep the process/transport lifecycle separate from the logical tunnel. Send
// the termination result before closing the listener so Accept cannot race it.
func serveCoreListener(ln net.Listener, fatal <-chan error, signals <-chan os.Signal,
	closeRemote func(), handle func(net.Conn)) error {
	stopped := make(chan struct{})
	defer close(stopped)
	defer ln.Close()
	result := make(chan error, 1)
	go func() {
		select {
		case err := <-fatal:
			if err == nil {
				err = errors.New("tunnel terminated without a cause")
			}
			result <- err
		case sig := <-signals:
			log.Printf("SHUTDOWN signal=%s", sig)
			closeRemote()
			result <- nil
		case <-stopped:
			return
		}
		_ = ln.Close()
	}()
	for {
		conn, err := ln.Accept()
		if err != nil {
			select {
			case outcome := <-result:
				return outcome
			default:
				return coreFailure{"ACCEPT", fmt.Errorf("SOCKS accept: %w", err)}
			}
		}
		go handle(conn)
	}
}
