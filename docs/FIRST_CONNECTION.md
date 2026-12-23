# Connect an Android phone

[Handbook](README.md) · [Русский](ru/FIRST_CONNECTION.md)

You need an ARM64 phone running Android 10 or later. Ask your administrator for one private HTTPS subscription URL or an individual `mbox://` profile. If you run the service yourself, [set up the server first](FIRST_SERVER.md).

## Install and connect

1. Open [Releases](https://github.com/RegSirius06/mbox/releases) and select the version your administrator supports. Expand **Assets** and download the signed APK. Source archives are for developers.
2. Check the release checksum and signing identity. Open the APK. If Android asks, allow installation from that source temporarily. Revoke the permission afterwards.
3. In MBox open **Subscriptions** for an HTTPS link. Add the link and refresh it to load the profiles. For a direct `mbox://` link import it under **Profiles** instead.
4. Select a profile and its exit. Leave the transport on **AUTO** unless your administrator recommends a specific option.
5. Tap **Connect** and accept the Android VPN prompt. Open a website in your browser and check an app you normally use. Confirm the expected exit with your administrator.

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
