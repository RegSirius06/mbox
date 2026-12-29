package main

import (
	"encoding/json"
	"os"
	"path/filepath"
	"testing"
)

func TestStagingStatusPathCanBeIsolated(t *testing.T) {
	old := runtimeStatusPath
	t.Cleanup(func() { runtimeStatusPath = old })
	custom := filepath.Join(t.TempDir(), "staging-status.json")
	t.Setenv("MBOX_RUNTIME_STATUS", custom)
	if err := configureRuntimeStatusPath(); err != nil {
		t.Fatal(err)
	}
	if runtimeStatusPath != custom {
		t.Fatalf("got %q, want %q", runtimeStatusPath, custom)
	}
	writeRuntimeStatus()
	b, err := os.ReadFile(custom)
	if err != nil {
		t.Fatalf("staging status file not created: %v", err)
	}
	if len(b) == 0 {
		t.Fatal("staging status file empty")
	}
}

func TestInvalidStagingStatusPathFailsClosed(t *testing.T) {
	old := runtimeStatusPath
	t.Cleanup(func() { runtimeStatusPath = old })
	for _, bad := range []string{"relative.json", "/tmp/../etc/status.json", "/tmp/status.txt", " /tmp/status.json"} {
		t.Setenv("MBOX_RUNTIME_STATUS", bad)
		if err := configureRuntimeStatusPath(); err == nil {
			t.Errorf("accepted invalid path %q", bad)
		}
	}
}

func TestDefaultStatusPathUnchanged(t *testing.T) {
	old := runtimeStatusPath
	t.Cleanup(func() { runtimeStatusPath = old })
	t.Setenv("MBOX_RUNTIME_STATUS", "")
	if err := configureRuntimeStatusPath(); err != nil {
		t.Fatal(err)
	}
	if runtimeStatusPath != "/run/mbox/status.json" {
		t.Fatalf("production path changed to %q", runtimeStatusPath)
	}
}

func TestStatusCountsOnlyActiveLogicalSessions(t *testing.T) {
	oldPath, oldOrigins := runtimeStatusPath, mbd3Origins
	t.Cleanup(func() { runtimeStatusPath, mbd3Origins = oldPath, oldOrigins })
	runtimeStatusPath = filepath.Join(t.TempDir(), "status.json")
	logical := &session{accountID: "phone"}
	mbd3Origins = map[string]*mbd3Origin{
		"active":      {logical: logical, bound: true, activeID: "a"},
		"unconfirmed": {logical: logical, activeID: "b"},
		"detached":    {logical: logical, bound: true},
		"closing":     {logical: logical, bound: true, closed: true, activeID: "c"},
	}
	writeRuntimeStatus()
	b, err := os.ReadFile(runtimeStatusPath)
	if err != nil {
		t.Fatal(err)
	}
	var snap runtimeStatusSnapshot
	if err := json.Unmarshal(b, &snap); err != nil {
		t.Fatal(err)
	}
	if snap.ActiveSessions != 1 || snap.Clients[redactedClientID("phone")] != 1 {
		t.Fatalf("incorrect logical session count: %+v", snap)
	}
}
