<!-- MBOX-BETA52-DOCS -->
> **Preparing 1.0.0-beta.5.2.** Target public versionCode 14. The current private build still identifies as 1.0.0-beta.5.1 (versionCode 13); do not publish it as 5.2. [Status and release gates](BETA52_STATUS.md).

Current baseline passed a real Origin restart and owner-reported VPS reboot; whitelist comfort and post-sleep recovery remain acceptance targets. Prior network observations are historical, not carrier-wide benchmarks.

> Earlier examples and observations below belong to their described version; verify against current architecture and actual deployment.

> **beta.4.4 additions:** an operator has tested QUIC DATAGRAM idle sleep/reattach, physical-network handovers and recovery, plus DK/KZ country exits and beta.4.3 legacy default compatibility. These are deployment-specific reports, **not** a carrier-wide throughput or power benchmark; the beta.4.1 observations below are historical.

# Network compatibility — 1.0.0-beta.5.1

[Русский](ru/NETWORK_COMPATIBILITY.md) · [Testing](TESTING.md)

These are **deployment-specific observations**, not guarantees for every carrier, network, DNS or mobile plan.

| Source | Scenario | Evidence |
|---|---|---|
| beta.4 maintainer debug tests | QUIC over unrestricted Wi-Fi, HTTPS/Cronet on restricted MTS/MegaFon, Telegram | Historical maintainer observations, not beta.4.1 acceptance |
| beta.4.1 maintainer report | Normal connect, screen-off idle, underlying-network handover, total network outage, Auto | Reported passed (5/5); device model, operator, elapsed time, precise fallback condition and log unavailable |
| beta.4.1 final production-signed APK | Same complete matrix, T2/Tele2 on second phone, physical leak capture, long soak | Not yet verified |

On 1 December, beta.5.1 short device tests confirmed QUIC, HTTPS YouTube (including temporary HTTP 500), Telegram DATAGRAM and automatic transport recovery. The log shows HTTPS verification followed by automatic QUIC failback. Sustained tests and controlled UDP blocking with reachable HTTPS remain open. See [status](BETA51_STATUS.md).

Auto *being selected* does not prove QUIC→HTTPS fallback unless UDP was blocked and HTTPS remained reachable. QUIC direct VPS uses UDP and never goes through the REG.RU frontend. HTTPS uses Cronet HTTP/2 and can traverse shared hosting. Preserve sanitized stage logs and conditions when filing issues; never publish a full `mbox://` link.
