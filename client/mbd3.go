package main

import (
	"context"
	"errors"
	"fmt"
	"log"
	"net"
	"sync"
	"time"

	aptcp "github.com/Doctorgth/ptcp_go"
	"github.com/RegSirius06/mbox/common/aptcpbridge"
	"github.com/RegSirius06/mbox/common/mbd3"
)

var clientProtocol = "MBD2"
var clientAPTCPBuffer = mbd3.DefaultBuffer

// MBD3 uses one APTCP logical byte stream carrying the existing logical MBox
// mux. The existing Noise HTTP mux transports one raw physical APTCP stream.
// This integration stage intentionally keeps the outer Noise carrier fixed;
// replacing it without losing logical TCP is the subsequent #51 work.
func newConfiguredTunnel() (*tunnel, error) {
	if clientProtocol == "MBD3" {
		log.SetOutput(mbd3.SafeLogWriter(log.Writer()))
	}
	outer, err := newTunnel()
	if err != nil {
		return nil, err
	}
	if clientProtocol != "MBD3" {
		return outer, nil
	}
	inner, err := newMBD3Tunnel(outer)
	if err != nil {
		outer.closeRemote()
		outer.fail(err)
		return nil, err
	}
	return inner, nil
}
func newMBD3Tunnel(outer *tunnel) (*tunnel, error) {
	b, err := aptcpbridge.New()
	if err != nil {
		return nil, err
	}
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
		// Only the bridge can request a raw MBD3 stream; the application-facing
		// listener always goes through the SOCKS guard on the logical mux.
		go outer.handleLocalStream(mbd3.Guard(z), true)
		return a, nil
	})
	c, err := aptcp.NewClient("127.0.0.1", b.Port(), mbd3.SessionTimeout, nil)
	if err != nil {
		b.Close()
		return nil, err
	}
	c.SetBufferSizeLimit(clientAPTCPBuffer)
	ctx, cancel := context.WithTimeout(context.Background(), 15*time.Second)
	defer cancel()
	stop := context.AfterFunc(ctx, func() { _ = c.Close() })
	if err = c.ConnectContext(ctx); err == nil {
		err = mbd3.Bind(c, outer.crypto.controlKey, c.SessionID(), true)
	}
	if !stop() && err == nil {
		err = context.DeadlineExceeded
	}
	if err != nil {
		_ = c.Close()
		b.Close()
		return nil, fmt.Errorf("MBD3 local binding: %w", err)
	}
	inner := newTunnelState()
	inner.sid = outer.sid
	inner.mbd3Logical = true
	inner.healthWake = make(chan struct{}, 1)
	var once sync.Once
	cleanup := func() {
		once.Do(func() { _ = c.Close(); b.Close(); outer.closeRemote(); outer.fail(errors.New("MBD3 stopped")) })
	}
	inner.mbd3Close = cleanup
	go func() {
		select {
		case err := <-outer.fatalErr:
			inner.fail(err)
		case <-inner.done:
		}
		cleanup()
		inner.streamsMu.Lock()
		ids := make([]uint32, 0, len(inner.streams))
		for id := range inner.streams {
			ids = append(ids, id)
		}
		inner.streamsMu.Unlock()
		for _, id := range ids {
			inner.closeLocal(id, false)
		}
	}()
	go func() {
		for {
			select {
			case <-inner.done:
				return
			case <-inner.wake:
			}
			for {
				p := inner.takeUpload(camouflage.UpMaxBytes)
				if len(p) == 0 {
					break
				}
				if err := mbd3.Write(c, p); err != nil {
					inner.fail(coreFailure{"UP_UNAVAILABLE", errors.New("MBD3 write stopped")})
					return
				}
			}
		}
	}()
	go func() {
		for {
			p, err := mbd3.ReadMuxFrame(c)
			if err == nil {
				err = inner.handleFrames(p)
			}
			if err != nil {
				inner.fail(coreFailure{"DOWN_UNAVAILABLE", errors.New("MBD3 read stopped")})
				return
			}
		}
	}()
	log.Print("NET stage=MBD3 code=APTCP_BOUND")
	go inner.healthLoop()
	return inner, nil
}
