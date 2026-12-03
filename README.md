# MBox — self-hosted Android VPN over QUIC and HTTPS

> Development branch: [RC.1 MBD3-only migration and acceptance](docs/RC1_MBD3_ONLY.md). The beta.5.2 release notes below describe the published beta.

<!-- MBOX-BETA52-DOCS -->
> **1.0.0-beta.5.2 — prerelease candidate.** Android versionCode 14; publication requires final signed APK and acceptance. [Status and release gates](docs/BETA52_STATUS.md).

[Русский](README.ru.md) · [Android](docs/GETTING_STARTED.md) · [Server](docs/SERVER_QUICKSTART.md) · [Documentation](docs/README.md) · [Changelog](CHANGELOG.md)

Android 10+, ARM64, `io.mbox.android`. Published signed APKs are available from [GitHub Releases](https://github.com/RegSirius06/mbox/releases). No VPN account is bundled. The release identity is 1.0.0-beta.5.2, versionCode 14.

```text
Android/TUN → HEV → Go core → MBD3/APTCP or MBD2
                 → Noise → QUIC/HTTP3 or HTTPS/Cronet (+ FastCGI)
                 → Origin → allowlisted SOCKS5 exit
```

## Features

- MBD3: one logical APTCP session above the authenticated Noise carrier; ordinary QUIC/HTTPS replacement can preserve established TCP streams and UDP associations. No multipath or zero-outage guarantee.
- Transport AUTO and protocol AUTO are separate. Protected authenticated candidate preflight, one selected carrier, adaptive QUIC cooldown (30/60/120/300 s with jitter) and two separated successful checks before failback plus final preflight. HTTPS remains the preference during QUIC cooldown where applicable.
- Recovery: three consecutive rejected RESUMEs (404/410 after authenticated preflight) trigger a local budget decision to try a fresh MBD3 session. This is not authenticated proof of logical-session loss. General recovery has five windows and a 28 min 40 s target elapsed budget, subject to Android scheduling; full physical offline waits for network events instead. Active health checks wake on outer error/new traffic; 10 s active probe interval and 10 s timeout are policy parameters, not SLA.
- Protocol AUTO: after three failed fresh MBD3 core starts on an awake, unchanged network, try MBD2 using the same profile/egress and Noise authentication. No deliberate interruption of healthy sessions to switch protocol. Manual MBD3 or MBD2 excludes protocol fallback. Manual QUIC/HTTPS excludes transport fallback.
- UDP: association control stays in the reliable logical mux; packet payload is sent on the active carrier, using authenticated QUIC DATAGRAM or STREAMS fallback. In-flight UDP can be lost/reordered. Strict DATAGRAM mode may drop UDP; no physical-network UDP bypass.
- Shared Origin supports old MBD2 clients when enabled; MBD3 requires an enabled compatible Origin. Subscription v2, explicit `egress_id`, authenticated control, same application ID and publisher signing identity remain. MBD1 and pre-beta.5 wire formats are unsupported.
- Android: existing profiles/subscriptions, EN/RU UI, manual local Event Log export, update dialog and signed VPN-only APK download retained. Temporary periodic CPU/RAM/battery instrumentation has been removed; passive event and connection diagnostics remain. The home footer displays the installed APK version and release type (Alpha/Beta/RC/Stable/Lab), without a network request.

## Getting started

Install in place with the original signer; import an administrator-issued `mbox://` profile or secret HTTPS subscription, choose a profile and connect. Protocol and transport AUTO are recommended. Subscription v1 is no longer served; use v2. MBD1 is unsupported.

## Known limitations

REG.RU FastCGI HTTP 500, CPU/worker quotas and HTTPS comfort during restrictive networks remain open. No guarantee of uninterrupted application traffic or universal network availability. An unavailable SOCKS egress is not cured by a transport or protocol change. Physical leak/Lockdown, long sleep, matched power measurements and independent security review remain incomplete. See the acceptance checkpoint.

[Release notes](RELEASE_NOTES.md) · [Checklist](RELEASE_CHECKLIST.md) · [Migration](docs/BETA52_MIGRATION.md) · [Issues](https://github.com/RegSirius06/mbox/issues) · [Contributing](CONTRIBUTING.md). Never publish credentials, secret subscriptions, keys or raw logs.
