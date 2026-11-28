package main

import (
	"context"
	"errors"
	"net"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"
)

func TestFCGIWorkerMetricsCountResponsesWithoutRecordingURLs(t *testing.T) {
	m := newFCGIWorkerMetrics(time.Now())
	h := m.wrap(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		switch r.URL.Path {
		case "/ok":
			_, _ = w.Write([]byte("ok")) // implicit 200
		case "/busy":
			w.WriteHeader(http.StatusServiceUnavailable)
		case "/deny":
			http.NotFound(w, r)
		}
	}))
	for _, path := range []string{"/ok", "/busy", "/deny"} {
		rec := httptest.NewRecorder()
		h.ServeHTTP(rec, httptest.NewRequest("GET", "http://internal.invalid"+path, nil))
	}
	if got := m.served.Load(); got != 3 {
		t.Fatalf("served=%d", got)
	}
	if got := m.active.Load(); got != 0 {
		t.Fatalf("active=%d", got)
	}
	if m.status2xx.Load() != 1 || m.status4xx.Load() != 1 || m.status5xx.Load() != 1 {
		t.Fatalf("wrong buckets: 2xx=%d 4xx=%d 5xx=%d", m.status2xx.Load(), m.status4xx.Load(), m.status5xx.Load())
	}
}

func TestFCGIWorkerMetricsPreserveStreamingFlush(t *testing.T) {
	m := newFCGIWorkerMetrics(time.Now())
	h := m.wrap(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		_, _ = w.Write([]byte("stream"))
		f, ok := w.(http.Flusher)
		if !ok {
			t.Error("streaming Flush disappeared")
			return
		}
		f.Flush()
		if _, ok := w.(interface{ Unwrap() http.ResponseWriter }); !ok {
			t.Error("ResponseController cannot reach underlying writer")
		}
	}))
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, httptest.NewRequest("GET", "/stream", nil))
	if !rec.Flushed {
		t.Fatal("underlying FastCGI Flush not called")
	}
}

type fakeRelayNetError struct{}

func (fakeRelayNetError) Error() string   { return "sensitive address must not be logged" }
func (fakeRelayNetError) Timeout() bool   { return true }
func (fakeRelayNetError) Temporary() bool { return true }

var _ net.Error = fakeRelayNetError{}

func TestFCGIUpstreamFailureClassification(t *testing.T) {
	m := newFCGIWorkerMetrics(time.Now())
	for _, tc := range []struct {
		err  error
		kind string
	}{
		{context.Canceled, "canceled"},
		{context.DeadlineExceeded, "timeout"},
		{fakeRelayNetError{}, "timeout"},
		{&net.OpError{Op: "dial", Err: errors.New("network down")}, "network"},
		{errors.New("unknown"), "other"},
	} {
		if got := m.upstreamFailure(tc.err); got != tc.kind {
			t.Fatalf("%T: %s != %s", tc.err, got, tc.kind)
		}
	}
	if m.upstreamCanceled.Load() != 1 || m.upstreamTimeout.Load() != 2 || m.upstreamNetwork.Load() != 1 || m.upstreamOther.Load() != 1 {
		t.Fatal("incorrect failure buckets")
	}
}

func TestFCGIMetricsDoNotReportEveryRequest(t *testing.T) {
	now := time.Now()
	m := newFCGIWorkerMetrics(now)
	m.maybeReport(now.Add(59 * time.Second))
	if got := m.lastReport.Load(); got != now.Unix() {
		t.Fatal("unbounded per-request logging")
	}
}
