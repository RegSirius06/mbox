package main

import (
	"context"
	"errors"
	"fmt"
	"github.com/RegSirius06/mbox/common/noise"
	mboxwire "github.com/RegSirius06/mbox/common/wire"
	"log"
	"os"
	"runtime"
	"time"

	aptcp "github.com/Doctorgth/ptcp_go"
	"github.com/RegSirius06/mbox/common/aptcpbridge"
	"github.com/RegSirius06/mbox/common/mbd3"
)

var clientAPTCPBuffer = mbd3.DefaultBuffer

// Cache only the credentials required for future Noise OPENs in this process.
// Android deletes its runtime plaintext files after startup; reconnect must
// not read those files or persist keys elsewhere.
func newConfiguredTunnel() (*tunnel, error) {
	log.SetOutput(mbd3.SafeLogWriter(log.Writer()))
	psk, err := mboxwire.ReadHex32(pskFile)
	if err != nil {
		return nil, err
	}
	pub, err := mboxwire.ReadHex32(serverPubFile)
	if err != nil {
		return nil, err
	}
	var paths *mbd3PathManager
	if file := os.Getenv("MBOX_MBD3_CARRIERS"); file != "" {
		paths = &mbd3PathManager{file: file, psk: psk, pub: pub}
	}
	if runtime.GOOS == "android" && paths == nil {
		return nil, errors.New("Android MBD3 requires protected carrier descriptor")
	}
	factory := func(ctx context.Context, root string, key [32]byte) (*tunnel, error) {
		build := func() ([]byte, *noise.Handshake, error) {
			return buildOpenRequestWithKeys(deviceID, psk, pub, root, key, false)
		}
		if paths == nil {
			return openTunnel(ctx, build)
		}
		candidate, err := paths.choose(ctx)
		if err != nil {
			return nil, err
		}
		// A successful preflight is not a successful OPEN/RESUME.
		paths.retryOtherThan = candidate.path
		t, err := openTunnelHTTP(ctx, build, candidate.http)
		stage := "OPEN"
		if root != "" {
			stage = "RESUME"
		}
		if err != nil {
			log.Printf("NET stage=MBD3 code=%s_FAILED_%s", stage, candidate.path)
			candidate.http.CloseIdleConnections()
			var status openHTTPStatusError
			if root != "" && errors.As(err, &status) && (status == 404 || status == 410) {
				// choose() already completed a fresh authenticated preflight.
				// Repeated rejection exhausts a *local* resume budget; never
				// interpret a relay's HTTP code as authenticated session loss.
				return nil, errMBD3ResumeRejected
			}
			return nil, err
		}
		log.Printf("NET stage=MBD3 code=%s_OK_%s", stage, candidate.path)
		t.mbd3Path, t.mbd3Generation, t.mbd3Endpoint = candidate.path, candidate.generation, candidate.endpoint
		return t, nil
	}
	ctx, cancel := context.WithTimeout(context.Background(), 15*time.Second)
	outer, err := factory(ctx, "", [32]byte{})
	cancel()
	if err != nil {
		return nil, err
	}
	inner, err := newMBD3Tunnel(outer, factory, paths)
	if err != nil {
		outer.closeRemote()
		outer.fail(err)
		return nil, err
	}
	return inner, nil
}

func newMBD3Tunnel(outer *tunnel, factory mbd3CarrierFactory, paths *mbd3PathManager) (*tunnel, error) {
	b, err := aptcpbridge.New()
	if err != nil {
		return nil, err
	}
	installMBD3Carrier(b, outer)

	c, err := aptcp.NewClientWithDial(b.DialContext, mbd3.SessionTimeout)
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
	inner.setMBD3UDPCarrier(outer)
	inner.healthWake = make(chan struct{}, 1)
	finished := make(chan struct{})
	inner.mbd3Close = func() { inner.fail(errors.New("MBD3 stopped")); <-finished }
	go superviseMBD3(inner, outer, b, c, factory, finished, paths)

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
	return inner, nil
}
