package dgram

import (
	"errors"
	"net"
)

// Windows Unix-domain sockets do not provide the POSIX ownership/mode
// invariant used by the Linux/Android listener. Do not silently replace the
// private endpoint with an unauthenticated loopback TCP listener. A Windows
// IPC implementation with an explicit security descriptor is required.
func ListenPrivate(path string) (*net.UnixListener, error) {
	return nil, errors.New("private datagram IPC is not implemented on Windows")
}
