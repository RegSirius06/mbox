package main

import (
	"context"
	"errors"
	"log"
	"net"
	"time"

	aptcp "github.com/Doctorgth/ptcp_go"
	"github.com/RegSirius06/mbox/common/aptcpbridge"
	"github.com/RegSirius06/mbox/common/mbd3"
)

type mbd3CarrierFactory func(context.Context, string, [32]byte) (*tunnel, error)

func installMBD3Carrier(b *aptcpbridge.Bridge, outer *tunnel) {
	b.SetCarrier(func(ctx context.Context) (net.Conn, error) {
		if err := ctx.Err(); err != nil {
			return nil, err
		}
		select {
		case <-outer.done:
			return nil, errors.New("Noise carrier closed")
		default:
		}
		a, z := net.Pipe()
		go outer.handleLocalStream(mbd3.Guard(z), true)
		return a, nil
	})
}

func retireMBD3Carrier(outer *tunnel) {
	if outer == nil {
		return
	}
	outer.fail(errors.New("MBD3 carrier retired"))
	outer.streamsMu.Lock()
	ids := make([]uint32, 0, len(outer.streams))
	for id := range outer.streams {
		ids = append(ids, id)
	}
	outer.streamsMu.Unlock()
	for _, id := range ids {
		outer.closeLocal(id, false)
	}
	outer.closeCarrier(true)
	outer.http.CloseIdleConnections()
}

// Waits are cancellable; external dials are disabled between active windows.
var mbd3RecoveryPauses = [...]time.Duration{10 * time.Second, 30 * time.Second, time.Minute, 2 * time.Minute}

func waitMBD3(ctx context.Context, d time.Duration) bool {
	timer := time.NewTimer(d)
	defer timer.Stop()
	select {
	case <-ctx.Done():
		return false
	case <-timer.C:
		return true
	}
}

func recoverMBD3(ctx context.Context, inner *tunnel, b *aptcpbridge.Bridge, c *aptcp.Client, factory mbd3CarrierFactory, root string, key [32]byte) *tunnel {
	for window := 0; window < 5; window++ {
		log.Printf("NET stage=MBD3 code=RECOVERY_WINDOW index=%d", window+1)
		until := time.Now().Add(5 * time.Minute)
		for time.Now().Before(until) && ctx.Err() == nil && c.State() != aptcp.StateClosed {
			deadline := time.Now().Add(15 * time.Second)
			if until.Before(deadline) {
				deadline = until
			}
			attempt, cancel := context.WithDeadline(ctx, deadline)
			next, err := factory(attempt, root, key)
			if err == nil {
				installMBD3Carrier(b, next)
				// Established alone is insufficient: upstream can still be replaying.
				// An authenticated logical PING must complete on the resumed connection.
				for attempt.Err() == nil && c.State() != aptcp.StateClosed {
					select {
					case <-next.done:
						err = errors.New("candidate failed")
					default:
					}
					if err != nil {
						break
					}
					if c.State() == aptcp.StateEstablished {
						// A stale Established state before the physical bridge reconnects is
						// harmless: only a fresh logical reply can pass this probe.
						budget := time.Until(deadline)
						if budget > healthTimeout {
							budget = healthTimeout
						}
						if budget > 0 && inner.healthProbe(budget) == nil && attempt.Err() == nil {
							cancel()
							log.Print("NET stage=MBD3 code=CARRIER_RESUMED")
							return next
						}
						break
					}
					if !waitMBD3(attempt, 100*time.Millisecond) {
						break
					}
				}
				b.SetCarrier(nil)
				retireMBD3Carrier(next)
			}
			cancel()
			if !waitMBD3(ctx, time.Second) {
				return nil
			}
		}
		if ctx.Err() != nil || c.State() == aptcp.StateClosed {
			return nil
		}
		if window < len(mbd3RecoveryPauses) {
			log.Printf("NET stage=MBD3 code=RECOVERY_PAUSE seconds=%d", int(mbd3RecoveryPauses[window]/time.Second))
			if !waitMBD3(ctx, mbd3RecoveryPauses[window]) {
				return nil
			}
		}
	}
	return nil
}

// Only this worker owns the current carrier. The logical mux and APTCP
// socket are not restarted when an authenticated Noise session is lost.
func superviseMBD3(inner, first *tunnel, b *aptcpbridge.Bridge, c *aptcp.Client, factory mbd3CarrierFactory, finished chan struct{}) {
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	go func() {
		select {
		case <-inner.done:
			cancel()
		case <-ctx.Done():
		}
	}()
	current := first
	defer func() {
		_ = c.Close()
		b.Close()
		if current != nil {
			current.closeRemote()
			current.fail(errors.New("MBD3 stopped"))
			current.http.CloseIdleConnections()
		}
		inner.streamsMu.Lock()
		ids := make([]uint32, 0, len(inner.streams))
		for id := range inner.streams {
			ids = append(ids, id)
		}
		inner.streamsMu.Unlock()
		for _, id := range ids {
			inner.closeLocal(id, false)
		}
		close(finished)
	}()
	root, key := first.sid, first.crypto.controlKey
	// Keep the existing authenticated health probe, but a failed carrier no
	// longer terminates the application-facing listener immediately.
	for ctx.Err() == nil {
		failed := inner.healthProbe(healthTimeout) != nil
		if !failed {
			log.Print("NET stage=MBOX_HEALTH code=OK")
			inner.logStats()
			interval := healthIdleInterval
			if inner.activeStreams() > 0 {
				interval = healthActiveInterval
			}
			timer := time.NewTimer(jitterDuration(interval, 30))
			select {
			case <-ctx.Done():
			case <-current.done:
				failed = true
			case <-inner.healthWake:
			case <-timer.C:
			}
			timer.Stop()
		}
		if ctx.Err() != nil {
			return
		}
		select {
		case <-inner.done:
			return
		default:
		}
		select {
		case <-current.done:
			failed = true
		default:
		}
		if !failed {
			continue
		}
		log.Print("NET stage=MBD3 code=CARRIER_LOST")
		b.SetCarrier(nil)
		retireMBD3Carrier(current)
		current = nil
		current = recoverMBD3(ctx, inner, b, c, factory, root, key)
		if current == nil {
			if ctx.Err() == nil {
				log.Print("NET stage=MBD3 code=RECOVERY_EXHAUSTED")
				inner.fail(coreFailure{"HEALTH", errors.New("MBD3 recovery exhausted")})
			}
			return
		}
	}
}
