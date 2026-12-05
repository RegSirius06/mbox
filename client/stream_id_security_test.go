package main

import "testing"

func TestStreamIDExhaustion(t *testing.T) {
	var tun tunnel
	const max = ^uint32(0)
	const remaining = 8
	const workers = 32
	tun.nextID.Store(max - remaining)
	results := make(chan uint32, workers)
	for i := 0; i < workers; i++ {
		go func() { results <- tun.allocateStreamID() }()
	}
	seen := make(map[uint32]bool)
	for i := 0; i < workers; i++ {
		id := <-results
		if id == 0 {
			continue
		}
		if id <= max-remaining || seen[id] {
			t.Fatalf("reused or wrapped stream ID: %d", id)
		}
		seen[id] = true
	}
	if len(seen) != remaining || tun.nextID.Load() != max {
		t.Fatalf("allocated %d IDs; counter=%d", len(seen), tun.nextID.Load())
	}
	for i := 0; i < workers; i++ {
		if id := tun.allocateStreamID(); id != 0 {
			t.Fatalf("exhaustion was not permanent: %d", id)
		}
	}
}
