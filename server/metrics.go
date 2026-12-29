package main

import (
	"encoding/json"
	"net/http"
	"os"
	"runtime"
	"sync/atomic"
	"time"
)

type serverMetricsCounters struct {
	downBudgetWaits        atomic.Uint64
	nonceCapacityRejects   atomic.Uint64
	reducedBufferOpens     atomic.Uint64
	queueBudgetRejects     atomic.Uint64
	httpRequests           atomic.Uint64
	http5xx                atomic.Uint64
	httpLatencyNanos       atomic.Uint64
	authFailures           atomic.Uint64
	handshakeRateLimit     atomic.Uint64
	originAuthFailures     atomic.Uint64
	originAdmissionRejects atomic.Uint64
	openBusy               atomic.Uint64
	openBufferRejects      atomic.Uint64
	openPendingRejects     atomic.Uint64
	openCarrierRejects     atomic.Uint64
	openCanceled           atomic.Uint64
	probeAccepted          atomic.Uint64
	openPolicyDenied       atomic.Uint64
	openRouteDenied        atomic.Uint64
	resumeDenied           atomic.Uint64
	openAccepted           atomic.Uint64
	sessionRejects         atomic.Uint64
}

var metricsCounters serverMetricsCounters

type statusCapturingWriter struct {
	http.ResponseWriter
	status int
}

func (w *statusCapturingWriter) WriteHeader(status int) {
	if w.status == 0 {
		w.status = status
	}
	w.ResponseWriter.WriteHeader(status)
}

func (w *statusCapturingWriter) Write(p []byte) (int, error) {
	if w.status == 0 {
		w.status = http.StatusOK
	}
	return w.ResponseWriter.Write(p)
}

// metricsMiddleware deliberately records only aggregate, bounded-cardinality
// values. Security invariant: observability must not introduce a new store of
// client handles, session identifiers, destination hosts, or other user data.
func metricsMiddleware(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		start := time.Now()
		cw := &statusCapturingWriter{ResponseWriter: w}
		next.ServeHTTP(cw, r)
		metricsCounters.httpRequests.Add(1)
		metricsCounters.httpLatencyNanos.Add(uint64(time.Since(start)))
		if cw.status >= 500 {
			metricsCounters.http5xx.Add(1)
		}
	})
}

type safeMetricsSnapshot struct {
	DownBudgetWaits        uint64    `json:"down_budget_waits"`
	NonceCapacityRejects   uint64    `json:"origin_nonce_capacity_rejects"`
	ReducedBufferOpens     uint64    `json:"reduced_buffer_opens"`
	QueueBudgetRejects     uint64    `json:"queue_budget_rejects"`
	ReservedBytes          int64     `json:"aptcp_reserved_bytes"`
	QueueLimitBytes        int       `json:"queue_limit_bytes"`
	GeneratedAt            time.Time `json:"generated_at"`
	ActiveSessions         int       `json:"active_sessions"`
	LogicalOrigins         int       `json:"logical_origins"`
	DetachedOrigins        int       `json:"detached_origins"`
	ActiveStreams          int64     `json:"active_streams"`
	QueuedBytes            int64     `json:"queued_bytes"`
	ReplayBytes            int64     `json:"replay_bytes"`
	SessionRateEntries     int       `json:"session_rate_entries"`
	OriginReplayEntries    int       `json:"origin_replay_entries"`
	Goroutines             int       `json:"goroutines"`
	HeapAllocBytes         uint64    `json:"heap_alloc_bytes"`
	OpenFDs                int       `json:"open_fds"`
	HTTPRequests           uint64    `json:"http_requests"`
	HTTP5xx                uint64    `json:"http_5xx"`
	HTTPLatencyNanosTotal  uint64    `json:"http_latency_nanos_total"`
	AuthFailures           uint64    `json:"auth_failures"`
	HandshakeRateLimited   uint64    `json:"handshake_rate_limited"`
	OriginAuthFailures     uint64    `json:"origin_auth_failures"`
	OriginAdmissionRejects uint64    `json:"origin_admission_rejects"`
	OpenBusy               uint64    `json:"open_busy"`
	OpenBufferRejects      uint64    `json:"open_buffer_rejects"`
	OpenPendingRejects     uint64    `json:"open_pending_rejects"`
	OpenCarrierRejects     uint64    `json:"open_carrier_rejects"`
	OpenCanceled           uint64    `json:"open_canceled"`
	ProbeAccepted          uint64    `json:"probe_accepted"`
	OpenPolicyDenied       uint64    `json:"open_policy_denied"`
	OpenRouteDenied        uint64    `json:"open_route_denied"`
	ResumeDenied           uint64    `json:"resume_denied"`
	OpenAccepted           uint64    `json:"open_accepted"`
	SessionAdmissionReject uint64    `json:"session_admission_rejects"`
}

