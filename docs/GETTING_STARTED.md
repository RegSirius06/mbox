# Android — 1.0.0-beta.5.1
[Русский](ru/GETTING_STARTED.md) · [Home](../README.md)

Android 10+, ARM64. Install `MBox-1.0.0-beta.5.1-android-arm64.apk` from [Releases](https://github.com/RegSirius06/mbox/releases). Upgrade in place with the same signing certificate (`adb install -r APK`); do not uninstall. beta.5 profiles and Origin remain compatible by design; pre-beta.5 clients are unsupported.

In Profiles, add a connection or subscription, select a location, tap Connect and approve Android VPN permission. You can select another connection while VPN is active; switching may interrupt active application streams.

AUTO tries QUIC first and HTTPS after failure. Manual QUIC/HTTPS modes do not silently fall back. A transport activation attempt is bounded to five seconds; 15 failed recovery cycles trigger a warning, not a stop. A QUIC probe is scheduled adaptively on HTTPS when permitted (15 seconds to 5 minutes with jitter). Full idle HTTPS has no periodic keepalive; notifications may be delayed.

Tap the title seven times for diagnostics. Record transport, UDP mode, recovery reason and export the bounded local event journal. UDP AUTO is recommended; DATAGRAM-only can drop UDP when unavailable. The interface supports EN/RU and system light/dark themes.

If connection fails, check network, profile expiry, device time and try a manual transport to isolate the failure. Do not publish credentials, IPs or full logs. See [release notes](../RELEASE_NOTES.md) and [security](SECURITY.md).

In-app updates: a modal dialog on opening the app offers a newer release, downloads the APK through the active VPN and opens the Android installer after verification. Dismissal lasts for the current foreground visit. Diagnostics can opt into both stable and beta releases; the default offers stable releases only once one exists, otherwise prereleases. No downgrade is offered.

During awake AUTO recovery, protected QUIC H3 and HTTPS HEAD reachability checks run concurrently for up to 2.5 seconds; the first reachable carrier gets the sole Noise OPEN. A late QUIC result can trigger failback after HTTPS verification. If neither responds, the existing selection policy resumes. This is not a parallel authenticated session race or seamless stream migration.
