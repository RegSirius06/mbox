# Connect an Android phone

[Handbook](README.md) · [Русский](ru/FIRST_CONNECTION.md)

You need an ARM64 phone running Android 10 or later. Ask your administrator for one private HTTPS subscription URL or an individual `mbox://` profile. If you run the service yourself, [set up the server first](FIRST_SERVER.md).

## Install and connect

1. Open [Releases](https://github.com/RegSirius06/mbox/releases) and select the version your administrator supports. Expand **Assets** and download the signed APK. Source archives are for developers.
2. Check the release checksum and signing identity. Open the APK. If Android asks, allow installation from that source temporarily. Revoke the permission afterwards.
3. Open **Profiles → Add connection**, paste the HTTPS subscription URL or `mbox://` link and tap **Review**. If the link is already on your clipboard, you can use **Profiles → Import from clipboard**.
4. MBox loads profiles when you import a subscription. Choose a location. For an individual profile, check the server details before confirming. Leave transport on **AUTO** unless your administrator recommends another mode.
5. Tap **Connect** and accept the Android VPN prompt. Open a website and check an app you normally use. Confirm the expected exit with your administrator.

## After an update

In this branch the tour opens on the first regular launch after you install or update the APK. Tap **Skip** or finish the tour. You can reopen it from **Settings → Getting started**.

The arrows next to **Choose profile** stay in place while MBox connects. They dim during startup and verification. Tap them while connected or between retries to reconnect with the same profile. Tap the connection status for details during an attempt. **Update profile** fetches subscription settings.

## If something goes wrong

| Symptom | First check |
| --- | --- |
| Empty profile list | Refresh the private link. Confirm it is current and valid for this client. |
| Connected, but sites do not load | Check the phone's network and ask the administrator to verify the selected exit. |
| Disconnects after sleep | Review Android battery restrictions. Active mode can improve recovery at a cost in traffic and battery use. |
| APK update refused | Keep the existing installation. Check package, signing certificate and version with the administrator. |

## Keep access private

An HTTPS subscription can deliver several profiles. Anyone with the URL may retrieve them. If it leaks, contact the administrator to revoke the URL and replace affected credentials.

Refresh a subscription to obtain changed profiles. To update the application, use the built-in updater or a compatible signed APK over the current installation. Direct downloads may reveal your network address to the update host and may be blocked by Android Lockdown. Do not uninstall as a troubleshooting step.

[Detailed Android settings and diagnostics](GETTING_STARTED.md)