func collectSafeMetrics() safeMetricsSnapshot {
	var mem runtime.MemStats
	runtime.ReadMemStats(&mem)
	s := safeMetricsSnapshot{
		DownBudgetWaits:        metricsCounters.downBudgetWaits.Load(),
		NonceCapacityRejects:   metricsCounters.nonceCapacityRejects.Load(),
		ReducedBufferOpens:     metricsCounters.reducedBufferOpens.Load(),
		QueueBudgetRejects:     metricsCounters.queueBudgetRejects.Load(),
		ReservedBytes:          mbd3ReservedBytes.Load(),
		QueueLimitBytes:        runtimeLimits.GlobalQueuedBytes,
		GeneratedAt:            time.Now().UTC(),
		ActiveStreams:          totalStreams.Load(),
		QueuedBytes:            globalQueuedBytes.Load(),
		Goroutines:             runtime.NumGoroutine(),
		HeapAllocBytes:         mem.HeapAlloc,
		OpenFDs:                openFDCount(),
		HTTPRequests:           metricsCounters.httpRequests.Load(),
		HTTP5xx:                metricsCounters.http5xx.Load(),
		HTTPLatencyNanosTotal:  metricsCounters.httpLatencyNanos.Load(),
		AuthFailures:           metricsCounters.authFailures.Load(),
		HandshakeRateLimited:   metricsCounters.handshakeRateLimit.Load(),
		OriginAuthFailures:     metricsCounters.originAuthFailures.Load(),
		OriginAdmissionRejects: metricsCounters.originAdmissionRejects.Load(),
		OpenBusy:               metricsCounters.openBusy.Load(),
		OpenBufferRejects:      metricsCounters.openBufferRejects.Load(),
		OpenPendingRejects:     metricsCounters.openPendingRejects.Load(),
		OpenCarrierRejects:     metricsCounters.openCarrierRejects.Load(),
		OpenCanceled:           metricsCounters.openCanceled.Load(),
		ProbeAccepted:          metricsCounters.probeAccepted.Load(),
		OpenPolicyDenied:       metricsCounters.openPolicyDenied.Load(),
		OpenRouteDenied:        metricsCounters.openRouteDenied.Load(),
		ResumeDenied:           metricsCounters.resumeDenied.Load(),
		OpenAccepted:           metricsCounters.openAccepted.Load(),
		SessionAdmissionReject: metricsCounters.sessionRejects.Load(),
	}
	sessionsMu.Lock()
	s.ActiveSessions = len(sessions)
	s.LogicalOrigins = len(mbd3Origins)
	for _, m := range mbd3Origins {
		if !m.detachedAt.IsZero() {
			s.DetachedOrigins++
		}
	}
	s.SessionRateEntries = len(sessionOpenRates)
	for _, sess := range sessions {
		sess.mu.Lock()
		s.ReplayBytes += int64(sess.downReplayBytes)
		sess.mu.Unlock()
	}
	sessionsMu.Unlock()
	originNonceMu.Lock()
	s.OriginReplayEntries = len(originNonces)
	originNonceMu.Unlock()
	return s
}

func openFDCount() int {
	entries, err := os.ReadDir("/proc/self/fd")
	if err != nil {
		return -1
	}
	return len(entries)
}

func handleMetrics(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet {
		w.WriteHeader(http.StatusMethodNotAllowed)
		return
	}
	w.Header().Set("Cache-Control", "no-store")
	w.Header().Set("Content-Type", "application/json")
	_ = json.NewEncoder(w).Encode(collectSafeMetrics())
}
