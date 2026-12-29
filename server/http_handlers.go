package main

import (
	"crypto/sha256"
	"errors"
	controlmeta "github.com/RegSirius06/mbox/common/controlmeta"
	mboxwire "github.com/RegSirius06/mbox/common/wire"
	"io"
	"log"
	"net/http"
	"strconv"
	"strings"
	"time"
)

func registerHTTPHandlers(mux *http.ServeMux) {
	mux.HandleFunc(basePath+coverCfg.Path, coverResourceHandler)
	mux.HandleFunc(basePath+"/health", handleReady)
	mux.HandleFunc(basePath+"/health/live", handleLive)
	mux.HandleFunc(basePath+"/health/ready", handleReady)
	mux.HandleFunc(basePath+"/metrics", handleMetrics)
	mux.HandleFunc(basePath+camouflage.OpenPath, handleOpen)
	mux.HandleFunc(basePath+camouflage.UpPath, handleUp)
	mux.HandleFunc(basePath+camouflage.DownPath, handleDown)
	mux.HandleFunc(basePath+camouflage.ClosePath, handleClose)
}

func handleLive(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet {
		w.WriteHeader(http.StatusMethodNotAllowed)
		return
	}
	w.Header().Set("Cache-Control", "no-store")
	w.Header().Set("Content-Type", "text/plain; charset=utf-8")
	w.WriteHeader(http.StatusOK)
	_, _ = w.Write([]byte("ok\n"))
}

func handleReady(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet {
		w.WriteHeader(http.StatusMethodNotAllowed)
		return
	}
	ready := serverReady.Load() && !serverDraining.Load() && len(serverStaticPrivate) == 32 && len(originAuthSecret) == 32
	if runtimeLimits.GlobalQueuedBytes > 0 && globalQueuedBytes.Load() >= int64(runtimeLimits.GlobalQueuedBytes) {
		ready = false
	}
	w.Header().Set("Cache-Control", "no-store")
	w.Header().Set("Content-Type", "text/plain; charset=utf-8")
	if !ready {
		w.WriteHeader(http.StatusServiceUnavailable)
		_, _ = w.Write([]byte("not ready\n"))
		return
	}
	w.WriteHeader(http.StatusOK)
	_, _ = w.Write([]byte("ready\n"))
}

