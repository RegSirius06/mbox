//go:build linux || android

package procdiag

import (
	"strings"
	"testing"
)

func TestParseRSS(t *testing.T) {
	r, p := parseRSS(strings.NewReader("Name:\tmbox\nVmHWM:\t456 kB\nVmRSS:\t123 kB\n"))
	if r != 123 || p != 456 {
		t.Fatalf("unexpected %d %d", r, p)
	}
	r, p = parseRSS(strings.NewReader("VmRSS: -2 kB\nVmHWM: 123 MB\n"))
	if r != -1 || p != -1 {
		t.Fatal("invalid data accepted")
	}
}
func TestSnapshot(t *testing.T) {
	r, p, c := snapshot()
	if r < 0 || p < 0 || c < 0 {
		t.Fatalf("self counters unavailable: %d %d %d", r, p, c)
	}
}
