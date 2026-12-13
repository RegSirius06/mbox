> **Historical record — not an RC2 runbook.** This page preserves the design, commands and evidence from the named beta/RC1 period. For current operation use the [MBox RC2 documentation](README.md) and [RC2 acceptance status](STATUS.md).

# MBD3 integration boundary — beta.5.2



<!-- MBOX-BETA52-DOCS -->

[Acceptance](BETA52_STATUS.md) · [Architecture](ARCHITECTURE.md) · [Stabilization](BETA52_STABILIZATION.md)

## Implementation at the stabilization baseline

- Root Go module; native-quic and common/dgram, common/originauth retain their modules. Upstream APTCP v1.1.0 (`3875fadcdd8437632763b52870ae902854b75e26`), Apache-2.0, used through a local loopback bridge; no rewritten upstream implementation.
- MBD2 OPEN/reply retained. MBD3 authenticated OPEN selects a separate mode and includes MBD3 in the reply. Android protocol AUTO now prefers MBD3 and can try MBD2 after three failed fresh core starts; manual modes prohibit fallback. Standalone Go/server defaults must not be inferred from Android defaults.
- Logical mux → one APTCP session → loopback bridge → Noise HTTP carrier → server-local APTCP → logical mux → configured SOCKS egress. APTCP binding uses a domain-separated proof of the Noise control key and APTCP session ID. No new public listener.
- Server configuration: `[server] legacy_mbd2_enabled=true`, `mbd3_enabled=false` by default, `aptcp_buffer_bytes=5242880`; rendered into the transport object. Direct JSON uses identical keys. Changes require approved sync/restart and staging validation. Explicitly enable MBD3 only after checking deployment; keep MBD2 while old clients remain.
- Client core `transport.protocol=MBD3` or `MBOX_PROTOCOL=MBD3`; Android sets the local protocol selection independently. Buffer setting `transport.aptcp_buffer_bytes` (65536..5242880). APTCP retention 35 min, with separately bounded recovery and initial binding. Global admission reserves estimated buffers; upstream soft thresholds are not a proven hard memory bound or local-adversary resistance.

## Independent carrier lifecycle

Logical Origin state is registered separately from physical carriers and consumes a session admission slot. Replacement OPEN carries the logical root identity and domain-separated proof within Noise. Origin verifies account, auth handle, PSK hash, device, route and resolved egress. Generations cannot move backwards. Authenticated DETACH closes only the physical carrier; CLOSE on active carrier closes the logical Origin. A fresh same-identity session replaces an old one after successful binding. State is in memory; Origin restart destroys it.

MBD3 reads an app-private atomic descriptor of protected Cronet and QUIC gateways; no direct networking fallback. AUTO races independent stateless authenticated preflights; winner alone opens/resumes a carrier. On physical network change Android refreshes gateways; complete physical offline closes the core and uses the existing event-driven network wait. Recovery preserves APTCP while possible. Two separated successful QUIC checks plus final preflight and adaptive cooldown govern failback; a planned switch may still interrupt traffic.

The local three-rejection budget after successful authenticated preflight is a heuristic, not a signed negative response. General recovery has five windows with pauses and an elapsed-time guard. Existing Android supervisor creates a fresh session if recovery is exhausted. No new wire extension or server/relay change was made by the stabilization patch. See the [policy and test boundaries](BETA52_STABILIZATION.md).

## UDP

Association OPEN/READY/CLOSE stay in reliable logical mux; packet payload is sent only through the active physical Noise carrier, via authenticated QUIC DATAGRAM or stream fallback. No UDP payload is written to APTCP. A carrier replacement can preserve HEV/SOCKS5 association but lose/reorder packets in flight. New DATAGRAM attachment uses a new physical SID, fresh keys and epoch; strict DATAGRAM mode does not silently use streams. Existing association idle/rate/quota rules apply. Physical offline terminates the whole logical session.

## Acceptance and resource evidence

Run `go mod verify`, module-specific tests and `MBOX_MBD3_E2E=1 MBOX_MBD3_GATEWAYS=1 MBOX_MBD3_UDP=1 go test -race -run '^TestMBD3HTTPBothProtocols$' -timeout=3m ./server`. E2E uses real client subprocess, HTTP and SOCKS echo with protected adapter doubles; it does not certify real Android QUIC/Cronet, frontend HMAC integration or every released historical binary. See [acceptance](BETA52_STATUS.md).

The bounded local event journal records build, VPN/TUN/core lifecycle, APTCP binding, carrier loss/resume, elapsed recovery, windows/pauses and authenticated path/generation changes. CARRIER_RESUMED means logical probe success; PATH_VERIFIED also requires matching current Android gateway. CORE_LOG_END alone is not proof of a crash. Repeated health checks are not events.

Private acceptance recorded five-minute app PSS, native RSS/peak RSS, cumulative CPU and device-wide battery data. These are historical observations, not app energy measurements. The release removes active periodic resource sampling; bounded passive Event Log and connection diagnostics remain.
