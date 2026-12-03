# Android — MBox 1.0.0-beta.5.2

<!-- MBOX-BETA52-DOCS -->
> **1.0.0-beta.5.2 — prerelease candidate.** Android versionCode 14; publication requires final signed APK and acceptance. [Status and release gates](BETA52_STATUS.md).

[Русский](ru/GETTING_STARTED.md) · [Home](../README.md)

Android 10+, ARM64. Install a published production-signed APK from [Releases](https://github.com/RegSirius06/mbox/releases), keeping the original signer and app data. The release filename is `MBox-1.0.0-beta.5.2-android-arm64.apk`, versionCode 14, only after release gates. See [migration](BETA52_MIGRATION.md).

In Profiles, add an administrator-issued `mbox://` connection or secret HTTPS subscription, select a location, tap Connect and approve Android VPN permission. Switching profiles while VPN is active may interrupt existing flows.

For normal use, keep both protocol and transport on AUTO. Protocol AUTO tries MBD3 and uses MBD2 as a compatibility reserve after repeated fresh-start failure. Transport AUTO selects QUIC or HTTPS; these choices are independent of protocol and exit. A working connection is not intentionally cut just to return from MBD2 to MBD3. Forced modes are available for diagnosis while disconnected.

If a carrier fails, MBD3 tries to retain its logical session. If the server restarts and the session is lost, the client can start a fresh session automatically. With no physical network, it waits for network events. A fresh logical session cannot preserve old TCP connections. A CONNECTED indicator is not proof of a functioning exit. Try actual application traffic; verify the selected exit if necessary.

Seven taps on the title open Diagnostics. Record build ID, actual protocol/path, UDP mode, recovery reason and export the bounded local event journal. UDP AUTO is recommended; DATAGRAM-only may drop UDP when unavailable. The UI supports EN/RU and system light/dark themes. Periodic battery, memory and CPU sampling is removed. Event Log and protocol/transport switches remain.

The installed app version and release type appear below the GitHub and Telegram links on the home screen (for example, `1.0.0-beta.5.2 (Beta)`). This does not require a VPN connection.

In-app updates: a modal dialog on opening the app offers a newer release; APK download uses the active VPN and verifies package/version/signer before Android installer confirmation. Dismissal lasts for the current foreground visit. Diagnostics can opt into both stable and beta; by default stable is offered once it exists, otherwise prereleases. No downgrade or automatic install is offered.

Enable Android Always-on VPN and Block connections without VPN where required, and test the device-specific behavior. Never publish credentials, secret URLs or raw logs. See [security](SECURITY.md), [known limitations](../RELEASE_NOTES.md).

**RC.1 development (#31):** the next build checks GitHub and downloads a signed APK directly on a selected physical network, without requiring a connected MBox tunnel. Android Lockdown blocks direct updates. The dialog offers retry on network failure and requires the release asset SHA-256. The published beta.5.2 retains its old VPN-only updater. See [updater acceptance](RC1_UPDATER.md).
