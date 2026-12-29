package main

import (
	"context"
	"io"
	"log"
	"os"
	"os/signal"
	"runtime"
	"syscall"
)

var coreBuild = "unknown" // injected by Android build-core.sh

func main() {
	log.Printf("NET stage=PROCESS code=CORE_BUILD %s", coreBuild)
	// Register before the first handshake so an early wake signal cannot terminate startup.
	probeSigCh := make(chan os.Signal, 1)
	signal.Notify(probeSigCh, syscall.SIGUSR1)
	if runtime.GOOS == "android" {
		signal.Notify(probeSigCh, syscall.SIGWINCH)
	}
	defer signal.Stop(probeSigCh)
	reconnectSigCh := make(chan os.Signal, 1)
	signal.Notify(reconnectSigCh, syscall.SIGUSR2)
	defer signal.Stop(reconnectSigCh)
	pathsSigCh := make(chan os.Signal, 1)
	signal.Notify(pathsSigCh, syscall.SIGHUP)
	defer signal.Stop(pathsSigCh)
	if err := loadRuntimeConfig(runtimeConfigPath("/etc/mbox/client.json")); err != nil {
		logCoreFailure(coreFailure{"CONFIG", err})
	}

	if os.Getenv("MBOX_PROBE_ONLY") == "1" {
		// The Android probe never opens a logical session, SOCKS listener or direct socket.
		// Credentials arrive through an anonymous child stdin pipe, not a file or argv.
		file := os.Getenv("MBOX_MBD3_CARRIERS")
		var keys [64]byte
		if file == "" || pskFile != "stdin" || serverPubFile != "stdin" {
			log.Print("NET stage=MBD3 code=PATH_PROBE_UNAVAILABLE")
			return
		}
		if _, err := io.ReadFull(os.Stdin, keys[:]); err != nil {
			log.Print("NET stage=MBD3 code=PATH_PROBE_UNAVAILABLE")
			return
		}
		defer clear(keys[:])
		manager := &mbd3PathManager{file: file, psk: keys[:32], pub: keys[32:]}
		manager.measurePaths(context.Background())
		return
	}

	t, err := newConfiguredTunnel()
	if err != nil {
		logCoreFailure(coreFailure{"OPEN", err})
	}

	// The supervisor may request a stop as soon as it sees CORE_PID.
	sigCh := make(chan os.Signal, 1)
	signal.Notify(sigCh, os.Interrupt, syscall.SIGTERM)
	defer signal.Stop(sigCh)

	ln, err := listenLocalSOCKS(listen)
	if err != nil {
		t.closeRemote()
		logCoreFailure(coreFailure{"LISTEN", err})
	}

	log.Printf("NET stage=PROCESS code=CORE_PID pid=%d", os.Getpid())
	log.Printf(
		"MBox client SOCKS listening on %s session=%s",
		ln.Addr().Network(),
		redactedSessionID(t.sid),
	)

	shutdown := make(chan struct{})
	defer close(shutdown)
	// Android asks for one immediate authenticated probe on wake/Doze exit.
	go func() {
		for {
			select {
			case sig := <-probeSigCh:
				if sig == syscall.SIGWINCH {
					t.wakeAfterSuspend()
				}
				t.recoveryWake.Store(true)
				t.pokeHealth()
			case <-reconnectSigCh:
				t.forceReconnect.Store(true)
				t.pokeHealth()
			case <-pathsSigCh:
				t.probePaths.Store(true)
				t.pokeHealth()
			case <-t.done:
				return
			case <-shutdown:
				return
			}
		}
	}()

	// Only an explicit shutdown is a successful process exit. The supervisor
	// owns transport selection; the core must report a failed logical tunnel.
	if err := serveCoreListener(ln, t.fatalErr, sigCh, t.closeRemote, t.handleLocal); err != nil {
		t.logStats()
		if t.mbd3Close != nil {
			t.mbd3Close()
		}
		logCoreFailure(err)
	}
}
