//go:build !windows

package dgram

import (
	"os"
	"path/filepath"
	"testing"
)

func TestPrivateSocket(t *testing.T) {
	dir, e := os.MkdirTemp("", "mbox-dgram-")
	if e != nil {
		t.Fatal(e)
	}
	defer os.RemoveAll(dir)
	path := filepath.Join(dir, "o.sock")
	ln, e := ListenPrivate(path)
	if e != nil {
		t.Fatal(e)
	}
	info, e := os.Stat(path)
	if e != nil || info.Mode().Perm() != 0600 {
		t.Fatal("insecure mode", e)
	}
	if _, e := ListenPrivate(path); e == nil {
		t.Fatal("replaced live socket")
	}
	ln.Close()
	if _, e = os.Lstat(path); !os.IsNotExist(e) {
		t.Fatal("socket leaked")
	}
	if e = os.Chmod(dir, 0777); e != nil {
		t.Fatal(e)
	}
	if _, e = ListenPrivate(path); e == nil {
		t.Fatal("insecure directory accepted")
	}
}
