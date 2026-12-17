# Android profiles and subscriptions — RC3


This page describes the Android multi-profile and subscription workflows in MBox v1.0.0-rc.3.

> **MBox v1.0.0-rc.3 — release candidate (prerelease), not stable.** Android `versionCode 17` is a package counter, not the product release version. [Acceptance status](STATUS.md).

Subscription v2 and saved profiles remain compatible; protocol AUTO is local, independent of subscription and exit. Profile switching can interrupt existing flows.

> Earlier examples and observations below belong to their described version; verify against current architecture and actual deployment.

## Profiles and subscriptions
[Русский](ru/ANDROID_MULTI_SUBSCRIPTIONS.md)

Use Profiles to change location, add a direct connection or HTTPS subscription, view saved subscriptions and access advanced actions. One selected profile is active. Changing the selected profile can restart the VPN and interrupt connections; editing/deleting some items requires disconnecting. Refresh subscriptions after the server migration. A direct profile must have an explicit `egress_id`; obtain an updated link if it does not. Subscription v2 may contain several exit profiles; no flag metadata or universal flag support is promised. Never share subscription links or PSKs. See [user guide](GETTING_STARTED.md) and [server subscriptions](MBOX_SUBSCRIPTIONS.md).

## RC3 settings

Choose AUTO, QUIC only or HTTPS only in Settings. Changes apply on the next connection. Forced modes retry only the chosen transport. QUIC requires a configured gateway. Active maintains the connection in the background at potential battery and traffic cost. Passive works on demand. Notifications offers a Recovery Grace of 1, 5, 15 (default) or 30 minutes without a verified session. This delay controls the alert.

Open Traffic statistics from Home. Select period, transport and physical network, then tap an app for details. Save or share the JSON only with trusted recipients because it identifies apps. Event Log exports to a separate TXT. Clearing statistics requires confirmation and leaves external copies untouched.

Automatic subscription refresh with the VPN stopped is opt-in. APK updates still download directly with the VPN on or off when a physical network is available and Android Lockdown permits it. On manual stop under Lockdown, MBox attempts to hold a blocking TUN until restart or VPN revocation. Verify on the actual device.
