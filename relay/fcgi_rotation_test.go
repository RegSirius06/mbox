package main

import (
	"net/http"
	"net/http/httptest"
	"sync/atomic"
	"testing"
	"time"
)

func TestFCGIRotateIdleWithoutDroppingActiveRequest(t *testing.T) {
	var closed atomic.Int32
	started := make(chan struct{})
	resume := make(chan struct{})
	ended := make(chan struct{})
	r := &fcgiIdleRetirement{closeListener: func() { closed.Add(1) }}
	handler := r.wrap(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		close(started)
		<-resume
		w.WriteHeader(http.StatusNoContent)
	}))
	go func() {
		defer close(ended)
		handler.ServeHTTP(httptest.NewRecorder(), httptest.NewRequest("GET", "/ok", nil))
	}()
	<-started
	r.request()
	r.request()
	if closed.Load() != 0 {
		t.Fatal("closed while a request was running")
	}
	close(resume)
	select {
	case <-ended:
	case <-time.After(2 * time.Second):
		t.Fatal("inflight request did not finish")
	}
	if closed.Load() != 1 {
		t.Fatalf("close count: %d", closed.Load())
	}
	recorder := httptest.NewRecorder()
	handler.ServeHTTP(recorder, httptest.NewRequest("GET", "/late", nil))
	if recorder.Code != http.StatusServiceUnavailable {
		t.Fatalf("late status %d", recorder.Code)
	}
}

func TestFCGIRotateImmediatelyWhenIdle(t *testing.T) {
	var closed atomic.Int32
	r := &fcgiIdleRetirement{closeListener: func() { closed.Add(1) }}
	r.request()
	r.request()
	if !r.isRetired() || closed.Load() != 1 {
		t.Fatal("idle retirement not idempotent")
	}
}
