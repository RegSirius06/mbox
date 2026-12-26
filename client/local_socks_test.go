//go:build !windows

package main

import (
	"io"
	"net"
	"os"
	"os/exec"
	"path/filepath"
	"syscall"
	"testing"
	"time"
)

func TestPrivateSOCKSOwnershipAndRecovery(t *testing.T) {
	dir := t.TempDir()
	if err := os.Chmod(dir, 0700); err != nil {
		t.Fatal(err)
	}
	path := filepath.Join(dir, "s")
	ln, err := listenPrivateSOCKS(path)
	if err != nil {
		t.Fatal(err)
	}
	defer ln.Close()
	if info, err := os.Stat(path); err != nil || info.Mode().Perm() != 0600 {
		t.Fatalf("socket permissions: %v %v", info, err)
	}
	if other, err := listenPrivateSOCKS(path); err == nil {
		other.Close()
		t.Fatal("second listener replaced live socket")
	}
	c, err := net.DialTimeout("unix", path, time.Second)
	if err != nil {
		t.Fatal(err)
	}
	defer c.Close()
	peer, err := ln.Accept()
	if err != nil {
		t.Fatal(err)
	}
	defer peer.Close()
	_ = c.SetDeadline(time.Now().Add(time.Second))
	_ = peer.SetDeadline(time.Now().Add(time.Second))
	if _, err := c.Write([]byte("ok")); err != nil {
		t.Fatal(err)
	}
	var p [2]byte
	if _, err := io.ReadFull(peer, p[:]); err != nil || string(p[:]) != "ok" {
		t.Fatalf("read %q: %v", p, err)
	}
	if err := ln.Close(); err != nil {
		t.Fatal(err)
	}
	// Emulate a socket inode left by a killed process.
	stale, err := net.ListenUnix("unix", &net.UnixAddr{Name: path, Net: "unix"})
	if err != nil {
		t.Fatal(err)
	}
	stale.SetUnlinkOnClose(false)
	if err := stale.Close(); err != nil {
		t.Fatal(err)
	}
	again, err := listenPrivateSOCKS(path)
	if err != nil {
		t.Fatal(err)
	}
	again.Close()
}

func TestPrivateSOCKSRefusesUnsafePaths(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "s")
	if err := os.Chmod(dir, 0755); err != nil {
		t.Fatal(err)
	}
	if ln, err := listenPrivateSOCKS(path); err == nil {
		ln.Close()
		t.Fatal("accepted nonprivate directory")
	}
	if err := os.Chmod(dir, 0700); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(path, []byte("keep"), 0600); err != nil {
		t.Fatal(err)
	}
	if ln, err := listenPrivateSOCKS(path); err == nil {
		ln.Close()
		t.Fatal("overwrote regular file")
	}
	if b, err := os.ReadFile(path); err != nil || string(b) != "keep" {
		t.Fatalf("file modified: %q %v", b, err)
	}
	if ln, err := listenPrivateSOCKS(""); err == nil {
		ln.Close()
		t.Fatal("missing Android path accepted")
	}
}

// Root-only lab check. The unprivileged client must be refused by DAC; a
// second test deliberately exposes the inode to exercise SO_PEERCRED itself.
func TestPrivateSOCKSOtherUID(t *testing.T) {
	if os.Getenv("MBOX_TEST_OTHER_UID") == "1" {
		c, err := net.DialTimeout("unix", os.Getenv("MBOX_TEST_OTHER_UID_PATH"), time.Second)
		if os.Getenv("MBOX_TEST_OTHER_UID_CONNECT") != "1" {
			if err == nil {
				c.Close()
				t.Fatal("foreign UID connected to private directory")
			}
			return
		}
		if err != nil {
			t.Fatal(err)
		}
		defer c.Close()
		_ = c.SetReadDeadline(time.Now().Add(2 * time.Second))
		if _, err = c.Read(make([]byte, 1)); err != io.EOF {
			t.Fatalf("foreign UID not rejected: %v", err)
		}
		return
	}
	if os.Geteuid() != 0 {
		t.Skip("optional root-only isolated UID test")
	}
	dir, err := os.MkdirTemp("/tmp", "mbox-uid-")
	if err != nil {
		t.Fatal(err)
	}
	defer os.RemoveAll(dir)
	path := filepath.Join(dir, "s")
	ln, err := listenPrivateSOCKS(path)
	if err != nil {
		t.Fatal(err)
	}
	defer ln.Close()
	// Copy the test executable to a traversable lab path; no production files.
	bin, err := os.ReadFile(os.Args[0])
	if err != nil {
		t.Fatal(err)
	}
	probeDir, err := os.MkdirTemp("/tmp", "mbox-uid-probe-")
	if err != nil {
		t.Fatal(err)
	}
	defer os.RemoveAll(probeDir)
	if err := os.Chmod(probeDir, 0755); err != nil {
		t.Fatal(err)
	}
	probe := filepath.Join(probeDir, "test")
	if err := os.WriteFile(probe, bin, 0755); err != nil {
		t.Fatal(err)
	}
	run := func(connect string) {
		cmd := exec.Command(probe, "-test.run=^TestPrivateSOCKSOtherUID$")
		cmd.SysProcAttr = &syscall.SysProcAttr{Credential: &syscall.Credential{Uid: 65534, Gid: 65534}}
		cmd.Env = append(os.Environ(), "MBOX_TEST_OTHER_UID=1", "MBOX_TEST_OTHER_UID_PATH="+path, "MBOX_TEST_OTHER_UID_CONNECT="+connect)
		if out, err := cmd.CombinedOutput(); err != nil {
			t.Fatalf("other UID: %v\n%s", err, out)
		}
	}
	run("0")
	// Deliberate negative control: make the test socket accessible, NOT production.
	if err := os.Chmod(dir, 0755); err != nil {
		t.Fatal(err)
	}
	if err := os.Chmod(path, 0666); err != nil {
		t.Fatal(err)
	}
	accepted := make(chan net.Conn, 1)
	go func() { c, _ := ln.Accept(); accepted <- c }()
	run("1")
	c, err := net.DialTimeout("unix", path, time.Second)
	if err != nil {
		t.Fatal(err)
	}
	defer c.Close()
	select {
	case peer := <-accepted:
		if peer == nil {
			t.Fatal("listener stopped after rejecting foreign UID")
		}
		peer.Close()
	case <-time.After(time.Second):
		t.Fatal("own UID did not reach acceptor")
	}
}
