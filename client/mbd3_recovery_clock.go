package main

import "time"

const mbd3RecoveryDuration = 28*time.Minute + 40*time.Second
const mbd3ResumeRejectLimit = 3

// Wall clock includes suspend on Android/Linux. Android's elapsedRealtime
// watchdog independently bounds recovery even if the realtime clock changes.
func mbd3WallNow() time.Time { return time.Now().Round(0) }
func mbd3Earlier(a, b time.Time) time.Time {
	if a.Before(b) {
		return a
	}
	return b
}
