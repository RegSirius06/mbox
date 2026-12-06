# MBox — self-hosted Android VPN over QUIC and HTTPS

<!-- MBOX-RC1-DOCS -->
> **1.0.0-rc.1 — release candidate in preparation (not published).** Android versionCode 15; publication requires final signed APK and acceptance. [Status and release gates](docs/STATUS.md).

[Русский](README.ru.md) · [Android](docs/GETTING_STARTED.md) · [Server](docs/SERVER_QUICKSTART.md) · [Documentation](docs/README.md) · [Changelog](CHANGELOG.md)

[Origin handbook](docs/ORIGIN_OPERATIONS.md) · [mboxctl commands](docs/MBOXCTL_REFERENCE.md) · [Tools](docs/TOOLS_REFERENCE.md) · [Security in plain language](security/README.md)

**Breaking change from beta:** RC.1 hardens the cryptographic protocol. Upgrade Origin and client together; MBD3 support in beta.5.2 is not sufficient. Preserve profiles and keys. See [migration](docs/RC1_MBD3_ONLY.md).

Android 10+, ARM64, `io.mbox.android`. Published signed APKs are available from [GitHub Releases](https://github.com/RegSirius06/mbox/releases). No VPN account is bundled. The release identity is 1.0.0-rc.1, versionCode 15.

```text
Android/TUN → HEV → Go core → MBD3/APTCP
                 → Noise → QUIC/HTTP3 or HTTPS/Cronet (+ FastCGI)
                 → Origin → allowlisted SOCKS5 exit
```

## Features

- MBD3: one logical APTCP session above the authenticated Noise carrier; ordinary QUIC/HTTPS replacement can preserve established TCP streams and UDP associations. No multipath or zero-outage guarantee.
- Transport AUTO races available protected QUIC/HTTPS candidates at initial selection and recovery, even during QUIC cooldown. Only the first authenticated winner opens a carrier. Adaptive QUIC cooldown (30/60/120/300 s with jitter), two separated successful checks and final preflight govern promotion from healthy HTTPS; scheduled failback is disabled while Android sleeps.
- Recovery: three consecutive rejected RESUMEs (404/410 after authenticated preflight) trigger a local budget decision to try a fresh MBD3 session. This is not authenticated proof of logical-session loss. General recovery has five windows and a 28 min 40 s target elapsed budget, subject to Android scheduling; full physical offline waits for network events instead. Active health checks wake on outer error/new traffic; 10 s active probe interval and 10 s timeout are policy parameters, not SLA.
- MBD3 is mandatory; MBD2 fallback and protocol selection removed. Manual QUIC/HTTPS excludes transport fallback.
- UDP: association control stays in the reliable logical mux; packet payload is sent on the active carrier, using authenticated QUIC DATAGRAM or STREAMS fallback. In-flight UDP can be lost/reordered. Strict DATAGRAM mode may drop UDP; no physical-network UDP bypass.
- Origin requires MBD3. MBD1/MBD2 OPEN is rejected. Subscription v2, explicit `egress_id`, authenticated control, application ID and publisher signing identity remain.
- Android: existing profiles/subscriptions, EN/RU UI, manual local Event Log export, direct physical-network updater and signed APK verification retained; Android Lockdown blocks direct updates. Temporary periodic CPU/RAM/battery instrumentation has been removed; passive event and connection diagnostics remain. The home footer displays the installed APK version and release type (Alpha/Beta/RC/Stable/Lab), without a network request.

## Getting started

Install in place with the original signer; import an administrator-issued `mbox://` profile or secret HTTPS subscription, choose a profile and connect. Transport AUTO is recommended. Subscription v1 is no longer served; use v2. MBD1 is unsupported.

## Known limitations

REG.RU FastCGI HTTP 500, CPU/worker quotas and HTTPS comfort during restrictive networks remain open. No guarantee of uninterrupted application traffic or universal network availability. An unavailable SOCKS egress is not cured by a transport or protocol change. Physical leak/Lockdown, long sleep, matched power measurements and independent security review remain incomplete. See the acceptance checkpoint.

[Release notes](RELEASE_NOTES.md) · [Checklist](RELEASE_CHECKLIST.md) · [Migration](docs/RC1_MBD3_ONLY.md) · [Issues](https://github.com/RegSirius06/mbox/issues) · [Contributing](CONTRIBUTING.md). Never publish credentials, secret subscriptions, keys or raw logs.
