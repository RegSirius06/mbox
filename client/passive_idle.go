package main

// Passive HTTPS has no periodic wakeup. A verified Android wake or shutdown
// is the only reason to leave the fully idle health state.
func waitForPassiveIdle(done, wake <-chan struct{}) bool {
	select {
	case <-done:
		return false
	case <-wake:
		return true
	}
}
