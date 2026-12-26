package main

import (
	"errors"
	"net"
	"os"
)

// Nil channels disable Unix control events. Interrupt handling stays active.
func controlSignals() (chan os.Signal, chan os.Signal, chan os.Signal) { return nil, nil, nil }
func isSuspendWake(os.Signal) bool                                     { return false }

// The Windows service must supply a private endpoint before accepting traffic.
func listenLocalSOCKS(string) (net.Listener, error) {
	return nil, errors.New("Windows private SOCKS IPC is not implemented")
}
