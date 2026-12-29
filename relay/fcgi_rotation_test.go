package main

import (
	"bytes"
	"net"
	"net/http"
	"net/http/httptest"
	"sync/atomic"
	"testing"
	"time"
)

func TestIdleRetirementWaitsForFastCGIEndRequest(t *testing.T) {
	l := &guardTestListener{make(chan net.Conn), make(chan struct{})}
	retire := &fcgiIdleRetirement{closeListener: func() { _ = l.Close() }}
	done := make(chan struct{})
	go func() {
		defer close(done)
		if err := retire.serve(l, http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
			retire.request()
			w.WriteHeader(http.StatusNoContent)
		})); err != nil {
			t.Error(err)
		}
	}()
	c := guardDial(t, l)
	guardRequest(t, c, "GET", "0", true)
	guardAwait(t, l.done)
	// net.Pipe has no buffer. The stdlib cannot finish its FastCGI records
	// until the peer starts reading, even though ServeHTTP already returned.
	select {
	case <-done:
		t.Fatal("worker exited before the final response was read")
	case <-time.After(50 * time.Millisecond):
	}
	if got := guardResponse(t, c); !bytes.Contains(got, []byte("Status: 204")) {
		t.Fatalf("incomplete response: %q", got)
	}
	guardAwait(t, done)
}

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
