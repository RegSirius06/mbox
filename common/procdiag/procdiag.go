// Package procdiag logs local process counters only. It never reads other PIDs.
package procdiag

import (
	"context"
	"log"
	"runtime"
	"time"
)

// Start samples only in Android subprocesses. No additional network activity.
// A normal runtime timer does not acquire a wake lock or wake a suspended phone.
func Start(role string) func() {
	if runtime.GOOS != "android" || (role != "CORE" && role != "QUIC") {
		return func() {}
	}
	ctx, cancel := context.WithCancel(context.Background())
	go func() {
		ticker := time.NewTicker(5 * time.Minute)
		defer ticker.Stop()
		for {
			rss, peak, cpu := snapshot()
			log.Printf("NET stage=RESOURCE code=%s rss_kib=%d peak_rss_kib=%d cpu_ms=%d", role, rss, peak, cpu)
			select {
			case <-ctx.Done():
				return
			case <-ticker.C:
			}
		}
	}()
	return cancel
}
