<!-- MBOX-BETA52-DOCS -->
> **Historical material, not 1.0.0-beta.5.2 deployment guidance.** Original text, version references, commands and test evidence are preserved. Any “current” statements below refer to the period described there. For 1.0.0-beta.5.2 use [status](BETA52_STATUS.md) and [documentation](README.md). The private APK still identifies as 1.0.0-beta.5.1.

> **1.0.0-beta.5.1 — current context.** The material below is retained as a historical reference, not current compatibility guidance or acceptance evidence. Use [status](BETA5_STATUS.md), [architecture](ARCHITECTURE.md) and [server setup](SERVER_QUICKSTART.md). MBD2 and explicit egress are mandatory; old formats are unsupported. FastCGI HTTP 500 remain unresolved; optional rotation is disabled on the test deployment. Physical leak testing and independent security review are incomplete.

# QUIC DATAGRAM in 1.0.0-beta.4.4: implemented, experimental cryptography

> **Working version: 1.0.0-beta.5.1 (public prerelease, not RC1).** The beta.4.4 text below is historical where it discusses old compatibility, default exit or release status. See [beta.5.1 status](BETA51_STATUS.md) for the current changes, unresolved risks and acceptance gates.


[Русский](ru/BETA44_DATAGRAM_EXPERIMENT.md) · [Architecture](ARCHITECTURE.md) · [Testing](TESTING.md)

**Status:** working field-trial feature, **not** a proposed staging-only lab and not independently audited. A separate authenticated HTTP/3 DATAGRAM lane carries **UDP DATA** of already-open MBox UDP associations. TCP, Noise OPEN, UDP association OPEN/CLOSE, authenticated control and HTTPS remain on reliable streams. Native QUIC and origin communicate over private Unix sockets; REG.RU does not carry these DATAGRAM frames.

A lane is created **only for real UDP traffic**, not merely when a UDP association opens. It uses authenticated attach/accept proofs, encrypted directional datagram records, replay protection and bounded queues. When an idle QUIC datagram connection expires (observed ~30–33 seconds), new UDP traffic uses streams while a new lane attaches. Each successful reattach uses a monotonically increasing authenticated epoch and independently derived AEAD key/nonce domain, preventing reuse of AES-GCM counters. No periodic QUIC PING or background poll is scheduled for this lane. Packet drops are possible from oversize datagrams, unavailable network, setup, MTU and bounded queue pressure; selected packets are not retransmitted through a second path to avoid duplicates.

**Hidden developer UDP routing** (seven taps on MBox title → Diagnostics): `AUTO` (default), `STREAMS only` (disable datagrams), `DATAGRAM only` (no UDP DATA fallback at either endpoint, may drop while the lane is down; HTTPS has no such datagram lane). Changes apply on next VPN connection. TCP and control remain reliable in every mode. The default is the recommended battery-conscious choice.

**Compatibility:** older beta.4.3 clients use conventional reliable MBox streams. The first datagram lane attach preserves the old epoch-0 format; later attaches require rekey-capable beta.4.4 origin and gateway support. Noise/record versions and HTTP subscription versions are separate. The origin must permit the Unix socket and ACL for the gateway user. No provider-wide guarantee of device battery life or physical leak freedom.

**Field evidence 2026-11-21:** Android logs show first ACTIVE → idle fallback after ~30s → new ACTIVE on later deliberate UDP with no Noise session restart. Wi-Fi/mobile handover, airplane mode and screen-off recovery were operator-tested. No controlled current/power measurement, 24h soak, independent crypto review or full Lockdown/packet-capture audit is claimed.

Check: `GO111MODULE=on go test -race ./common/dgram ./common/noise ./client ./server ./relay`; `(cd native-quic && go vet ./... && go test -race -count=1 ./...)`; `python3 -m pytest -q tests`; `python3 tools/check-source-layout.py`. Recheck actual signed APK; not just debug.
