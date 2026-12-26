//go:build !windows

package main

import (
	"errors"
	"net"
	"os"
	"path/filepath"
	"runtime"
	"sync"
	"syscall"

	"github.com/RegSirius06/mbox/common/dgram"
)

// On Android the only application-data listener is a pathname socket in the
// app's private directory. Linux desktop may explicitly use the same local
// security boundary; legacy Linux CLI use retains the configured TCP endpoint.
func listenLocalSOCKS(addr string) (net.Listener, error) {
	if runtime.GOOS == "linux" {
		if path, present := os.LookupEnv("MBOX_DESKTOP_SOCKS_UNIX"); present {
			return listenPrivateSOCKS(path)
		}
	}
	if runtime.GOOS != "android" {
		return net.Listen("tcp", addr)
	}
	return listenPrivateSOCKS(os.Getenv("MBOX_HEV_UNIX"))
}

type privateSOCKSListener struct {
	*net.UnixListener
	lock *os.File
	once sync.Once
	err  error
}

func listenPrivateSOCKS(path string) (net.Listener, error) {
	if !filepath.IsAbs(path) || filepath.Clean(path) != path || len(path) >= 108 {
		return nil, errors.New("invalid private SOCKS socket path")
	}
	parent, err := os.Lstat(filepath.Dir(path))
	if err != nil {
		return nil, err
	}
	st, ok := parent.Sys().(*syscall.Stat_t)
	if !ok || !parent.IsDir() || parent.Mode().Perm() != 0700 || int(st.Uid) != os.Getuid() {
		return nil, errors.New("SOCKS directory must be private and owned by this UID")
	}
	// The lock prevents a new core from unlinking a live predecessor's socket.
	// Never unlink the lock file: it remains the stable inode across restarts.
	lock, err := os.OpenFile(path+".lock", os.O_CREATE|os.O_RDWR|syscall.O_NOFOLLOW|syscall.O_NONBLOCK, 0600)
	if err != nil {
		return nil, err
	}
	keep := false
	defer func() {
		if !keep {
			_ = lock.Close()
		}
	}()
	info, err := lock.Stat()
	if err != nil || !info.Mode().IsRegular() || info.Mode().Perm() != 0600 {
		return nil, errors.New("invalid SOCKS lock file")
	}
	owner, ok := info.Sys().(*syscall.Stat_t)
	if !ok || int(owner.Uid) != os.Getuid() {
		return nil, errors.New("invalid SOCKS lock owner")
	}
	if err := syscall.Flock(int(lock.Fd()), syscall.LOCK_EX|syscall.LOCK_NB); err != nil {
		return nil, errors.New("SOCKS endpoint already owned")
	}
	// Only an owned socket in the private directory may be stale after SIGKILL.
	if info, err := os.Lstat(path); err == nil {
		st, ok := info.Sys().(*syscall.Stat_t)
		if !ok || int(st.Uid) != os.Getuid() || info.Mode()&os.ModeSocket == 0 {
			return nil, errors.New("refusing to replace non-socket SOCKS path")
		}
		// All supported core instances use the lock. Other same-UID programs
		// are in the trusted application boundary and are not supported here.
		if err := os.Remove(path); err != nil {
			return nil, err
		}
	} else if !os.IsNotExist(err) {
		return nil, err
	}
	ln, err := dgram.ListenPrivate(path)
	if err != nil {
		return nil, err
	}
	keep = true
	return &privateSOCKSListener{UnixListener: ln, lock: lock}, nil
}

func (l *privateSOCKSListener) Accept() (net.Conn, error) {
	for {
		c, err := l.AcceptUnix()
		if err != nil {
			return nil, err
		}
		if sameSocketUID(c) {
			return c, nil
		}
		_ = c.Close()
	}
}

func sameSocketUID(c *net.UnixConn) bool {
	raw, err := c.SyscallConn()
	if err != nil {
		return false
	}
	var cred *syscall.Ucred
	var sockErr error
	err = raw.Control(func(fd uintptr) {
		cred, sockErr = syscall.GetsockoptUcred(int(fd), syscall.SOL_SOCKET, syscall.SO_PEERCRED)
	})
	return err == nil && sockErr == nil && cred != nil && cred.Uid == uint32(os.Getuid())
}

func (l *privateSOCKSListener) Close() error {
	l.once.Do(func() {
		l.err = l.UnixListener.Close()
		_ = l.lock.Close()
	})
	return l.err
}
