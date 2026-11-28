# Android — 1.0.0-beta.5
[Русский](ru/GETTING_STARTED.md) · [Home](../README.md)

Android 10+, ARM64. Install `MBox-1.0.0-beta.5-android-arm64.apk` from [Releases](https://github.com/RegSirius06/mbox/releases) after publication. Upgrade in place with the same signing certificate (`adb install -r APK`); do not uninstall. Refresh your subscription or obtain a new direct profile with explicit exit routing after the server is upgraded. Older clients are unsupported.

In Profiles, add a connection or subscription, select a location, tap Connect and approve Android VPN permission. You can select another connection while VPN is active; switching may interrupt active application streams.

AUTO tries QUIC first and HTTPS after failure. Manual QUIC/HTTPS modes do not silently fall back. A transport activation attempt is bounded to five seconds; five failed recovery cycles end automatic retries. A QUIC probe is scheduled every 30 minutes on HTTPS when permitted. Full idle HTTPS has no periodic keepalive; notifications may be delayed.

Tap the title seven times for diagnostics. Record transport, UDP mode, recovery reason and export the bounded local event journal. UDP AUTO is recommended; DATAGRAM-only can drop UDP when unavailable. The interface supports EN/RU and system light/dark themes.

If connection fails, check network, profile expiry, device time and try a manual transport to isolate the failure. Do not publish credentials, IPs or full logs. See [release notes](../RELEASE_NOTES.md) and [security](SECURITY.md).
