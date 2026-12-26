//go:build !windows

package main

import (
	"os"
	"os/signal"
	"runtime"
	"syscall"
)

func controlSignals() (probeSigCh, reconnectSigCh, pathsSigCh chan os.Signal) {
	probeSigCh = make(chan os.Signal, 1)
	signal.Notify(probeSigCh, syscall.SIGUSR1)
	if runtime.GOOS == "android" {
		signal.Notify(probeSigCh, syscall.SIGWINCH)
	}
	reconnectSigCh = make(chan os.Signal, 1)
	signal.Notify(reconnectSigCh, syscall.SIGUSR2)
	pathsSigCh = make(chan os.Signal, 1)
	signal.Notify(pathsSigCh, syscall.SIGHUP)
	return
}
func isSuspendWake(sig os.Signal) bool { return sig == syscall.SIGWINCH }
