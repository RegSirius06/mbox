# MBox — self-hosted Android VPN over QUIC and HTTPS

[Русский](README.ru.md) · [Android](docs/GETTING_STARTED.md) · [Server](docs/SERVER_QUICKSTART.md) · [Documentation](docs/README.md) · [Changelog](CHANGELOG.md)

**1.0.0-beta.5** — experimental public beta, not RC1. Android 10+, ARM64, `io.mbox.android`, versionCode 12. Download the production-signed APK from [GitHub Releases](https://github.com/RegSirius06/mbox/releases) once published. The APK does not include a VPN account.

```text
Android / Noise -- QUIC/HTTP3 --> native gateway --+
                 \-- HTTPS --> optional FastCGI ---+--> Origin --> configured SOCKS5 exit
```

- AUTO prefers QUIC, falls back to HTTPS and periodically probes QUIC while HTTPS remains active; manual modes are available. Each activation attempt has a five-second budget; five failed recovery cycles stop automatic retries. No seamless multipath or parallel authenticated race is claimed.
- HTTPS removes periodic keepalive during full idle; recovery on demand and notification delivery remain field-test targets.
- QUIC supports on-demand authenticated DATAGRAM for application UDP, with streams fallback in UDP AUTO. TCP/control use reliable streams. HTTPS carries application UDP through streams.
- Explicit `egress_id`, MBD2 Noise OPEN and mandatory authenticated control; subscription v2. Older wire formats are no longer supported. Refresh old profiles after a coordinated server update.
- English/Russian interface, direct profiles and subscriptions, profile switching, bounded local diagnostic journal with manual export.

## Getting started

Install the signed APK over the previous installation using the same certificate. Import an administrator-issued `mbox://` profile or secret HTTPS subscription, choose a profile and connect. Do not uninstall just to update. See [Android guide](docs/GETTING_STARTED.md) and [server guide](docs/SERVER_QUICKSTART.md).

## Known limitations

HTTPS through shared hosting may suffer HTTP 500, latency and reconnects; voice calls under restrictive networks are unreliable. The new relay is not yet accepted on the maintainer's live test deployment. Physical leak/Lockdown testing, battery measurements and long soak remain open. There is no guarantee of universal network availability or independent security certification.

[Release notes](RELEASE_NOTES.md) · [Release checklist](RELEASE_CHECKLIST.md) · [Issues](https://github.com/RegSirius06/mbox/issues) · [Contributing](CONTRIBUTING.md). Never publish keys, profiles, subscription tokens or unredacted diagnostics.

**Migration:** subscription v1 is no longer served; subscription v2 and MBD2 are required. Legacy MBD1 OPEN is rejected. STREAMS-only and DATAGRAM-only are diagnostic UDP modes.
