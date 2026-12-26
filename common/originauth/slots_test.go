package originauth

import "testing"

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
