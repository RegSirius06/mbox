# sing-box routing handoff — beta.5.2

<!-- MBOX-BETA52-DOCS -->
> **1.0.0-beta.5.2 — prerelease candidate.** Android versionCode 14; publication requires final signed APK and acceptance. [Status and release gates](BETA52_STATUS.md).

[Русский](ru/SINGBOX.md) · [Architecture](ARCHITECTURE.md)

MBox validates an explicit allowlisted `egress_id` and hands TCP/UDP to the associated local SOCKS5. A typical sing-box `mixed` inbound is bound to loopback (for example `127.0.0.1:2080`); do not expose it publicly. Exit routing and inter-server transports (Hysteria2, VLESS, etc.) are external infrastructure. MBD3 carrier recovery preserves the selected exit; MBD2 fallback does not select another country.

If CONNECTED but useful traffic fails, test the local SOCKS egress, outbound logs, DNS and remote egress independently; compare authorized routes. Back up configurations and validate an isolated candidate before switching an existing route. Do not introduce a direct fallback that violates intended egress/DNS policy. The sample `examples/sing-box-router.json` must be checked against the installed sing-box version. One failed exit does not prove a MBox protocol failure.
