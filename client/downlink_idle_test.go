package main

import (
	"testing"
	"time"
)

func TestWaitForDownWakeDoesNotPollOnTimer(t *testing.T) {
	tunnel := &tunnel{done: make(chan struct{}), downWake: make(chan struct{}, 1)}
	result := make(chan bool, 1)
	go func() { result <- tunnel.waitForDownWake() }()
	select {
	case <-result:
		t.Fatal("idle wake returned without event")
	case <-time.After(30 * time.Millisecond):
	}
	tunnel.downWake <- struct{}{}
	select {
	case awake := <-result:
		if !awake {
			t.Fatal("downWake must wake downloader")
		}
	case <-time.After(time.Second):
		t.Fatal("downWake was not observed")
	}
}

func TestWaitForDownWakeStopsWithTunnel(t *testing.T) {
	tunnel := &tunnel{done: make(chan struct{}), downWake: make(chan struct{}, 1)}
	result := make(chan bool, 1)
	go func() { result <- tunnel.waitForDownWake() }()
	close(tunnel.done)
	select {
	case awake := <-result:
		if awake {
			t.Fatal("stop must cancel idle wait")
		}
	case <-time.After(time.Second):
		t.Fatal("idle wait leaked after shutdown")
	}
}
