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
var errMBD3ResumeRejected = errors.New("MBD3 resume rejected after authenticated preflight")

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

// Only explicit requests shorten retry delays. Ordinary traffic cannot create a busy loop.
func waitMBD3Retry(ctx context.Context, inner *tunnel, d time.Duration) bool {
	timer := time.NewTimer(max(0, d))
	defer timer.Stop()
	for ctx.Err() == nil {
		manual := inner.forceReconnect.Swap(false)
		wake := inner.recoveryWake.Swap(false)
		if manual || wake {
			log.Print("NET stage=MBD3 code=RECOVERY_WAKE_RETRY")
			return ctx.Err() == nil
		}
		select {
		case <-ctx.Done():
			return false
		case <-timer.C:
			return ctx.Err() == nil
		case <-inner.healthWake:
		}
	}
	return false
}

// An unauthenticated 404 cannot revoke an account or a logical session.
// Back off only after complete rounds, never on a single losing candidate.
func recoveryDelay(err error, consecutive404 *int) time.Duration {
	if !errors.Is(err, errMBD3Preflight404) {
		*consecutive404 = 0
	} else {
		*consecutive404++
		if *consecutive404 >= 3 {
			return 30 * time.Second
		}
	}
	return time.Second
}

func recoverMBD3(ctx context.Context, inner *tunnel, b *aptcpbridge.Bridge, c *aptcp.Client, factory mbd3CarrierFactory, root string, key [32]byte, prepared *tunnel, end time.Time) *tunnel {
	defer func() {
		if prepared != nil {
			retireMBD3Carrier(prepared)
		}
	}()
	rejected, consecutive404 := 0, 0
	for window := 0; window < 5 && mbd3WallNow().Before(end); window++ {
		log.Printf("NET stage=MBD3 code=RECOVERY_WINDOW index=%d", window+1)
		until := mbd3Earlier(mbd3WallNow().Add(5*time.Minute), end)
		for mbd3WallNow().Before(until) && ctx.Err() == nil && c.State() != aptcp.StateClosed {
			deadline := mbd3Earlier(mbd3WallNow().Add(15*time.Second), until)
			attempt, cancel := context.WithDeadline(ctx, deadline)
			next := prepared
			prepared = nil
			var err error
			if next == nil {
				next, err = factory(attempt, root, key)
			}
			if errors.Is(err, errMBD3ResumeRejected) {
				rejected++
				if rejected >= mbd3ResumeRejectLimit {
					cancel()
					log.Print("NET stage=MBD3 code=RESUME_REJECT_BUDGET")
					return nil
				}
			} else {
				rejected = 0
			}
			if err == nil && next != nil && attempt.Err() == nil && mbd3WallNow().Before(until) {
				next.startCarrierWorkers()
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
						if budget > 0 && inner.healthProbeCarrier(budget, next.done) == nil && attempt.Err() == nil && mbd3WallNow().Before(until) {
							cancel()
							inner.setMBD3UDPCarrier(next)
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
			}
			cancel()
			if next != nil {
				retireMBD3Carrier(next)
			}
			if !mbd3WallNow().Before(until) {
				break
			}
			delay := recoveryDelay(err, &consecutive404)
			if delay > time.Second {
				log.Printf("NET stage=MBD3 code=RECOVERY_PAUSE seconds=%d", int(delay/time.Second))
			}
			if !waitMBD3Retry(ctx, inner, min(delay, time.Until(until))) {
				return nil
			}
		}
		if ctx.Err() != nil || c.State() == aptcp.StateClosed || !mbd3WallNow().Before(end) {
			return nil
		}
		if window < len(mbd3RecoveryPauses) {
			log.Printf("NET stage=MBD3 code=RECOVERY_PAUSE seconds=%d", int(mbd3RecoveryPauses[window]/time.Second))
			if !waitMBD3Retry(ctx, inner, min(mbd3RecoveryPauses[window], time.Until(end))) {
				return nil
			}
		}
	}
	return nil
}

// Reconnect has no manual/automatic argument: one owner, one activation path.
func reconnectMBD3(ctx context.Context, inner *tunnel, b *aptcpbridge.Bridge, c *aptcp.Client, factory mbd3CarrierFactory, root string, key [32]byte, current, prepared *tunnel, paths *mbd3PathManager) *tunnel {
	end := mbd3WallNow().Add(mbd3RecoveryDuration)
	log.Print("NET stage=MBD3 code=CARRIER_LOST")
	if paths != nil {
		paths.previous = current.mbd3Path
		if prepared == nil && current.mbd3Path == "QUIC" {
			paths.freshQUIC = current.mbd3Generation
			paths.syncBurst(mbd3Descriptor{}, "QUIC", mbd3WallNow())
			paths.quicFailed(mbd3WallNow())
		}
	}
	inner.setMBD3UDPCarrier(nil)
	b.SetCarrier(nil)
	retireMBD3Carrier(current)
	if prepared == nil {
		prepared = paths.takeStandby(ctx, current)
	}
	// Never retain a generation across activation of another carrier.
	paths.dropStandby()
	return recoverMBD3(ctx, inner, b, c, factory, root, key, prepared, end)
}

// Only this worker owns the current carrier. The logical mux and APTCP
// socket are not restarted when an authenticated Noise session is lost.
func superviseMBD3(inner, first *tunnel, b *aptcpbridge.Bridge, c *aptcp.Client, factory mbd3CarrierFactory, finished chan struct{}, paths *mbd3PathManager) {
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
		inner.setMBD3UDPCarrier(nil)
		_ = c.Close()
		b.Close()
		paths.dropStandby()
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
		failed := inner.probeHealth(healthTimeout, current.done, current.mbd3Path == "QUIC") != nil
		if !failed {
			inner.recoveryWake.Store(false)
			if paths != nil {
				paths.freshQUIC = 0
				paths.retryOtherThan = ""
			}
			if current.mbd3Path != "" {
				log.Printf("NET stage=MBD3 code=PATH_VERIFIED path=%s generation=%d", current.mbd3Path, current.mbd3Generation)
			}
			log.Print("NET stage=MBOX_HEALTH code=OK")
			inner.logStats()
			if !inner.forceReconnect.Load() {
				paths.warmStandby(ctx, current, root, key)
			}
			var tick <-chan time.Time
			var timer *time.Timer
			if paths.activeMaintenance() {
				interval := healthIdleInterval
				if paths != nil {
					interval = 20 * time.Second
				}
				if inner.activeStreams() > 0 {
					interval = 10 * time.Second
				}
				timer = time.NewTimer(paths.probeDelay(mbd3WallNow(), jitterDuration(interval, 10)))
				tick = timer.C
			}
			select {
			case <-ctx.Done():
			case <-current.done:
				failed = true
			case <-inner.healthWake:
			case <-tick:
			}
			if timer != nil {
				timer.Stop()
			}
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
		// The trigger is telemetry only; both enter the same reconnect below.
		if inner.forceReconnect.Swap(false) {
			log.Print("NET stage=MBD3 code=MANUAL_RECONNECT")
			failed = true
		} else if failed {
			log.Print("NET stage=MBD3 code=AUTO_RECONNECT")
		}
		if inner.probePaths.Swap(false) && paths != nil {
			if failed {
				log.Print("NET stage=MBD3 code=PATH_PROBE_UNAVAILABLE")
			} else {
				paths.measurePaths(ctx)
			}
		}
		var prepared *tunnel
		if !failed && paths != nil && paths.shouldReplace(ctx, current) {
			next := paths.takeStandby(ctx, current)
			var err error
			if next == nil {
				attempt, cancel := context.WithTimeout(ctx, 10*time.Second)
				next, err = factory(attempt, root, key)
				cancel()
			}
			if err == nil && next != nil && ctx.Err() == nil && (next.mbd3Path != current.mbd3Path || next.mbd3Endpoint != current.mbd3Endpoint || next.mbd3Generation != current.mbd3Generation) {
				log.Print("NET stage=MBD3 code=PLANNED_SWITCH")
				prepared = next
				failed = true
			} else if next != nil {
				retireMBD3Carrier(next)
			}
		}
		if !failed {
			continue
		}
		current = reconnectMBD3(ctx, inner, b, c, factory, root, key, current, prepared, paths)
		// Coalesce additional requests made while the single owner was recovering.
		inner.forceReconnect.Store(false)
		if current == nil {
			if ctx.Err() == nil {
				log.Print("NET stage=MBD3 code=RECOVERY_EXHAUSTED")
				inner.fail(coreFailure{"HEALTH", errors.New("MBD3 recovery exhausted")})
			}
			return
		}
	}
}
