package main

import (
	"context"
	"errors"
	"log"
	"net"
	"net/http"
	"os"
	"sync/atomic"
	"time"
)

// Counters are per FastCGI worker, never per subscriber/IP/URL. They provide
// a bounded, low-overhead view of Apache<->worker versus worker<->Origin faults.
// Nothing here retains request content or creates an idle background ticker.
type fcgiWorkerMetrics struct {
	started          time.Time
	lastReport       atomic.Int64
	active           atomic.Int64
	served           atomic.Uint64
	status2xx        atomic.Uint64
	status4xx        atomic.Uint64
	status5xx        atomic.Uint64
	statusOther      atomic.Uint64
	slowRequests     atomic.Uint64
	upstreamTimeout  atomic.Uint64
	upstreamCanceled atomic.Uint64
	upstreamNetwork  atomic.Uint64
	upstreamOther    atomic.Uint64
}

func newFCGIWorkerMetrics(now time.Time) *fcgiWorkerMetrics {
	m := &fcgiWorkerMetrics{started: now}
	m.lastReport.Store(now.Unix())
	return m
}

func (m *fcgiWorkerMetrics) wrap(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		m.active.Add(1)
		started := time.Now()
		response := &fcgiStatusWriter{ResponseWriter: w}
		defer func() {
			m.active.Add(-1)
			m.served.Add(1)
			status := response.status
			if status == 0 {
				status = http.StatusOK
			}
			switch {
			case status >= 200 && status < 300:
				m.status2xx.Add(1)
			case status >= 400 && status < 500:
				m.status4xx.Add(1)
			case status >= 500 && status < 600:
				m.status5xx.Add(1)
			default:
				m.statusOther.Add(1)
			}
			if time.Since(started) >= 5*time.Second {
				m.slowRequests.Add(1)
			}
			m.maybeReport(time.Now())
		}()
		next.ServeHTTP(response, r)
	})
}

// Preserve FastCGI Flush used by ReverseProxy's streaming responses.
// Unwrap permits ResponseController and other standard interfaces to reach
// the original ResponseWriter without special-case hooks.
type fcgiStatusWriter struct {
	http.ResponseWriter
	status int
}

func (w *fcgiStatusWriter) WriteHeader(status int) {
	if w.status != 0 {
		return
	}
	w.status = status
	w.ResponseWriter.WriteHeader(status)
}
func (w *fcgiStatusWriter) Write(p []byte) (int, error) {
	if w.status == 0 {
		w.WriteHeader(http.StatusOK)
	}
	return w.ResponseWriter.Write(p)
}
func (w *fcgiStatusWriter) Flush() {
	if f, ok := w.ResponseWriter.(http.Flusher); ok {
		f.Flush()
	}
}
func (w *fcgiStatusWriter) Unwrap() http.ResponseWriter { return w.ResponseWriter }

func (m *fcgiWorkerMetrics) maybeReport(now time.Time) {
	at := now.Unix()
	previous := m.lastReport.Load()
	if at-previous < 60 || !m.lastReport.CompareAndSwap(previous, at) {
		return
	}
	log.Printf("FCGI_WORKER_METRICS pid=%d uptime_sec=%d requests=%d active=%d status2xx=%d status4xx=%d status5xx=%d other=%d slow5s=%d origin_timeout=%d origin_cancel=%d origin_network=%d origin_other=%d",
		os.Getpid(), int64(now.Sub(m.started).Seconds()), m.served.Load(), m.active.Load(),
		m.status2xx.Load(), m.status4xx.Load(), m.status5xx.Load(), m.statusOther.Load(), m.slowRequests.Load(),
		m.upstreamTimeout.Load(), m.upstreamCanceled.Load(), m.upstreamNetwork.Load(), m.upstreamOther.Load())
}

func (m *fcgiWorkerMetrics) upstreamFailure(err error) string {
	var nerr net.Error
	switch {
	case errors.Is(err, context.Canceled):
		m.upstreamCanceled.Add(1)
		return "canceled"
	case errors.Is(err, context.DeadlineExceeded), errors.As(err, &nerr) && nerr.Timeout():
		m.upstreamTimeout.Add(1)
		return "timeout"
	case errors.As(err, &nerr):
		m.upstreamNetwork.Add(1)
		return "network"
	default:
		m.upstreamOther.Add(1)
		return "other"
	}
}
