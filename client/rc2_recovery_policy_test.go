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
			if err != nil || got.path != want {
				t.Fatalf("got %s %v want %s", got.path, err, want)
			}
		})
	}
}

func TestAuthenticatedFallbackDeadline(t *testing.T) {
	cs := []mbd3Candidate{{path: "HTTPS", http: &http.Client{}}, {path: "QUIC", http: &http.Client{}}}
	got, err := selectCarrier(context.Background(), cs, func(ctx context.Context, c mbd3Candidate) error {
		if c.path == "QUIC" {
			<-ctx.Done()
			return ctx.Err()
		}
		return nil
	}, "", 80*time.Millisecond)
	if err != nil || got.path != "HTTPS" {
		t.Fatalf("discarded usable HTTPS: %v", err)
	}
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	if _, err = selectCarrier(ctx, cs, func(context.Context, mbd3Candidate) error { return nil }, "", time.Second); err == nil {
		t.Fatal("accepted after cancellation")
	}
}

func TestCarrierBudgetIsHardDeadline(t *testing.T) {
	blocked := make(chan struct{})
	defer close(blocked)
	cs := []mbd3Candidate{{path: "HTTPS", http: &http.Client{}}, {path: "QUIC", http: &http.Client{}}}
	ctx, cancel := context.WithTimeout(context.Background(), time.Second)
	defer cancel()
	got, err := selectCarrier(ctx, cs, func(ctx context.Context, c mbd3Candidate) error {
		if c.path == "QUIC" {
			select {
			case <-blocked:
			case <-time.After(2 * time.Second):
			}
		}
		return nil
	}, "", 100*time.Millisecond)
	if err != nil || got.path != "HTTPS" || ctx.Err() != nil {
		t.Fatalf("budget exceeded: %v", err)
	}
}
