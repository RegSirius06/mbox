# Android — MBox 1.0.0-rc.1

<!-- MBOX-RC1-DOCS -->
> **1.0.0-rc.1 — release candidate (prerelease), not stable.** Android versionCode 15. [Acceptance status](STATUS.md).

[Русский](ru/GETTING_STARTED.md) · [Home](../README.md)

Android 10+, ARM64. Install a published production-signed APK from [Releases](https://github.com/RegSirius06/mbox/releases), keeping the original signer and app data. The release filename is `MBox-1.0.0-rc.1-android-arm64.apk`, versionCode 15, only after release gates. See [migration](RC1_MBD3_ONLY.md).

**Important:** RC.1 requires an upgraded Origin. Earlier betas are incompatible with the hardened cryptographic protocol even if they support MBD3. Check server readiness with your administrator. Do not delete profiles to update. If the older beta updater is unavailable, download the official signed APK manually. ARM64 is Android ABI `arm64-v8a`. The canonical RC.1 APK includes hidden Debug Tools; the optional `MBox-1.0.0-rc.1-android-arm64-no-diagnostics.apk` excludes them. Both are the same signed application and both support Event Log export. They replace each other rather than install side by side. The updater selects the canonical APK; a later RC update may therefore restore Debug Tools. The planned stable release excludes Debug Tools but retains Event Log export.

In Profiles, add an administrator-issued `mbox://` connection or secret HTTPS subscription, select a location, tap Connect and approve Android VPN permission. Switching profiles while VPN is active may interrupt existing flows.

For normal use, keep transport AUTO. MBD3 is mandatory; manual QUIC/HTTPS modes are available in diagnostics.

If a carrier fails, MBD3 tries to retain its logical session. If the server restarts and the session is lost, the client can start a fresh session automatically. With no physical network, it waits for network events. A fresh logical session cannot preserve old TCP connections. A CONNECTED indicator is not proof of a functioning exit. Try actual application traffic; verify the selected exit if necessary.

In both APKs: Settings → Bug reporting → Export event logs. Save `MBox-events-YYYY-MM-DD.txt` in the Android document picker, even when disconnected. Export promptly after a failure: the journal is local and bounded to the current and previous files (512 KiB each, up to 1 MiB total). Rotation happens on the next event after the UTC date changes or when a file reaches its size limit; it is not a strict rolling 24-hour retention window. Older entries may remain if no events occur. Export never clears or uploads the journal. Review the file before sharing, describe the failure and reproduction steps, include the version, device, Android version and approximate time, then attach the log to [GitHub Issues](https://github.com/RegSirius06/mbox/issues) or the appropriate [Telegram](https://t.me/github_mailbox) topic. Do not attach secret profiles, keys or tokens. A failed or cancelled export does not delete the journal.

In the diagnostic APK only, seven taps on the title open Debug Tools. Record build ID, actual protocol/path, UDP mode and recovery reason; the same export action is also available there. UDP AUTO is recommended; DATAGRAM-only may drop UDP when unavailable. The UI supports EN/RU and system light/dark themes. Periodic battery, memory and CPU sampling is removed.

The installed app version and release type appear below the GitHub and Telegram links on the home screen (for example, `1.0.0-rc.1 (RC)`). This does not require a VPN connection.

In-app updates: direct GitHub access on an eligible physical network; SHA-256, package, version and signer checks. Install only after user confirmation. Dismissal lasts for the foreground visit. In both APKs, Settings → Bug reporting → Include prereleases controls the existing release channel. It is off by default and retains your saved preference. Stable releases are preferred when off; if none are available, prereleases may still be offered. Enable it only if you accept potentially unstable Alpha, Beta and RC updates. See [acceptance](RC1_UPDATER.md).

Enable Android Always-on VPN and Block connections without VPN where required, and test the device-specific behavior. Never publish credentials, secret URLs or raw logs. See [security](SECURITY.md), [known limitations](../RELEASE_NOTES.md).

**RC.1 (#31):** this build checks GitHub and downloads a signed APK directly on a selected physical network, without requiring a connected MBox tunnel. Android Lockdown blocks direct updates. The dialog offers retry on network failure and requires the release asset SHA-256. The published beta.5.2 retains its old VPN-only updater. See [updater acceptance](RC1_UPDATER.md).
