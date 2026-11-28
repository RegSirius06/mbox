package main

import (
	"testing"
	"time"
)

func TestPassiveIdleDoesNotSchedulePeriodicHealth(t *testing.T) {
	done := make(chan struct{})
	wake := make(chan struct{})
	finished := make(chan bool, 1)
	go func() { finished <- waitForPassiveIdle(done, wake) }()
	select {
	case <-finished:
		t.Fatal("idle HTTPS must not wake on a timer")
	case <-time.After(50 * time.Millisecond):
	}
	close(done)
	select {
	case ok := <-finished:
		if ok {
			t.Fatal("shutdown must stop idle")
		}
	case <-time.After(time.Second):
		t.Fatal("idle wait did not exit on shutdown")
	}
}

func TestPassiveIdleExplicitWake(t *testing.T) {
	done := make(chan struct{})
	wake := make(chan struct{}, 1)
	wake <- struct{}{}
	if !waitForPassiveIdle(done, wake) {
		t.Fatal("explicit wake lost")
	}
}

func TestPassiveIdleShutdown(t *testing.T) {
	done := make(chan struct{})
	close(done)
	if waitForPassiveIdle(done, make(chan struct{})) {
		t.Fatal("shutdown lost")
	}
}
