package originauth

import (
	"context"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

func TestRequestSlotsStayBounded(t *testing.T) {
	for _, tc := range []struct{ limit, regular int }{{1, 1}, {8, 7}, {16, 14}, {64, 62}} {
		s := NewRequestSlots(tc.limit)
		for round := 0; round < 2; round++ {
			var release []func()
			for i := 0; i < tc.limit; i++ {
				open := i >= tc.regular
				if open && s.Try(false) != nil {
					t.Fatal("data used the reserve")
				}
				done := s.Try(open)
				if done == nil {
					t.Fatalf("rejected request %d of %d", i+1, tc.limit)
				}
				release = append(release, done)
			}
			if s.Try(true) != nil || s.Try(false) != nil {
				t.Fatal("total capacity exceeded")
			}
			for _, done := range release {
				done()
			}
		}
	}
}

func TestCleanupReserve(t *testing.T) {
	for _, limit := range []int{1, 8, 16, 64} {
		slots := NewRequestSlots(limit)
		for range 2 {
			var release []func()
			take := func(fn func()) {
				if fn == nil {
					t.Fatalf("limit %d: missing slot", limit)
				}
				release = append(release, fn)
			}
			// A cleanup arriving early must prefer the ordinary pool.
			take(slots.TryCleanup())
			reserve := min(limit/8, 2)
			for i := 1; i < limit-reserve; i++ {
				take(slots.Try(false))
			}
			if slots.Try(false) != nil {
				t.Fatalf("limit %d: borrowed protected capacity too early", limit)
			}
			if reserve == 2 {
				take(slots.TryCleanup())
			}
			if slots.TryCleanup() != nil {
				t.Fatalf("limit %d: cleanup displaced OPEN", limit)
			}
			if reserve > 0 {
				take(slots.Try(true))
			}
			if slots.Try(true) != nil || slots.Try(false) != nil || slots.TryCleanup() != nil {
				t.Fatalf("limit %d exceeded", limit)
			}
			for _, done := range release {
				done()
			}
		}
	}
}

func TestCleanupRequestShape(t *testing.T) {
	const path = "/base/private/close/"
	const id = "0123456789abcdef0123456789abcdef"
	valid := path + id + "?cmac=" + strings.Repeat("A", 41) + "_-"
	for _, tc := range []struct {
		method, url   string
		length        int64
		chunked, want bool
	}{
		{"POST", valid, 0, false, true},
		{"GET", valid, 0, false, false},
		{"POST", valid, 1, false, false},
		{"POST", valid, -1, false, false},
		{"POST", valid, 0, true, false},
		{"POST", strings.Replace(valid, path, "/base/private/up/", 1), 0, false, false},
		{"POST", strings.Replace(valid, id, strings.ToUpper(id), 1), 0, false, false},
		{"POST", strings.Replace(valid, id, id[1:], 1), 0, false, false},
		{"POST", valid[:len(valid)-1], 0, false, false},
		{"POST", valid + "&extra=1", 0, false, false},
		{"POST", path + id, 0, false, false},
	} {
		r := httptest.NewRequest(tc.method, tc.url, nil)
		r.ContentLength = tc.length
		if tc.chunked {
			r.TransferEncoding = []string{"chunked"}
		}
		if IsCleanupRequest(r, path) != tc.want {
			t.Errorf("unexpected cleanup classification for %+v", tc)
		}
	}
}

func TestWaitDataBoundedAndCancelable(t *testing.T) {
	s := NewRequestSlots(1)
	held := s.Try(false)
	ctx, cancel := context.WithTimeout(context.Background(), 2*time.Second)
	defer cancel()
	got := make(chan func(), 1)
	go func() { got <- s.WaitData(ctx) }()
	for len(s.waiting) == 0 {
		select {
		case <-ctx.Done():
			t.Fatal("waiter did not register")
		case <-time.After(time.Millisecond):
		}
	}
	if s.WaitData(ctx) != nil || ctx.Err() != nil {
		t.Fatal("wait queue was not bounded")
	}
	held()
	release := <-got
	if release == nil || s.Try(false) != nil {
		t.Fatal("did not transfer one slot")
	}
	cancel()
	if s.WaitData(ctx) != nil || len(s.waiting) != 0 {
		t.Fatal("canceled request retained capacity")
	}
	release()
	if done := s.Try(false); done == nil {
		t.Fatal("shared slot leaked")
	} else {
		done()
	}
}
