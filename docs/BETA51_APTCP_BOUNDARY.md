<!-- MBOX-BETA52-DOCS -->
> **Historical material, not 1.0.0-beta.5.2 deployment guidance.** Original text, version references, commands and test evidence are preserved. Any “current” statements below refer to the period described there. For 1.0.0-beta.5.2 use [status](BETA52_STATUS.md) and [documentation](README.md). The private APK still identifies as 1.0.0-beta.5.1.

# Session / transport boundary for beta.5.2 / beta.6

This describes the beta.5.1 implementation, not a new protocol. Preserve the
beta.5 wire format; do not introduce a second session protocol in this release.

| Current component | Owns | beta.6 consideration |
| --- | --- | --- |
| Android `MBoxVpnService` | TUN, HEV, process startup/termination, protected physical network, verification | Keep VPN lifetime separate from carrier lifetime. Do not kill the logical session just to switch carrier. |
| `TransportPolicy`, `QuicFailback`, `UnderlyingNetworkMonitor` | Carrier choice, cooldown, physical network generation | Preserve selection independently of logical session recovery. |
| `CronetBridge`, `QuicLabTransport`, `client/network.go`, `client/http_transport.go` | Protected HTTPS/QUIC transport and HTTP requests | Treat as replaceable carrier adapters; do not let local socket readiness masquerade as remote authentication. |
| `client/main.go`, `client/core_lifecycle.go` | Core startup, local SOCKS accept, terminal result | Existing supervisor boundary. In beta.6, a carrier outage must not be a terminal logical-session result. |
| `client/session.go`, `client/types.go`, `client/crypto.go` | Authenticated Noise OPEN, session identity, session failure | Inventory what APTCP can replace; Noise authenticity must not be silently removed. |
| `client/uplink.go`, `client/downlink.go`, `server/http_transport.go`, `server/session.go` | Bounded UP queue, signed sequence/ACK, replay, deduplication, session admission | Choose one owner of reliability and retransmission in beta.6. Avoid nested unbounded buffers or independently racing reconnect mechanisms. |
| `client/streams.go`, `client/flow.go`, `server/streams.go`, `common/flowctl` | Logical streams, SOCKS, credit, queue limits | Preserve per-flow isolation, ordering and fairness. Reliable TCP continuity must be measured, not inferred from carrier reconnect. |
| `client/datagram_lane.go`, `server/datagram_lane.go`, `common/dgram`, `common/udpwire` | Lossy authenticated UDP path, monotonic epochs and bounded queues | Keep UDP semantics separate; a reliable stream alone is not a DATAGRAM replacement. |

## Compatibility constraint

`server/session.go:registerSession` supersedes an existing authenticated
session for the same account/device during OPEN. A second full MBox OPEN used
as a probe can therefore destroy the live session on a beta.5 origin; a
fabricated device identity can consume a user's real session quota and is not
a safe workaround. Keep the existing non-destructive HTTP/3 reachability
probe, then require a fresh authenticated MBox heartbeat for CONNECTED.
The remaining full parallel authenticated race is not implemented. Revisit
with an explicitly agreed compatible capability or the beta.6 architecture;
do not call HTTP/3 reachability an authenticated MBox probe.

## Minimal integration experiment (after beta.5.1)

Review `https://github.com/Doctorgth/ptcp_go` at a pinned revision. Test its
Go library, session expiry, reconnect behavior, buffer bounds and cancellation
in isolation. A local TCP bridge is an acceptable first experiment; it must
signal loss of its physical carrier so a logical transport can reconnect.
Do not assume the library implements UDP or makes Noise unnecessary.

Gate the next architecture on bidirectional data transfer across an actual
QUIC -> HTTPS -> QUIC handover, preserving a logical session and TCP streams,
with loss/duplication/reordering, simultaneous flows, memory bounds, cancellation,
network loss, prolonged sleep and separate UDP verification. Compare against
beta.5.1 measurements and keep production deployment outside the experiment.

## Maintenance and transport race acceptance

Keep a maintained beta.5.x branch using MBD2. After publishing beta.5.1,
start a beta.5.2 development branch from its tested commit with an independent
MBD3/APTCP Lab experiment, retaining MBD2 as the production default. Do not
require production to adopt MBD3 until acceptance. Beta.6 is the intended
MBD3-only release after an explicit migration decision. Backport confirmed
stability fixes in either direction when applicable. An initial three-hour device smoke test is a development gate,
not evidence of long-sleep, power, or physical leak acceptance.

08 implements concurrent protected H3 and HTTPS HEAD reachability checks
on awake AUTO recovery, not concurrent authenticated sessions. The first
reachable carrier is selected for the single Noise OPEN; a late QUIC result
can request the existing failback after HTTPS verification. The checks are
bounded, canceled on network changes, and throttled on repeated losses.

Desired full AUTO: first authenticated usable candidate serves traffic, QUIC
gets preference if it subsequently becomes ready. A replacement must not
invalidate the currently serving session before promotion. Old MBD2 cannot
safely run two same-device OPENs; do not bypass admission with fake identities.
Implement the full race with explicit session/activation semantics on staging
rather than falsely claiming it from an H3-only reachability test. Beta.6 may
use a new wire format (provisionally MBD3), but removal of MBD2 is a separate
migration decision, not a prerequisite for the isolated experiment.
