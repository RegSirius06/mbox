package main

import (
	"context"
	"errors"
	"net/http"
	"testing"
	"time"
)

func TestMBD3CandidateRaceCancelsLoser(t *testing.T) {
	a := mbd3Candidate{path: "QUIC", http: &http.Client{}}
	b := mbd3Candidate{path: "HTTPS", http: &http.Client{}}
	for _, winner := range []string{"QUIC", "HTTPS"} {
		t.Run(winner, func(t *testing.T) {
			canceled := make(chan struct{})
			started := make(chan struct{})
			probe := func(ctx context.Context, c mbd3Candidate) error {
				if c.path != winner {
					close(started)
					<-ctx.Done()
					close(canceled)
					return ctx.Err()
				}
				select {
				case <-started:
					return nil
				case <-ctx.Done():
					return ctx.Err()
				}
			}
			got, err := raceMBD3Candidates(context.Background(), []mbd3Candidate{a, b}, probe)
			if err != nil || got.path != winner {
				t.Fatalf("winner %s %v", got.path, err)
			}
			select {
			case <-canceled:
			case <-time.After(time.Second):
				t.Fatal("loser not canceled")
			}
		})
	}
	_, err := raceMBD3Candidates(context.Background(), []mbd3Candidate{a, b}, func(context.Context, mbd3Candidate) error { return errors.New("not authenticated") })
	if err == nil {
		t.Fatal("accepted unauthenticated candidate")
	}
}
func TestMBD3ProtectedDescriptorRejectsDirectDial(t *testing.T) {
	old := base
	base = "https://example.invalid/path"
	defer func() { base = old }()
	for _, d := range []mbd3Descriptor{{}, {HTTPS: "8.8.8.8:443", Token: "test"}, {QUIC: "relative.sock"}, {HTTPS: "127.0.0.1:1234"}} {
		if _, err := d.candidates(); err == nil {
			t.Fatal("unsafe descriptor accepted")
		}
	}
	d := mbd3Descriptor{HTTPS: "127.0.0.1:1234", Token: "test", QUIC: "/tmp/gateway.sock", Generation: 1, HTTPSGeneration: 1, QUICGeneration: 1}
	cs, err := d.candidates()
	if err != nil || len(cs) != 2 {
		t.Fatalf("valid descriptor %v", err)
	}
	for _, c := range cs {
		c.http.CloseIdleConnections()
	}
}

func TestMBD3NoLateOrCanceledCarrier(t *testing.T) {
	cs := []mbd3Candidate{{path: "QUIC", http: &http.Client{}}}
	late := func(ctx context.Context, _ mbd3Candidate) error {
		<-ctx.Done()
		return nil
	}
	if got, err := selectCarrier(context.Background(), cs, late, "", 5*time.Millisecond); err == nil || got.http != nil {
		t.Fatal("late preflight accepted")
	}
	ctx, cancel := context.WithCancel(context.Background())
	stop := func(context.Context, mbd3Candidate) error {
		cancel()
		return nil
	}
	if got, err := selectCarrier(ctx, cs, stop, "", time.Second); err != context.Canceled || got.http != nil {
		t.Fatal("canceled preflight accepted")
	}
}
