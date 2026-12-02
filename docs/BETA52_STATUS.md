# MBox 1.0.0-beta.5.2 — acceptance checkpoint

<!-- MBOX-BETA52-DOCS -->
> **Preparing 1.0.0-beta.5.2.** Target public versionCode 14. The current private build still identifies as 1.0.0-beta.5.1 (versionCode 13); do not publish it as 5.2. [Status and release gates](BETA52_STATUS.md).

[Русский](ru/BETA52_STATUS.md) · [Release checklist](../RELEASE_CHECKLIST.md) · [Issues](https://github.com/RegSirius06/mbox/milestone/3)

## Scope

Stabilization prerelease, not RC or stable 1.0.0. The baseline for this documentation is client commit `9a020e908702eca4c31deb0ad2cdb90770956514`, 2 December 2026. Public beta.5.1 remains the last published release at this checkpoint. The private candidate deliberately retains its versionName and signer for in-place testing. Release identity, resource instrumentation removal and a fresh signed build are still pending (#59).

MBD3 integrates the pinned upstream APTCP v1.1.0 (`3875fadcdd8437632763b52870ae902854b75e26`, Apache-2.0) without replacing Noise. Android protocol AUTO selects MBD3 first; MBD2 remains available as a compatibility fallback and manual mode. Both can coexist on an enabled Origin. Server support for MBD3 must be explicitly enabled; do not assume an old beta.5.1 Origin speaks MBD3. See [integration](BETA52_MBD3_INTEGRATION.md), [stabilization](BETA52_STABILIZATION.md) and [migration](BETA52_MIGRATION.md).

## Evidence, 2 December 2026

| Check | Evidence | Result / limitation |
|---|---|---|
| Go client/server race tests | Maintainer terminal at the baseline | Passed |
| MBD3 HTTP E2E, gateways + UDP, three runs | Six carrier changes, same application TCP/APTCP session and UDP association; existing MBD2 TCP survived | Passed; protected adapter doubles, not real Android QUIC/Cronet |
| Python suite | 450 passed after updating four static contract assertions | Passed |
| GitHub CI | go-test, go-race, fuzz-smoke, python, secret-scan, native-quic, android | Seven successes; long-transport skipped |
| APK | Maintainer build and in-place installation | Private versionCode 13 only, not the public artifact |
| Origin service restart | Server closed both old logical sessions; new core on phone, three OPEN 404, local resume rejection budget, new APTCP binding, verified QUIC | Passed once in real deployment; 6.276 s from CARRIER_LOST to CONNECTED; no STOP/START or TUN close in that interval |
| Full VPS reboot | Maintainer reports automatic reconnection | Reported passed; no new paired reboot logs or timing available |

Restart trace (UTC, 2 December): `15:27:42.283` CARRIER_LOST; `15:27:46.259` RESUME_REJECT_BUDGET; `15:27:47.860` CORE_STARTED_MBD3; `15:27:48.373` APTCP_BOUND; `15:27:48.559` CONNECTED. This is control-plane recovery timing, not a measured application-traffic outage or SLA. Old TCP connections cannot survive destruction of the Origin's logical state. A core fatal exit during this recovery is expected and is not the former permanent terminal failure.

## Remaining acceptance

- #57: repeat after prolonged outage and while Android sleeps; collect useful-traffic timing. #58: demonstrate AUTO falling back to MBD2 on an Origin with MBD3 unavailable, forced MBD3 refusing fallback, and unchanged egress/authentication. These issues are implemented, not automatically closed.
- #33, #35, #36, #54: verify usable traffic, physical network transitions, sleep/Doze, whitelist HTTPS and QUIC failback on multiple devices. Previous field logs included prolonged stalls; the new policy needs a comparable soak.
- #29: matched battery/CPU tests; device-wide power counters and resource samples do not prove app energy consumption. #30: physical IPv4/IPv6/DNS/UDP captures, Always-on/Lockdown and failure cases. Treat leaks as publication blockers.
- #28/#41: REG.RU FastCGI HTTP 500 and provider resource limits unresolved. Do not equate transport verification with working exit routing. The operator separately observed an unhealthy Denmark HY2 cascade while Kazakhstan remained functional; no MBox protocol fix or egress replacement is claimed.
- #31/#32: updater/profile retention, clean install, upgrade/rollback and deployment verification. #59: remove temporary active resource samplers (keep bounded passive event journal), update all actual release identity gates, sign with original signer, verify final CI and APK, obtain owner approval before publishing.
- #55: independent security review remains a requirement before stable 1.0.0; do not advertise this beta as independently audited.

Historical evidence: [beta.5.1 checkpoint](BETA51_STATUS.md). Do not use prior-beta reports as new acceptance results.
