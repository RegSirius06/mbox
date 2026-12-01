//go:build linux || android

package procdiag

import (
	"bufio"
	"io"
	"os"
	"strconv"
	"strings"
	"syscall"
)

func parseRSS(r io.Reader) (rss, peak int64) {
	rss, peak = -1, -1
	s := bufio.NewScanner(r)
	for s.Scan() {
		f := strings.Fields(s.Text())
		if len(f) != 3 || f[2] != "kB" || (f[0] != "VmRSS:" && f[0] != "VmHWM:") {
			continue
		}
		v, err := strconv.ParseInt(f[1], 10, 64)
		if err != nil || v < 0 {
			continue
		}
		if f[0] == "VmRSS:" {
			rss = v
		} else {
			peak = v
		}
	}
	return
}

func snapshot() (rss, peak, cpu int64) {
	rss, peak, cpu = -1, -1, -1
	if f, err := os.Open("/proc/self/status"); err == nil {
		rss, peak = parseRSS(f)
		_ = f.Close()
	}
	var r syscall.Rusage
	if syscall.Getrusage(syscall.RUSAGE_SELF, &r) == nil {
		cpu = int64(r.Utime.Sec)*1000 + int64(r.Utime.Usec)/1000 + int64(r.Stime.Sec)*1000 + int64(r.Stime.Usec)/1000
	}
	return
}
