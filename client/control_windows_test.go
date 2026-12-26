package main

import "testing"

func TestWindowsNoImplicitSOCKS(t *testing.T) {
	if ln, err := listenLocalSOCKS("127.0.0.1:0"); ln != nil || err == nil {
		t.Fatal("unexpected Windows SOCKS listener")
	}
}