func handleOpen(w http.ResponseWriter, r *http.Request) {
	if serverDraining.Load() {
		w.Header().Set("Retry-After", "2")
		w.WriteHeader(http.StatusServiceUnavailable)
		return
	}
	if r.Method != http.MethodPost {
		camouflageNotFound(w)
		return
	}

	body, err := io.ReadAll(http.MaxBytesReader(w, r.Body, 4096))
	if err != nil {
		camouflageNotFound(w)
		return
	}
	body, err = mboxwire.DecodeHTTPEnvelope(body)
	if err != nil {
		camouflageNotFound(w)
		return
	}

	now := time.Now()
	if preAuthLimiter == nil || !preAuthLimiter.acquire(now) {
		metricsCounters.handshakeRateLimit.Add(1)
		logHandshakeLimit(now)
		camouflageNotFound(w)
		return
	}
	defer preAuthLimiter.release()

	id := randomID()
	cryptoState, noiseReply, err := serverHandshake(body, id)
	if err != nil {
		metricsCounters.authFailures.Add(1)
		logAuthFailure(now)
		camouflageNotFound(w)
		return
	}

	if !subscriptions.allow(cryptoState.clientID, cryptoState.deviceID, 0) {
		metricsCounters.openPolicyDenied.Add(1)
		camouflageNotFound(w)
		return
	}

	// Fail closed on unknown routes: never silently send a selected country
	// through the origin's default egress.
	upstream, err := resolveSessionUpstream(cryptoState.egressID)
	if err != nil {
		metricsCounters.openRouteDenied.Add(1)
		camouflageNotFound(w)
		return
	}
	openReply, err := mboxwire.EncodeHTTPEnvelope(noiseReply)
	if err != nil {
		camouflageNotFound(w)
		return
	}
	if r.Context().Err() != nil {
		metricsCounters.openCanceled.Add(1)
		return
	}
	if cryptoState.probeOnly {
		metricsCounters.probeAccepted.Add(1)
		writeNoiseProbe(w, openReply)
		return
	}
	s := &session{upstreamAddr: upstream, clientID: cryptoState.clientID, accountID: cryptoState.accountID, deviceID: cryptoState.deviceID, streams: make(map[uint32]*stream), crypto: cryptoState, upCache: make(map[uint64]cachedUpResponse), downReady: make(chan struct{}, 1), downReplay: make(map[uint64]cachedDownResponse), downReqSeen: make(map[uint64]struct{}), done: make(chan struct{}), lastSeen: time.Now()}
	freshMBD3 := cryptoState.resumeRoot == ""
	if !freshMBD3 {
		s.mbd3 = findMBD3Resume(s)
		if s.mbd3 == nil {
			metricsCounters.resumeDenied.Add(1)
			camouflageNotFound(w)
			return
		}
	}
	if freshMBD3 {
		s.mbd3, err = newMBD3Origin(id, s)
		if err != nil {
			metricsCounters.sessionRejects.Add(1)
			applyResponseHeaders(w)
			w.Header().Set("Retry-After", "2")
			w.WriteHeader(http.StatusServiceUnavailable)
			return
		}
	}
	if !registerSession(id, s) {
		if freshMBD3 {
			s.mbd3.stop(id)
		}
		metricsCounters.sessionRejects.Add(1)
		applyResponseHeaders(w)
		w.Header().Set("Retry-After", "2")
		w.WriteHeader(http.StatusServiceUnavailable)
		return
	}
	w.Header().Set("Content-Type", camouflage.ContentType)
	w.Header().Set("Cache-Control", "no-store")
	w.Header().Set("Content-Length", strconv.Itoa(len(openReply)))
	if n, err := w.Write(openReply); err != nil || n != len(openReply) {
		metricsCounters.openCanceled.Add(1)
		if freshMBD3 {
			s.mbd3.stop(id)
		} else {
			closeSession(id)
		}
		return
	}
	if freshMBD3 {
		go s.mbd3.run(id, s)
	}
	metricsCounters.openAccepted.Add(1)
	coverSessionOpened()

	log.Printf("SESSION OPEN %s handshake=Noise_NKpsk0_25519_AESGCM_SHA256 record=v%d", redactedSessionID(id), mboxwire.NoiseRecordVersion)
}

func handleUp(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost || validateControlQuery(r, "UP") != nil {
		camouflageNotFound(w)
		return
	}
	seq, ack, err := parseDownRequestMeta(r)
	if err != nil {
		camouflageNotFound(w)
		return
	}
	id := strings.TrimPrefix(r.URL.Path, basePath+camouflage.UpPath)
	s, ok := lookupSession(id, false)
	if !ok {
		camouflageNotFound(w)
		return
	}
	if !verifyHTTPControlMeta(s, r, "UP", seq, ack) {
		camouflageNotFound(w)
		return
	}
	if !refreshAuthenticatedSession(id, s) {
		camouflageNotFound(w)
		return
	}
	body, err := io.ReadAll(http.MaxBytesReader(w, r.Body, maxRequestBody))
	if err != nil {
		camouflageNotFound(w)
		return
	}
	body, err = mboxwire.DecodeHTTPEnvelope(body)
	if err != nil {
		camouflageNotFound(w)
		return
	}
	counter, err := mboxwire.NoiseRecordCounter(body, mboxwire.DirectionUp)
	if err != nil {
		camouflageNotFound(w)
		return
	}
	s.upProcessMu.Lock()
	defer s.upProcessMu.Unlock()
	s.mu.Lock()
	cached, hit := s.upCache[counter]
	s.mu.Unlock()
	if hit {
		if cached.recordHash != sha256.Sum256(body) {
			camouflageNotFound(w)
			return
		}
		status, cbody := replayCachedUpResponse(s, cached)
		writeCachedResponse(w, status, cbody)
		return
	}
	padded, err := s.crypto.openUp(id, body)
	if err != nil {
		camouflageNotFound(w)
		return
	}
	plain, err := unpadTransportPlaintext(padded)
	if err != nil {
		log.Print("SESSION_FATAL reason=up_plaintext_invalid")
		closeSession(id)
		w.WriteHeader(http.StatusGone)
		return
	}
	if err := parseFrames(s, plain); err != nil {
		log.Print("SESSION_FATAL reason=up_frame_parse")
		closeSession(id)
		w.WriteHeader(http.StatusGone)
		return
	}
	waitForDownData(s, 120*time.Millisecond)
	resp, err := prepareDownResponse(s, id, seq, ack, randomBatchLimit(camouflage.DownMaxBytes))
	if err != nil {
		if !errors.Is(err, errSessionClosed) {
			log.Print("SESSION_FATAL reason=up_down_prepare")
		}
		closeSession(id)
		w.WriteHeader(http.StatusGone)
		return
	}
	cacheUpResponse(s, counter, body, seq, resp.status)
	writeCachedResponse(w, resp.status, resp.body)
}

