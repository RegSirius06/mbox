//go:build !windows

package main

import (
	"errors"
	"fmt"
	"net"
	"syscall"
	"time"
)

func protectPacketSocket(packet *net.UDPConn, path, token string) error {
	if path == "" || len(token) < 32 {
		return errors.New("QUIC physical-network protection is required")
	}
	raw, err := packet.SyscallConn()
	if err != nil {
		return err
	}
	fd := -1
	if err := raw.Control(func(original uintptr) {
		fd, err = syscall.Dup(int(original))
	}); err != nil {
		return err
	}
	if err != nil {
		return err
	}
	if fd < 0 {
		return errors.New("cannot duplicate QUIC UDP socket")
	}
	defer syscall.Close(fd)

	// @name is an Android abstract local socket. Its server authenticates UID
	// and the unpredictable session token before binding the supplied FD.
	conn, err := net.DialUnix("unix", nil, &net.UnixAddr{Name: path, Net: "unix"})
	if err != nil {
		return fmt.Errorf("QUIC protection bridge: %w", err)
	}
	defer conn.Close()
	_ = conn.SetDeadline(time.Now().Add(5 * time.Second))
	n, _, err := conn.WriteMsgUnix([]byte(token), syscall.UnixRights(fd), nil)
	if err != nil {
		return err
	}
	if n != len(token) {
		return errors.New("incomplete QUIC protection token")
	}
	var ack [1]byte
	n, err = conn.Read(ack[:])
	if err != nil {
		return err
	}
	if n != 1 {
		return errors.New("missing QUIC socket protection response")
	}
	if ack[0] != 0 {
		return errors.New("physical network rejected QUIC socket")
	}
	return nil
}
