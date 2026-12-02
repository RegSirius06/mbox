# Android — MBox 1.0.0-beta.5.2

<!-- MBOX-BETA52-DOCS -->
> **Preparing 1.0.0-beta.5.2.** Target public versionCode 14. The current private build still identifies as 1.0.0-beta.5.1 (versionCode 13); do not publish it as 5.2. [Status and release gates](BETA52_STATUS.md).

[Русский](ru/GETTING_STARTED.md) · [Home](../README.md)

Android 10+, ARM64. Install a published production-signed APK from [Releases](https://github.com/RegSirius06/mbox/releases), keeping the original signer and app data. The current private candidate must not be treated as the published beta.5.2. The public target filename is `MBox-1.0.0-beta.5.2-android-arm64.apk`, versionCode 14, only after release gates. See [migration](BETA52_MIGRATION.md).

In Profiles, add an administrator-issued `mbox://` connection or secret HTTPS subscription, select a location, tap Connect and approve Android VPN permission. Switching profiles while VPN is active may interrupt existing flows.

For normal use, keep both protocol and transport on AUTO. Protocol AUTO tries MBD3 and uses MBD2 as a compatibility reserve after repeated fresh-start failure. Transport AUTO selects QUIC or HTTPS; these choices are independent of protocol and exit. A working connection is not intentionally cut just to return from MBD2 to MBD3. Forced modes are available for diagnosis while disconnected.

If a carrier fails, MBD3 tries to retain its logical session. If the server restarts and the session is lost, the client can start a fresh session automatically. With no physical network, it waits for network events. A fresh logical session cannot preserve old TCP connections. A CONNECTED indicator is not proof of a functioning exit. Try actual application traffic; verify the selected exit if necessary.

Seven taps on the title open Diagnostics. Record build ID, actual protocol/path, UDP mode, recovery reason and export the bounded local event journal. UDP AUTO is recommended; DATAGRAM-only may drop UDP when unavailable. The UI supports EN/RU and system light/dark themes. Resource samples are private acceptance instrumentation, not intended for the public APK.

In-app updates: a modal dialog on opening the app offers a newer release; APK download uses the active VPN and verifies package/version/signer before Android installer confirmation. Dismissal lasts for the current foreground visit. Diagnostics can opt into both stable and beta; by default stable is offered once it exists, otherwise prereleases. No downgrade or automatic install is offered.

Enable Android Always-on VPN and Block connections without VPN where required, and test the device-specific behavior. Never publish credentials, secret URLs or raw logs. See [security](SECURITY.md), [known limitations](../RELEASE_NOTES.md).
