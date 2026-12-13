# MBox native QUIC / HTTP3 — RC2 transport component

[Русский](README.ru.md) · [Android](../android/README.md) · [Architecture](../docs/ARCHITECTURE.md) · [UDP](../docs/UDP.md)


The native QUIC module provides HTTP/3 over UDP for authenticated MBox records. It is an outer physical carrier, not the logical MBD3 session owner. The logical APTCP session and recovery decisions belong to the client/Origin MBD3 layer.

## Runtime roles

- `serve`: optional VPS QUIC listener with path allowlisting and authenticated forwarding to the configured Origin endpoint. Deployment and TLS trust are operator-controlled.
- Android gateway: exposes a private Unix HTTP socket to the local Go core and obtains protected outbound UDP sockets through the Android networking layer.
- Client core: verifies authenticated Noise/MBD3 liveness. A successful QUIC handshake alone does not mean the logical MBox session is healthy.

TCP and control use reliable HTTP/3 streams. Application UDP may use the separate authenticated DATAGRAM lane or a reliable stream path, depending on the selected mode. DATAGRAM is best-effort and can be unavailable; strict DATAGRAM mode may drop UDP. There is no direct physical UDP bypass.

## Checks

```bash
cd native-quic
go vet ./...
go test -race -count=1 ./...
```

Use the current [RC2 architecture](../docs/ARCHITECTURE.md), [UDP guide](../docs/UDP.md) and [TLS runbook](../docs/QUIC_TLS_ROTATION.md). The TLS runbook contains historical deployment context; verify certificates, CA/leaf trust and live gateway configuration on the actual host before operating it.
