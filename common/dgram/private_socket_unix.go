//go:build !windows

package dgram

import (
	"errors"
	"net"
	"os"
	"path/filepath"
	"syscall"
)

// Local sockets are opt-in and restricted to an issuer-owned, non-writable-by-
// others directory. Never replace an existing path (including stale sockets).
func ListenPrivate(path string) (*net.UnixListener, error) {
	if !filepath.IsAbs(path) || filepath.Clean(path) != path {
		return nil, errors.New("invalid datagram Unix path")
	}
	parent, err := os.Lstat(filepath.Dir(path))
	if err != nil {
		return nil, err
	}
	stat, ok := parent.Sys().(*syscall.Stat_t)
	if !parent.IsDir() || !ok || int(stat.Uid) != os.Getuid() || parent.Mode().Perm()&0022 != 0 {
		return nil, errors.New("datagram Unix parent must be owner-controlled")
	}
	if _, err := os.Lstat(path); !os.IsNotExist(err) {
		return nil, errors.New("datagram Unix path already exists or is inaccessible")
	}
	ln, err := net.ListenUnix("unix", &net.UnixAddr{Name: path, Net: "unix"})
	if err != nil {
		return nil, err
	}
	ln.SetUnlinkOnClose(true)
	if err = os.Chmod(path, 0600); err != nil {
		ln.Close()
		return nil, err
	}
	return ln, nil
}
