//go:build mbox_fcgistage_watchdog
// +build mbox_fcgistage_watchdog

package main

import (
	"log"
	"os"
	"time"
)

// Staging-only binary must never run in production without the explicit
// environment marker supplied by the disposable local Apache configuration.
func init() {
	if os.Getenv("MBOX_FCGI_STAGE_WATCHDOG") != "enabled" {
		log.Fatal("FCGI_STAGING_ONLY: refusing to start outside isolated test")
	}
	fcgiHardLimit = 2 * time.Second
	fcgiWatchdogGrace = 3 * time.Second
}
