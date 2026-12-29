package main

import (
	"errors"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"

	aptcp "github.com/Doctorgth/ptcp_go"
	"github.com/RegSirius06/mbox/common/aptcpbridge"
	"github.com/RegSirius06/mbox/common/controlmeta"
)

func TestStopClosesActiveCarrierBeforeStandby(t *testing.T) {
	oldBase, oldCamo := base, camouflage
	defer func() { base, camouflage = oldBase, oldCamo }()
	camouflage.ClosePath = "/close/"
	calls := make(chan string, 2)
	current, standby := newTunnelState(), newTunnelState()
	current.sid, standby.sid = "primary", "reserve"
	current.crypto, standby.crypto = &cryptoState{}, &cryptoState{}
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		purpose := "CLOSE"
		if r.URL.Path == "/close/reserve" {
			purpose = "DETACH"
		}
		if !controlmeta.Verify([32]byte{}, r.Method, purpose, 0, 0, "", r.URL.Query().Get("cmac")) {
			t.Error("incorrect shutdown purpose")
		}
		calls <- r.URL.Path
		w.WriteHeader(http.StatusNoContent)
	}))
	defer server.Close()
	base, current.http, standby.http = server.URL, server.Client(), server.Client()
	b, err := aptcpbridge.New()
	if err != nil {
		t.Fatal(err)
	}
	c, err := aptcp.NewClientWithDial(b.DialContext, time.Minute)
	if err != nil {
		b.Close()
		t.Fatal(err)
	}
	inner := newTunnelState()
	inner.fail(errors.New("stop"))
	superviseMBD3(inner, current, b, c, nil, make(chan struct{}), &mbd3PathManager{standby: standby})
	if len(calls) != 2 || <-calls != "/close/primary" || <-calls != "/close/reserve" {
		t.Fatal("active CLOSE lost priority over standby DETACH")
	}
}
