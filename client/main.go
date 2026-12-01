package main

import (
	"log"
	"net"
	"os"
	"os/signal"
	"syscall"

	"github.com/RegSirius06/mbox/common/procdiag"
)

var coreBuild = "unknown" // injected by Android build-core.sh

func main() {
	log.Printf("NET stage=PROCESS code=CORE_BUILD %s", coreBuild)
	// Register before the first handshake so an early wake signal cannot terminate startup.
	probeSigCh := make(chan os.Signal, 1)
	signal.Notify(probeSigCh, syscall.SIGUSR1)
	defer signal.Stop(probeSigCh)
	if err := loadRuntimeConfig(runtimeConfigPath("/etc/mbox/client.json")); err != nil {
		logCoreFailure(coreFailure{"CONFIG", err})
	}

	defer procdiag.Start("CORE")()

	t, err := newConfiguredTunnel()
	if err != nil {
		logCoreFailure(coreFailure{"OPEN", err})
	}

	ln, err := net.Listen("tcp", listen)
	if err != nil {
		logCoreFailure(coreFailure{"LISTEN", err})
	}

	log.Printf("NET stage=PROCESS code=CORE_PID pid=%d", os.Getpid())
	log.Printf(
		"MBox client SOCKS listening on %s session=%s",
		listen,
		redactedSessionID(t.sid),
	)

	shutdown := make(chan struct{})
	defer close(shutdown)
	sigCh := make(chan os.Signal, 1)
	signal.Notify(sigCh, os.Interrupt, syscall.SIGTERM)
	defer signal.Stop(sigCh)
	// Android asks for one immediate authenticated probe on wake/Doze exit.
	go func() {
		for {
			select {
			case <-probeSigCh:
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
