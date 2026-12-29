package main

import (
	"bytes"
	"context"
	flowctl "github.com/RegSirius06/mbox/common/flowctl"
	"github.com/RegSirius06/mbox/common/udpwire"
	"log"
	"net"
	"net/netip"
	"net/url"
	"strings"
	"testing"
)

func TestLocalUDPCongestionDoesNotKillReliableDelivery(t *testing.T) {
	tun := newQueueTestTunnel()
	tun.udpFlows = make(map[uint32]*localUDPFlow)
	a, b := net.Pipe()
	defer a.Close()
	defer b.Close()
	flow := &localUDPFlow{conn: a, writeQ: flowctl.NewByteQueue(1), ready: make(chan struct{})}
	flow.readyOK.Store(true)
	tun.udpFlows[1] = flow
	payload, err := udpwire.Marshal(udpwire.Datagram{FlowID: 1, Peer: netip.MustParseAddrPort("1.1.1.1:53"), Data: []byte("dns")})
	if err != nil {
		t.Fatal(err)
	}
	st := &localStream{writeQ: flowctl.NewByteQueue(1024)}
	if err := st.grantPeerAllowance(5); err != nil {
		t.Fatal(err)
	}
	tun.streams[2] = st
	batch := append(frame(1, frameUDPData, payload), frame(2, frameData, []byte("hello"))...)
	if err := tun.handleFrames(batch); err != nil {
		t.Fatal(err)
	}
	got, ok := st.writeQ.Pop(tun.done)
	if !ok || string(got) != "hello" {
		t.Fatal("TCP frame lost")
	}
	if tun.stats.downUDP.Load() != 0 || tun.stats.downTCP.Load() != 5 {
		t.Fatal("wrong counters")
	}
	if err := tun.queue(2, frameData, []byte("abc")); err != nil {
		t.Fatal(err)
	}
	if tun.stats.upTCP.Load() != 3 {
		t.Fatal("wrong TX count")
	}
}

func TestHTTPDiagnosticsExcludeLocalCancellation(t *testing.T) {
	var out bytes.Buffer
	defer log.SetOutput(log.Writer())
	log.SetOutput(&out)
	logHTTPFailure("UP", 0, &url.Error{Op: "POST", Err: context.Canceled})
	if out.Len() != 0 {
		t.Fatal("local cancellation counted as I/O failure")
	}
	logHTTPFailure("DOWN", 0, context.DeadlineExceeded)
	logHTTPFailure("OPEN", 503, nil)
	if !strings.Contains(out.String(), "FAIL_DOWN_TIMEOUT") || !strings.Contains(out.String(), "FAIL_OPEN_503") {
		t.Fatal("actual failures were hidden")
	}
}
