# Android — MBox 1.0.1

[Русский](ru/GETTING_STARTED.md) · [Project home](../README.md) · [1.0.1 acceptance](STATUS.md) · [Android screens](ANDROID_SCREENS.md)


This guide describes MBox v1.0.1. Install only the official 1.0.1 client artifact after the release checklist records its source revision, signer, version metadata and SHA-256.

## Requirements and installation

- Android 10 or later, ARM64 (`arm64-v8a`).
- Package identity: `io.mbox.android`.
- Install only an official production-signed APK from the project's GitHub Releases after its identity and checksum have been verified.
- Do not uninstall an existing app to update it; preserve its application data, profiles, subscriptions and Android Keystore state.
- The client and Origin must be from a compatible, coordinated release. Earlier beta protocol generations are not supported by the current MBD3-only path.

## Connect

1. Obtain a direct `mbox://` profile or a secret HTTPS subscription from the administrator.
2. Open **Profiles → Add connection**, paste the link and tap **Review**.
3. Select the intended profile/egress and tap Connect.
4. Approve Android's VPN permission.
5. Verify actual application traffic and, where required, the expected egress. A `CONNECTED` indicator alone is not proof that every destination is reachable.

Keep transport selection on AUTO for normal use unless an administrator asks you to test a specific mode. MBD3 is the current logical session protocol. QUIC and HTTPS are physical carrier choices, not separate VPN accounts.

## Recovery and stability

1.0.1 routes manual reconnect, automatic recovery and planned carrier promotion through one activation owner. The client can prepare one dormant authenticated alternate carrier in Active mode. The standby is not attached to APTCP and does not carry application data before promotion. Promotion requires authenticated RESUME and logical liveness verification.

Passive mode avoids periodic logical liveness maintenance while idle; traffic, wake, startup and recovery still trigger required operations. Active mode performs bounded maintenance and may prepare the alternate carrier. Neither mode guarantees background execution on every Android build. Doze, vendor battery management, Always-on VPN and Lockdown affect behaviour.

On Android, after at least 30 seconds of CPU suspend since the last verified QUIC heartbeat, wake limits the current or next QUIC health check to 1.5 seconds. After QUIC carrier loss the first recovery preflight on the same gateway starts a fresh protected connection, even if an old request is still pending. RESUME still requires a fresh authenticated logical PING. The event journal records the path age and estimated suspend time at wake, then the time to the next verified heartbeat.

In AUTO recovery, once the preferred transport passes its authenticated check, the client can cancel the other check and proceed to RESUME. Three consecutive rounds of HTTP 404 on all candidates increase the retry interval to 30 seconds. A wake or manual reconnect can interrupt the wait. HTTP 404 alone does not confirm an account restriction or exhausted traffic allowance.

On a fresh connection, OPEN HTTP 503 triggers retry with backoff. In AUTO a complete HTTP 5xx response allows one attempt on a second path that has already passed authentication. Both attempts share the original 15-second deadline. QUIC-only and HTTPS-only keep their selected transport. Three local startup failures or three initial checks with HTTP 404 on every candidate can still pause retries. Confirmed account restrictions require separate action.

A carrier replacement may preserve established TCP streams. If the logical session has expired or been destroyed, a fresh session is required and old TCP streams cannot be preserved. Recovery is bounded and may fail if the network, Origin or configured egress is unavailable.

## Profiles, subscriptions and notifications

Use the subscription workflow to refresh or remove a subscription and select one of its profiles. Do not share subscription URLs: they are bearer secrets. Notification settings and stability recommendations are local guidance; they do not prove a network failure's cause or automatically change the transport policy without the user's action.

## Diagnostics and updater

Export the local Event Log from **Settings → Bug reporting → Export event logs**. The log is bounded and stored locally; export it promptly after a failure. Review it before sharing and remove profile URLs, tokens, identifiers and other private data.

The updater may contact public release metadata and download an APK over the physical network. This can reveal the device's physical IP to the update host. Android Lockdown may block direct update traffic. Verify the signer and SHA-256; do not install an APK from an untrusted mirror.

## Safety notes

- Keep Android Always-on VPN and Block connections without VPN enabled where appropriate for the device and threat model; test the actual device behaviour.
- The earlier device audit recorded direct DNS/TCP observations in specific cold-start and manual stop/start scenarios. Do not interpret the design intent as a guarantee of no leaks.
- Do not publish profile links, credentials, PSKs, keys or raw logs.

See [security](SECURITY.md), [physical audit](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/docs/RC2_PHYSICAL_LEAK_AUDIT.md) and [release status](STATUS.md).

## 1.0.1 settings

Choose AUTO, QUIC only or HTTPS only in Settings. Changes apply on the next connection. Forced modes retry only the chosen transport. QUIC requires a configured gateway. Active maintains the connection in the background at potential battery and traffic cost. Passive works on demand. Notifications offers a Recovery Grace of 1, 5, 15 (default) or 30 minutes without a verified session. This delay controls the alert.

Open Traffic statistics from Home. Select period, transport and physical network, then tap an app for details. Save or share the JSON only with trusted recipients because it identifies apps. Event Log exports to a separate TXT. Clearing statistics requires confirmation and leaves external copies untouched.

Automatic subscription refresh with the VPN stopped is opt-in. APK updates still download directly with the VPN on or off when a physical network is available and Android Lockdown permits it. On manual stop under Lockdown, MBox attempts to hold a blocking TUN until restart or VPN revocation. Verify on the actual device.
