package dgram

import (
	"os"
	"path/filepath"
	"testing"
)

func TestPrivateSocketFailsClosedWindows(t *testing.T) {
	path := filepath.Join(t.TempDir(), "private.sock")
	listener, err := ListenPrivate(path)
	if listener != nil {
		listener.Close()
		t.Fatal("unexpectedly opened a Windows private socket")
	}
	if err == nil {
		t.Fatal("unsupported Windows socket accepted")
	}
	if _, err := os.Lstat(path); !os.IsNotExist(err) {
		t.Fatalf("unsupported endpoint left a filesystem entry: %v", err)
	}
}
