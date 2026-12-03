# MBox security boundaries — beta.5.2

<!-- MBOX-BETA52-DOCS -->
> **1.0.0-beta.5.2 — prerelease candidate.** Android versionCode 14; publication requires final signed APK and acceptance. [Status and release gates](BETA52_STATUS.md).

[Русский](ru/SECURITY.md) · [Architecture](ARCHITECTURE.md) · [Physical test plan](ANDROID_FAIL_CLOSED_TEST_PLAN.md)

**Experimental software, not independently audited.** A passing unit suite, signed APK and CONNECTED do not prove physical no-leak or uninterrupted service.

- Both MBD2 and MBD3 use authenticated Noise with server identity and per-profile secrets. Outer TLS does not replace Noise. MBD3 adds APTCP inside the authenticated carrier. Its logical identity/proof, device/account/egress binding and carrier generation protect lifecycle boundaries; these additions require independent review (#55).
- AUTO fallback MBD2 is a local compatibility policy, not a signed server downgrade instruction. A network adversary who can block MBD3 may trigger the locally permitted fallback. Force MBD3 to prohibit it. Both modes require Noise authentication and unchanged explicit egress. Never disable TLS/authentication to recover.
- 404/410 are not authenticated proof of logical-state loss. The bounded rejection heuristic may abandon a still-existing session; it does not permit unauthenticated traffic.
- VpnService/TUN, HEV and protected/bound carrier sockets are intended to fail closed. Verify Always-on/Lockdown and actual physical IPv4/IPv6/DNS/UDP captures under process failure, boot, handover, offline, sleep and fallback. #30 remains open. Any observed leak blocks publication.
- DATAGRAM uses authenticated epochs and replay protection. UDP is best effort. Queue limits and admission estimates do not establish hard memory bounds in every situation; test overload, peer failures and long churn.
- The ISP observes outer endpoints, timing and sizes; the HTTPS frontend sees request metadata. Origin handles decrypted application traffic. No claim of invisibility, censorship immunity, or anonymous exit routing.
- Publisher certificate and QUIC TLS trust anchors are different. Keep the publisher key outside Git; pin its trusted certificate for release verification. QUIC endpoints/trust come from profiles. Verify certificate expiry/rotation against the live deployment; do not use stale dates in old reports as current evidence.
- Credentials, profile URLs, PSKs, private keys, tokens and raw diagnostics are secrets. Export only sanitized event evidence. No automatic log upload. External egress routing and DNS policy require separate operator review.

See [acceptance](BETA52_STATUS.md), [release checklist](../RELEASE_CHECKLIST.md), [TLS rotation](QUIC_TLS_ROTATION.md) and [camouflage limitations](TRAFFIC_CAMOUFLAGE_LIMITS.md). Report vulnerabilities privately without publishing secrets or user data.

**RC.1 development (#31):** the updater is an explicit, narrowly scoped physical-network exception for public GitHub release metadata and approved APK asset hosts. No application-wide exclusion, routing changes or system Lockdown bypass. See [updater acceptance](RC1_UPDATER.md); physical verification remains mandatory.
