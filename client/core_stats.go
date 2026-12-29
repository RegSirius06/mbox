package main

import (
	"context"
	"errors"
	"log"
	"net"
	"sync/atomic"
)

// Local payload accounting, not IP packet counts or guaranteed delivery.
// UP TCP is admitted to the reliable queue, UP UDP is read from HEV, DOWN
// is authenticated data admitted to a local queue. Retransmitted HTTP records
// are not counted again. No additional timer or network request is needed.
type coreStats struct {
	upTCP, downTCP           atomic.Uint64
	upUDP, downUDP           atomic.Uint64
	upUDPBytes, downUDPBytes atomic.Uint64
}

func (t *tunnel) logStats() {
	t.streamsMu.Lock()
	tcp, udp := len(t.streams), len(t.udpFlows)
	t.streamsMu.Unlock()
	log.Printf("NET stage=STATS code=CORE_STATS tcp_up=%d tcp_down=%d udp_up=%d udp_down=%d udp_up_bytes=%d udp_down_bytes=%d tcp_flows=%d udp_flows=%d",
		t.stats.upTCP.Load(), t.stats.downTCP.Load(), t.stats.upUDP.Load(), t.stats.downUDP.Load(),
		t.stats.upUDPBytes.Load(), t.stats.downUDPBytes.Load(), tcp, udp)
}

// Only fixed categories and numeric status codes reach the Android journal.
// A 404 may be a frontend response, not proof of Origin session expiry.
func logHTTPFailure(stage string, status int, err error) {
	if errors.Is(err, context.Canceled) {
		return // local carrier retirement is not an upstream I/O failure
	}
	if err == nil && status >= 100 && status <= 599 {
		log.Printf("NET stage=HTTP code=FAIL_%s_%d", stage, status)
		return
	}
	var nerr net.Error
	if errors.As(err, &nerr) && nerr.Timeout() {
		log.Printf("NET stage=HTTP code=FAIL_%s_TIMEOUT", stage)
	} else {
		log.Printf("NET stage=HTTP code=FAIL_%s_IO", stage)
	}
}
