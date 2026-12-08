//go:build linux && !android

package main

import (
	"os"
	"path/filepath"
	"testing"
)

func TestDesktopPrivateSOCKSOptIn(t *testing.T) {
	dir := t.TempDir()
	if err := os.Chmod(dir, 0700); err != nil {
		t.Fatal(err)
	}
	path := filepath.Join(dir, "s")
	t.Setenv("MBOX_DESKTOP_SOCKS_UNIX", path)
	ln, err := listenLocalSOCKS("127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	defer ln.Close()
	if ln.Addr().Network() != "unix" || ln.Addr().String() != path {
		t.Fatal("desktop listener must use private Unix socket")
	}
}

func TestDesktopPrivateSOCKSInvalidPathFailsClosed(t *testing.T) {
	for _, path := range []string{"", "relative.sock"} {
		t.Setenv("MBOX_DESKTOP_SOCKS_UNIX", path)
		ln, err := listenLocalSOCKS("127.0.0.1:0")
		if err == nil {
			ln.Close()
			t.Fatal("invalid private socket silently fell back to TCP")
		}
	}
}
