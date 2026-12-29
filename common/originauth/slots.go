package originauth

import (
	"context"
	"net/http"
	"regexp"
	"strings"
)

// RequestSlots bounds in-flight requests. OPEN gets the first reserved
// slot. A short cleanup may share the second when the data slots are full.
type RequestSlots struct {
	shared, open, overflow, waiting chan struct{}
}

func NewRequestSlots(limit int) RequestSlots {
	limit = max(1, limit)
	reserve := min(2, limit/8)
	return RequestSlots{
		shared:   make(chan struct{}, limit-reserve),
		open:     make(chan struct{}, min(1, reserve)),
		overflow: make(chan struct{}, max(0, reserve-1)),
		waiting:  make(chan struct{}, limit-reserve),
	}
}

func trySlot(ch chan struct{}) func() {
	select {
	case ch <- struct{}{}:
		return func() { <-ch }
	default:
		return nil
	}
}

// Try never waits for a slot. The caller must defer the returned release.
func (s RequestSlots) Try(open bool) func() {
	if open {
		if done := trySlot(s.open); done != nil {
			return done
		}
		if done := trySlot(s.overflow); done != nil {
			return done
		}
	}
	return trySlot(s.shared)
}

// WaitData allows at most one extra wave of gateway requests to wait for
// a shared slot before reading any bodies. Origin admission stays nonblocking.
func (s RequestSlots) WaitData(ctx context.Context) func() {
	leave := trySlot(s.waiting)
	if leave == nil {
		return nil
	}
	defer leave()
	select {
	case s.shared <- struct{}{}:
		return func() { <-s.shared }
	case <-ctx.Done():
		return nil
	}
}

func (s RequestSlots) TryCleanup() func() {
	if done := trySlot(s.shared); done != nil {
		return done
	}
	return trySlot(s.overflow)
}

var cleanupID = regexp.MustCompile("^[0-9a-f]{32}$")
var cleanupQuery = regexp.MustCompile("^cmac=[A-Za-z0-9_-]{43}$")

// IsCleanupRequest only classifies bodyless CLOSE/DETACH for admission.
// Authentication of the request and the control tag remains mandatory.
func IsCleanupRequest(r *http.Request, prefix string) bool {
	if r.Method != http.MethodPost || prefix == "" || r.ContentLength != 0 || len(r.TransferEncoding) != 0 {
		return false
	}
	id, ok := strings.CutPrefix(r.URL.Path, prefix)
	return ok && cleanupID.MatchString(id) && cleanupQuery.MatchString(r.URL.RawQuery)
}
