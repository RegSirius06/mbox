//go:build !windows

package main

import (
	"encoding/hex"
	"errors"
	"io"
	"os"
	"strings"
	"syscall"
)

func readSecret(path string) ([]byte, error) {
	if path == "" {
		return nil, errors.New("origin HMAC secret required")
	}
	f, err := os.OpenFile(path, os.O_RDONLY|syscall.O_NOFOLLOW, 0)
	if err != nil {
		return nil, err
	}
	defer f.Close()
	info, err := f.Stat()
	if err != nil {
		return nil, err
	}
	// Match mboxctl and mbox-server: root:mbox 0640 is an intentional
	// permission model. Deny group write/execute and any other access.
	if !info.Mode().IsRegular() || info.Mode().Perm()&0o037 != 0 {
		return nil, errors.New("origin HMAC key must be regular; group write/execute and other access forbidden")
	}
	b, err := io.ReadAll(io.LimitReader(f, 129))
	if err != nil {
		return nil, err
	}
	k, err := hex.DecodeString(strings.TrimSpace(string(b)))
	if err != nil || len(k) != 32 {
		return nil, errors.New("invalid origin HMAC key")
	}
	return k, nil
}
