package main

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestWindowsUnsupportedOperations(t *testing.T) {
	if protectPacketSocket(nil, "broker", strings.Repeat("a", 32)) == nil {
		t.Fatal("unexpected protection success")
	}
	path := filepath.Join(t.TempDir(), "key")
	if err := os.WriteFile(path, []byte(strings.Repeat("a", 64)), 0600); err != nil {
		t.Fatal(err)
	}
	if key, err := readSecret(path); key != nil || err == nil {
		t.Fatal("accepted Origin key")
	}
}
