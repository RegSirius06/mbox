package main

import (
	"errors"
	"net"
)

// Never acknowledge a requested protection operation without a broker.
func protectPacketSocket(*net.UDPConn, string, string) error {
	return errors.New("Android socket protection is unavailable on Windows")
}
func readSecret(string) ([]byte, error) {
	return nil, errors.New("Origin key permissions are unsupported on Windows")
}
