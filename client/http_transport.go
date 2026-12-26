package main

import (
	"bytes"
	"context"
	"fmt"
	controlmeta "github.com/RegSirius06/mbox/common/controlmeta"
	wire "github.com/RegSirius06/mbox/common/wire"
	"io"
	"log"
	"net/http"
	"net/url"
	"time"
)

func (t *tunnel) closeRemote() {
	if t != nil && t.mbd3Close != nil {
		t.mbd3Close()
		return
	}
	t.closeCarrier(false)
}

func (t *tunnel) closeCarrier(detach bool) {
	if t == nil || t.sid == "" || camouflage.ClosePath == "" || t.http == nil {
		return
	}

	budget := 1500 * time.Millisecond
	if detach && t.mbd3Path == "QUIC" {
		// Best effort only: activating the next generation retires the old one.
		budget = 300 * time.Millisecond
	}
	ctx, cancel := context.WithTimeout(context.Background(), budget)
	defer cancel()

	closeURL, parseErr := url.Parse(base + camouflage.ClosePath + t.sid)
	if parseErr != nil {
		return
	}
	q := closeURL.Query()
	purpose := "CLOSE"
	if detach {
		purpose = "DETACH"
	}
	q.Set("cmac", controlmeta.Tag(t.crypto.controlKey, http.MethodPost, purpose, 0, 0, ""))
	closeURL.RawQuery = q.Encode()
	req, err := http.NewRequestWithContext(
		ctx,
		http.MethodPost,
		closeURL.String(),
		nil,
	)
	if err != nil {
		if networkDebug {
			log.Printf("SESSION CLOSE best-effort error=%q", safeErr(err))
		} else {
			log.Printf("SESSION CLOSE best-effort failed")
		}
		return
	}
	for k, v := range camouflage.RequestHeaders {
		req.Header.Set(k, v)
	}

	resp, err := t.http.Do(req)
	if err != nil {
		if networkDebug {
			log.Printf("SESSION CLOSE best-effort error=%q", safeErr(err))
		} else {
			log.Printf("SESSION CLOSE best-effort failed")
		}
		return
	}
	_, _ = io.Copy(io.Discard, io.LimitReader(resp.Body, 4096))
	_ = resp.Body.Close()
	if resp.StatusCode == http.StatusNoContent {
		log.Printf("SESSION CLOSE %s", redactedSessionID(t.sid))
		return
	}
	log.Printf("SESSION CLOSE HTTP %d", resp.StatusCode)
}

func (t *tunnel) requestRaw(method, rawURL string, body []byte, traceOpen bool) ([]byte, int, error) {
	ctx := t.httpCtx
	if ctx == nil {
		ctx = context.Background()
	}
	return t.requestRawContext(ctx, method, rawURL, body, traceOpen)
}
func (t *tunnel) requestRawContext(ctx context.Context, method, rawURL string, body []byte, traceOpen bool) ([]byte, int, error) {
	var r io.Reader

	if body != nil {
		r = bytes.NewReader(body)
	}

	req, err := http.NewRequestWithContext(ctx, method, rawURL, r)
	if err != nil {
		return nil, 0, err
	}

	for k, v := range camouflage.RequestHeaders {
		req.Header.Set(k, v)
	}

	if body != nil {
		req.Header.Set("Content-Type", camouflage.ContentType)
	}

	if traceOpen {
		req = withOpenTrace(req)
	}
	resp, err := t.http.Do(req)
	if err != nil {
		if traceOpen {
			log.Printf("NET stage=HTTP code=%s error=%q", bridgeErrorCode(err), safeErr(err))
		}
		return nil, 0, err
	}
	defer resp.Body.Close()

	limit := responseBodyLimit()
	data, err := io.ReadAll(io.LimitReader(resp.Body, limit+1))
	if err != nil {
		if traceOpen {
			log.Printf("NET stage=HTTP code=ERR_HTTP_BODY error=%q", safeErr(err))
		}
		return nil, resp.StatusCode, err
	}
	if int64(len(data)) > limit {
		if traceOpen {
			log.Printf("NET stage=HTTP code=ERR_HTTP_BODY_TOO_LARGE limit=%d", limit)
		}
		return nil, resp.StatusCode, fmt.Errorf("HTTP response body exceeds %d bytes", limit)
	}
	if traceOpen {
		alpn := "none"
		tlsVersion := "none"
		stack := resp.Header.Get("X-MBox-Network-Stack")
		if stack == "" {
			stack = "go"
		}
		if resp.TLS != nil {
			alpn = emptyAs(resp.TLS.NegotiatedProtocol, "none")
			tlsVersion = tlsVersionName(resp.TLS.Version)
		} else if bridgedALPN := resp.Header.Get("X-MBox-Negotiated-Protocol"); bridgedALPN != "" {
			alpn = bridgedALPN
			tlsVersion = "cronet"
		}
		log.Printf("NET stage=HTTP code=HTTP_OK stack=%s proto=%s status=%d tls=%s alpn=%s", stack, resp.Proto, resp.StatusCode, tlsVersion, alpn)
	}
	return data, resp.StatusCode, nil
}

func (t *tunnel) request(method, url string, body []byte) ([]byte, int, error) {
	wireBody := body

	if body != nil {
		var err error
		wireBody, err = wire.EncodeHTTPEnvelope(body)
		if err != nil {
			return nil, 0, err
		}
	}

	data, status, err := t.requestRaw(method, url, wireBody, false)
	if err != nil {
		return nil, status, err
	}

	// All successful MBox responses carrying a body use the envelope.
	if status == http.StatusOK && len(data) > 0 {
		data, err = wire.DecodeHTTPEnvelope(data)
		if err != nil {
			return nil, status, err
		}
	}

	return data, status, nil
}

func (t *tunnel) requestOpen(method, url string, body []byte) ([]byte, int, error) {
	return t.requestOpenContext(context.Background(), method, url, body)
}
func (t *tunnel) requestOpenContext(ctx context.Context, method, url string, body []byte) ([]byte, int, error) {
	wireBody := body
	if body != nil {
		var err error
		wireBody, err = wire.EncodeHTTPEnvelope(body)
		if err != nil {
			return nil, 0, err
		}
	}
	data, status, err := t.requestRawContext(ctx, method, url, wireBody, true)
	if err != nil {
		return nil, status, err
	}
	if status == http.StatusOK && len(data) > 0 {
		data, err = wire.DecodeHTTPEnvelope(data)
		if err != nil {
			return nil, status, err
		}
	}
	return data, status, nil
}
