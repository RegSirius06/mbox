<!-- MBOX-BETA52-DOCS -->
> **Historical material, not 1.0.0-beta.5.2 deployment guidance.** Original text, version references, commands and test evidence are preserved. Any “current” statements below refer to the period described there. For 1.0.0-beta.5.2 use [status](../../docs/BETA52_STATUS.md) and [documentation](../../docs/README.md). The private APK still identifies as 1.0.0-beta.5.1.

# MBD3 / APTCP: first loopback integration experiment (#49)

This is a local development test module, not a second deployed MBox server.
MBD2, Android release builds and install.sh remain unchanged. No public
listener, credentials, Noise, QUIC or HTTPS are involved in this experiment.

Upstream: https://github.com/Doctorgth/ptcp_go, Apache-2.0,
commit `3875fadcdd8437632763b52870ae902854b75e26` (no fork).

From the repository root, initialize the pinned dependency and copy its
actual license into the repository before committing:

```sh
(cd lab/aptcp && go get github.com/Doctorgth/ptcp_go@3875fadcdd8437632763b52870ae902854b75e26 && go mod tidy && go mod verify)
moddir=$(cd lab/aptcp && go list -m -f '{{.Dir}}' github.com/Doctorgth/ptcp_go)
test -f "$moddir/LICENSE" && cp "$moddir/LICENSE" THIRD_PARTY_LICENSES/ptcp_go-Apache-2.0.txt
```

Run from `lab/aptcp`:

```sh
go test -race -v -count=3 -timeout=90s ./...
GOOS=android GOARCH=arm64 CGO_ENABLED=0 go build ./...
GOOS=android GOARCH=arm64 CGO_ENABLED=0 go build github.com/Doctorgth/ptcp_go
```

The bridge owns only physical connections. A nil carrier prevents external
dials, cancels pending carrier establishment and closes the old stream.
APTCP still owns local retry/expiry. No attempt is made to pause its internal
clock or goroutine. Each non-nil carrier must provide a context-cancelable
establishment and an ordered full-duplex stream with reliable Close semantics.
This bridge is intentionally single-session and is not an Origin multiplexer.

Tests exercise two real loopback TCP carriers and an offline interval; they
are not evidence for actual QUIC/HTTPS, Android sleep, security or production
readiness. The APTCP object, server socket and session ID must remain the same
across both handovers; queued bytes must arrive in order without duplicates.
Expiry is tested separately. Next: upstream tests, buffer/backpressure and
shutdown characterization, then authenticated HTTP carrier integration.

## Offline policy (beta.5.2)

Reuse Android `UnderlyingNetworkMonitor` and its event-based
`awaitUsableNetwork()`. Do not require `NET_CAPABILITY_VALIDATED` to allow a
carrier attempt. When no eligible physical network remains, stop the carrier
and close the APTCP client, then wait for the OS network-available event. No
active recovery budget or new external probes while offline. A new client
and new logical session are required when the network returns; old TCP
connections cannot survive this explicit Close. The origin may retain the
old session until expiry; enforce quotas and authenticated replacement.
When an eligible network remains during QUIC/HTTPS or Wi-Fi/mobile handover,
keep APTCP alive and replace only its physical carrier. Never conflate the
two paths. This policy has not yet been wired into Android or production.

`TestAPTCPExplicitOfflineRestart` exercises the full-close path locally.
`TestAPTCPBufferLimitCharacterization` records the upstream buffer threshold
behavior and verifies that the accepted data is delivered after reconnect;
it is not proof of a strict memory cap. Run with `-v` to see the observation.
