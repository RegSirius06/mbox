# MBox — self-hosted Android VPN over QUIC and HTTPS

[Русский](README.ru.md) · [Android](docs/GETTING_STARTED.md) · [Server](docs/SERVER_QUICKSTART.md) · [Documentation](docs/README.md) · [Changelog](CHANGELOG.md)

**1.0.0-beta.5.1** — experimental public beta, not RC1. Android 10+, ARM64, `io.mbox.android`, versionCode 13. Download the production-signed APK from [GitHub Releases](https://github.com/RegSirius06/mbox/releases). The APK does not include a VPN account.

```text
Android / Noise -- QUIC/HTTP3 --> native gateway --+
                 \-- HTTPS --> optional FastCGI ---+--> Origin --> configured SOCKS5 exit
```

- AUTO prefers QUIC, falls back to HTTPS and periodically probes QUIC while HTTPS remains active; manual modes are available. Each activation attempt has a five-second budget; 15 failed recovery cycles trigger a warning, not a stop; the counter resets after verified connection. During awake AUTO recovery, protected QUIC H3 and HTTPS HEAD reachability checks run concurrently for up to 2.5 seconds; the first reachable carrier gets the sole Noise OPEN. A late QUIC result can trigger failback after HTTPS verification. If neither responds, the existing selection policy resumes. This is not a parallel authenticated session race or seamless stream migration.
- HTTPS removes periodic keepalive during full idle; recovery on demand and notification delivery remain field-test targets.
- QUIC supports on-demand authenticated DATAGRAM for application UDP, with streams fallback in UDP AUTO. TCP/control use reliable streams. HTTPS carries application UDP through streams.
- Explicit `egress_id`, MBD2 Noise OPEN and mandatory authenticated control; subscription v2. Pre-beta.5 wire formats are not supported. Existing beta.5 profiles remain valid.
- English/Russian interface, direct profiles and subscriptions, profile switching, bounded local diagnostic journal with manual export.

## Getting started

Install the signed APK over the previous installation using the same certificate. Import an administrator-issued `mbox://` profile or secret HTTPS subscription, choose a profile and connect. Do not uninstall just to update. See [Android guide](docs/GETTING_STARTED.md) and [server guide](docs/SERVER_QUICKSTART.md).

## Known limitations

HTTPS through shared hosting may suffer HTTP 500, latency and reconnects; voice calls under restrictive networks are unreliable. The new relay is not yet accepted on the maintainer's live test deployment. Physical leak/Lockdown testing, battery measurements and long soak remain open. There is no guarantee of universal network availability or independent security certification.

[Release notes](RELEASE_NOTES.md) · [Release checklist](RELEASE_CHECKLIST.md) · [Issues](https://github.com/RegSirius06/mbox/issues) · [Contributing](CONTRIBUTING.md). Never publish keys, profiles, subscription tokens or unredacted diagnostics.

**Migration:** subscription v1 is no longer served; subscription v2 and MBD2 are required. Legacy MBD1 OPEN is rejected. STREAMS-only and DATAGRAM-only are diagnostic UDP modes.

In-app updates: a modal dialog on opening the app offers a newer release, downloads the APK through the active VPN and opens the Android installer after verification. Dismissal lasts for the current foreground visit. Diagnostics can opt into both stable and beta releases; the default offers stable releases only once one exists, otherwise prereleases. No downgrade is offered.

Maintainer smoke tests on 1 December 2026 confirmed beta.5 ↔ beta.5.1 client/Origin interoperability in both directions, in-place APK installation, real Telegram UDP/DATAGRAM, HTTPS YouTube, panel edits and subscription emoji without duplicate profiles. Patch 08 (`8114852`, 445 Python tests reported passing) recovered after a network change via HTTPS in about 0.90 s and returned to verified QUIC in another 0.36 s; the exported log covers only 48 seconds of that build. These are short maintainer tests, not a comprehensive transport/device matrix.

## Experimental MBD3 (development branch)

MBD3 integrates [APTCP v1.1.0](https://github.com/Doctorgth/ptcp_go) (Apache-2.0) over the existing authenticated Noise carrier. TCP only; fixed carrier at this stage, disabled by default. See [integration notes](docs/BETA52_MBD3_INTEGRATION.md).
