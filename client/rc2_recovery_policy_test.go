package main

import (
	"context"
	"net/http"
	"testing"
	"time"
)

func TestRC2RecoveryPrefersAuthenticatedQUIC(t *testing.T) {
	for _, previous := range []string{"QUIC", "HTTPS", ""} {
		t.Run(previous, func(t *testing.T) {
			cs := []mbd3Candidate{{path: "QUIC", http: &http.Client{}}, {path: "HTTPS", http: &http.Client{}}}
			httpsStarted := make(chan struct{})
			got, err := raceMBD3Preferred(context.Background(), cs, func(ctx context.Context, c mbd3Candidate) error {
				if c.path == "HTTPS" {
					close(httpsStarted)
					return nil
				}
				select {
				case <-httpsStarted:
				case <-ctx.Done():
					return ctx.Err()
				}
				select {
				case <-time.After(50 * time.Millisecond):
					return nil
				case <-ctx.Done():
					return ctx.Err()
				}
			}, previous)
			want := "QUIC"
			if previous != "QUIC" {
				want = "HTTPS"
			}
			if err != nil || got.path != want {
				t.Fatalf("got %s %v want %s", got.path, err, want)
			}
		})
	}
}
