//go:build !linux && !android

package procdiag

func snapshot() (int64, int64, int64) { return -1, -1, -1 }
