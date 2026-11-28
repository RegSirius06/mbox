package main

import (
	"errors"
	"log"
	"net"
	"net/http"
	"net/http/fcgi"
	"os"
	"os/signal"
	"sync"
	"syscall"
)

// A SIGUSR1 asks this worker to retire after its last HTTP request, without
// interrupting a stream or cancelling an Origin request. Apache starts a new
// worker when it needs one; this process must never spawn workers itself.
type fcgiIdleRetirement struct {
	mu            sync.Mutex
	active        int
	requested     bool
	retired       bool
	closeListener func()
}

func (g *fcgiIdleRetirement) request() {
	g.mu.Lock()
	g.requested = true
	closeNow := g.active == 0 && !g.retired
	if closeNow {
		g.retired = true
	}
	g.mu.Unlock()
	if closeNow {
		g.closeListener()
	}
}

func (g *fcgiIdleRetirement) wrap(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		g.mu.Lock()
		if g.retired {
			g.mu.Unlock()
			w.Header().Set("Retry-After", "1")
			http.Error(w, "Service Busy", http.StatusServiceUnavailable)
			return
		}
		g.active++
		g.mu.Unlock()
		defer func() {
			g.mu.Lock()
			g.active--
			closeNow := g.requested && g.active == 0 && !g.retired
			if closeNow {
				g.retired = true
			}
			g.mu.Unlock()
			if closeNow {
				g.closeListener()
			}
		}()
		next.ServeHTTP(w, r)
	})
}

func (g *fcgiIdleRetirement) isRetired() bool {
	g.mu.Lock()
	defer g.mu.Unlock()
	return g.retired
}

func serveRotatableFastCGI(handler http.Handler) error {
	listener, err := net.FileListener(os.Stdin)
	if err != nil {
		return err
	}
	defer listener.Close()
	retire := &fcgiIdleRetirement{closeListener: func() { _ = listener.Close() }}
	signals := make(chan os.Signal, 1)
	done := make(chan struct{})
	signal.Notify(signals, syscall.SIGUSR1)
	defer signal.Stop(signals)
	go func() {
		select {
		case <-signals:
			log.Printf("FCGI_ROTATE_REQUESTED")
			retire.request()
		case <-done:
		}
	}()
	err = fcgi.Serve(fcgiDeadlineListener{listener, fcgiReadIdle, fcgiWriteIdle}, retire.wrap(handler))
	close(done)
	if retire.isRetired() && (err == nil || errors.Is(err, net.ErrClosed)) {
		log.Printf("FCGI_WORKER_EXIT reason=idle_rotation")
		return nil
	}
	return err
}