func handleDown(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet || validateControlQuery(r, "DOWN") != nil {
		camouflageNotFound(w)
		return
	}
	seq, ack, err := parseDownRequestMeta(r)
	if err != nil {
		camouflageNotFound(w)
		return
	}
	id := strings.TrimPrefix(r.URL.Path, basePath+camouflage.DownPath)
	s, ok := lookupSession(id, false)
	if !ok {
		camouflageNotFound(w)
		return
	}
	if !verifyHTTPControlMeta(s, r, "DOWN", seq, ack) {
		camouflageNotFound(w)
		return
	}
	if !refreshAuthenticatedSession(id, s) {
		camouflageNotFound(w)
		return
	}
	limit := camouflage.DownMaxBytes
	if q := r.URL.Query().Get("max"); q != "" {
		if n, e := strconv.Atoi(q); e == nil && n >= 1024 && n <= 1024*1024 {
			limit = n
		}
	}
	resp, err := prepareDownResponse(s, id, seq, ack, limit)
	if err != nil {
		if !errors.Is(err, errSessionClosed) {
			log.Print("SESSION_FATAL reason=down_prepare")
		}
		closeSession(id)
		w.WriteHeader(http.StatusGone)
		return
	}
	writeCachedResponse(w, resp.status, resp.body)
}

func handleClose(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost || validateControlQuery(r, "CLOSE") != nil {
		camouflageNotFound(w)
		return
	}
	id := strings.TrimPrefix(r.URL.Path, basePath+camouflage.ClosePath)
	s, ok := lookupSession(id, false)
	if !ok {
		camouflageNotFound(w)
		return
	}
	cmac := r.URL.Query().Get("cmac")
	final := cmac != "" && controlmeta.Verify(s.crypto.controlKey, r.Method, "CLOSE", 0, 0, "", cmac)
	detach := s.mbd3 != nil && cmac != "" && controlmeta.Verify(s.crypto.controlKey, r.Method, "DETACH", 0, 0, "", cmac)
	if !final && !detach {
		camouflageNotFound(w)
		return
	}
	if final && s.mbd3 != nil {
		closeMBD3Explicit(id, s)
	} else {
		closeSession(id)
	}
	w.WriteHeader(http.StatusNoContent)
}

// The candidate response is authenticated by Noise; no session is registered.
func writeNoiseProbe(w http.ResponseWriter, reply []byte) {
	applyResponseHeaders(w)
	w.Header().Set("Content-Type", camouflage.ContentType)
	w.Header().Set("Content-Length", strconv.Itoa(len(reply)))
	_, _ = w.Write(reply)
}
