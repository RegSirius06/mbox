package main

import (
	"context"
	"fmt"
	"github.com/RegSirius06/mbox/common/noise"
	"log"
	"net/http"
)

type openHTTPStatusError int

func (e openHTTPStatusError) Error() string { return fmt.Sprintf("open HTTP %d", int(e)) }

func newTunnelState() *tunnel {
	return &tunnel{
		udpMode: udpModeFromEnv(),
		streams: make(map[uint32]*localStream), udpFlows: make(map[uint32]*localUDPFlow), upQueues: make(map[uint32][][]byte), upPerStream: make(map[uint32]int), upSpace: make(chan struct{}, 1), wake: make(chan struct{}, 1), downWake: make(chan struct{}, 1), downDeliver: make(chan []byte, 64), done: make(chan struct{}), downPending: make(map[uint64][]byte), nextDown: 1, fatalErr: make(chan error, 1),
	}
}

func newTunnel() (*tunnel, error) {
	return openTunnel(context.Background(), buildOpenRequest)
}
func openTunnel(ctx context.Context, build func() ([]byte, *noise.Handshake, []byte, error)) (*tunnel, error) {
	return openTunnelHTTP(ctx, build, nil)
}

func openTunnelHTTP(ctx context.Context, build func() ([]byte, *noise.Handshake, []byte, error), httpClient *http.Client) (*tunnel, error) {
	t := newTunnelState()
	t.httpCtx, t.httpCancel = context.WithCancel(context.Background())
	opened := false
	defer func() {
		if !opened {
			t.httpCancel()
			if t.http != nil {
				t.http.CloseIdleConnections()
			}
		}
	}()
	var err error
	t.http = httpClient
	if t.http == nil {
		t.http, err = newHTTPClient(base)
	}
	if err != nil {
		return nil, fmt.Errorf("HTTP transport: %w", err)
	}

	openBody, noiseHS, openPSK, err := build()
	if err != nil {
		return nil, err
	}

	data, status, err := t.requestOpenContext(ctx, "POST", base+camouflage.OpenPath, openBody)
	if err != nil {
		logHTTPFailure("OPEN", status, err)
		return nil, err
	}

	if status != http.StatusOK {
		logHTTPFailure("OPEN", status, nil)
		log.Printf("NET stage=MBOX_OPEN code=ERR_HTTP_STATUS status=%d", status)
		return nil, openHTTPStatusError(status)
	}
	log.Printf("NET stage=MBOX_OPEN code=MBOX_OPEN_OK")

	t.crypto, t.sid, err = finishClientHandshake(noiseHS, data, openPSK)
	if err != nil {
		log.Printf("NET stage=NOISE code=ERR_NOISE_AUTH error=%q", safeErr(err))
		return nil, fmt.Errorf("Noise handshake: %w", err)
	}
	log.Printf("NET stage=NOISE code=NOISE_OK")
	log.Printf("NET stage=TUNNEL code=TUNNEL_ESTABLISHED session=%s handshake=Noise_NKpsk0_25519_AESGCM_SHA256 record=v%d", redactedSessionID(t.sid), cryptoRecordVersion)

	t.healthWake = make(chan struct{}, 1)
	go t.downDeliveryLoop()
	go t.uploader()
	go t.downloader()
	if clientProtocol != "MBD3" {
		go t.healthLoop()
	}

	opened = true
	return t, nil
}

func (t *tunnel) fail(err error) {
	if err == nil {
		err = fmt.Errorf("tunnel stopped")
	}
	t.failOnce.Do(func() {
		t.fatalErr <- err
		close(t.done)
		if t.httpCancel != nil {
			t.httpCancel()
		}
		t.stopUDPFlows()
	})
}
