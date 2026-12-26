package main

import (
	"fmt"
	"os"
	"path/filepath"
	"testing"
	"time"
)

func TestRC2FailbackBackoff(t *testing.T) {
	for _, tc := range []struct {
		name   string
		active bool
		lo, hi time.Duration
	}{
		{"active", true, 15 * time.Second, 15 * time.Second},
		{"passive", false, 4 * time.Minute, 5 * time.Minute},
	} {
		t.Run(tc.name, func(t *testing.T) {
			file := filepath.Join(t.TempDir(), "carriers.json")
			if err := os.WriteFile(file, []byte(fmt.Sprintf(`{"generation":1,"active":%t}`, tc.active)), 0600); err != nil {
				t.Fatal(err)
			}
			m := &mbd3PathManager{file: file, failures: 4, confirmations: 1}
			now := time.Now()
			for range 20 {
				m.quicFailed(now)
				delay := m.nextProbe.Sub(now)
				if delay < tc.lo || delay > tc.hi || m.confirmations != 0 {
					t.Fatalf("delay=%v, confirmations=%d, want [%v,%v] and zero", delay, m.confirmations, tc.lo, tc.hi)
				}
			}
		})
	}
}
