<!-- MBOX-BETA52-DOCS -->
> **Preparing 1.0.0-beta.5.2.** Target public versionCode 14. The current private build still identifies as 1.0.0-beta.5.1 (versionCode 13); do not publish it as 5.2. [Status and release gates](../docs/BETA52_STATUS.md).

The gateway remains the physical QUIC/HTTP3 carrier for both protocols; APTCP logical state is owned by client/Origin, not the gateway. Client stabilization patch 8 does not require a separate gateway upgrade. Verify actual compatibility and TLS.

**1.0.0-beta.5.1:** native QUIC supports a separate on-demand UDP DATAGRAM lane, idle close/reattach with origin authenticated epochs and no persistent DATAGRAM keepalive. This is distinct from reliable HTTP/3 streams used for TCP and control. See [DATAGRAM documentation](../docs/BETA44_DATAGRAM_EXPERIMENT.md).

# MBox native QUIC / HTTP3 — 1.0.0-beta.5.1

[Русский](README.ru.md) · [Android](../docs/GETTING_STARTED.md) · [TLS rotation](../docs/QUIC_TLS_ROTATION.md)

The native QUIC module implements **HTTP/3 over UDP** for existing authenticated MBox HTTP/Noise records. The Android gateway exposes a private Unix HTTP socket to the local Go core and obtains protected outbound UDP sockets from the Android broker. Application UDP may use the separate authenticated DATAGRAM lane or reliable streams; see UDP AUTO/diagnostic modes.

- `serve`: additional VPS QUIC listener, path allowlist, signed authenticated forwarding to loopback origin. Deployment requires an operator's separate authorization; beta.5.1 does not require replacing the existing beta.5 gateway.
- `client`: protected UDP to numeric IPv4 endpoint configured per profile; standard TLS 1.3 + X.509 chain, expiry and endpoint IP SAN checks; no `InsecureSkipVerify`.
- QUIC availability is **not** evidence of MBox session health. The Go core verifies an authenticated Noise ping/pong. Auto may fall back to Cronet HTTPS with an application-flow reset.

```bash
cd native-quic
go vet ./...
go test -race -count=1 ./...
```

For operator TLS CA/leaf trust, rollback, and test migration use [the runbook](../docs/QUIC_TLS_ROTATION.md). Existing beta.4 signed-leaf profiles may need an authenticated one-time reimport before the December 7, 2026 expiry. The operator must not enable the renewal timer automatically while reviewing a client release.
