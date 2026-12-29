package main

import (
	"context"
	"errors"
	"io"
	"net/http"
	"strings"
	"testing"
	"time"
)

func TestMBD3ColdOpenFallback(t *testing.T) {
	quic := mbd3Candidate{path: "QUIC", http: &http.Client{}}
	https := mbd3Candidate{path: "HTTPS", http: &http.Client{}}
	both := []mbd3Candidate{quic, https}
	busy, missing := openHTTPStatusError(503), openHTTPStatusError(404)
	for _, tc := range []struct {
		name                  string
		cs                    []mbd3Candidate
		quicProbe, httpsProbe error
		first, second         error
		cancel                bool
		wantCalls             string
		wantErr               error
	}{
		{"AUTO", both, nil, nil, busy, nil, false, "QUIC HTTPS", nil},
		{"both busy", both, nil, nil, busy, busy, false, "QUIC HTTPS", busy},
		{"fallback OPEN 404", both, nil, nil, busy, missing, false, "QUIC HTTPS", missing},
		{"fallback preflight 404", both, nil, missing, busy, nil, false, "QUIC", busy},
		{"failed QUIC preflight", both, io.ErrUnexpectedEOF, nil, busy, nil, false, "HTTPS", busy},
		{"all preflights 404", both, missing, missing, nil, nil, false, "", errMBD3Preflight404},
		{"forced QUIC", both[:1], nil, nil, busy, nil, false, "QUIC", busy},
		{"forced HTTPS", both[1:], nil, nil, busy, nil, false, "HTTPS", busy},
		{"success", both, nil, nil, nil, nil, false, "QUIC", nil},
		{"partial response", both, nil, nil, io.ErrUnexpectedEOF, nil, false, "QUIC", io.ErrUnexpectedEOF},
		{"rejected", both, nil, nil, missing, nil, false, "QUIC", missing},
		{"quota", both, nil, nil, openHTTPStatusError(429), nil, false, "QUIC", openHTTPStatusError(429)},
		{"deadline canceled", both, nil, nil, busy, nil, true, "QUIC", busy},
	} {
		t.Run(tc.name, func(t *testing.T) {
			ctx, cancel := context.WithTimeout(context.Background(), time.Second)
			defer cancel()
			var opened []string
			got, err := openColdMBD3(ctx, tc.cs, func(_ context.Context, c mbd3Candidate) error {
				if c.path == "QUIC" {
					return tc.quicProbe
				}
				return tc.httpsProbe
			}, func(c mbd3Candidate) (*tunnel, error) {
				opened = append(opened, c.path)
				result := tc.first
				if len(opened) == 2 {
					result = tc.second
				}
				if tc.cancel {
					cancel()
				}
				if result != nil {
					return nil, result
				}
				return &tunnel{mbd3Path: c.path}, nil
			})
			if strings.Join(opened, " ") != tc.wantCalls || !errors.Is(err, tc.wantErr) || (got == nil) != (err != nil) {
				t.Fatalf("OPENs %v error %v, want %q error %v", opened, err, tc.wantCalls, tc.wantErr)
			}
			if got != nil && got.mbd3Path != opened[len(opened)-1] {
				t.Fatal("returned wrong carrier")
			}
		})
	}
}
