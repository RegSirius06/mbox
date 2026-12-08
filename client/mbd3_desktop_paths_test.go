//go:build linux && !android

package main

import "testing"

func TestDesktopDirectHTTPSCandidateOptIn(t *testing.T) {
	previous := base
	base = "https://example.invalid"
	t.Cleanup(func() { base = previous })
	for _, key := range []string{"MBOX_HTTP_BRIDGE_ADDR", "MBOX_QUIC_UNIX", "MBOX_CONNECT_ADDRS", "MBOX_CONNECT_IP"} {
		t.Setenv(key, "")
	}
	d := mbd3Descriptor{Generation: 1, HTTPSGeneration: 1, HTTPS: "direct"}
	t.Setenv("MBOX_DESKTOP_DIRECT_HTTPS", "")
	if _, err := d.candidates(); err == nil {
		t.Fatal("direct HTTPS accepted without explicit opt-in")
	}
	t.Setenv("MBOX_DESKTOP_DIRECT_HTTPS", "1")
	cs, err := d.candidates()
	if err != nil || len(cs) != 1 || cs[0].path != "HTTPS" || cs[0].endpoint != "direct" {
		t.Fatalf("unexpected direct candidates: %v %v", cs, err)
	}
	cs[0].http.CloseIdleConnections()
	t.Setenv("MBOX_HTTP_BRIDGE_ADDR", "127.0.0.1:12345")
	if _, err := d.candidates(); err == nil {
		t.Fatal("Android bridge accepted as desktop direct HTTPS")
	}
}
