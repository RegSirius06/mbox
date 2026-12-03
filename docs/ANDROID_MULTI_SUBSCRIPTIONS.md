<!-- MBOX-RC1-DOCS -->
> **1.0.0-rc.1 — release candidate in preparation (not published).** Android versionCode 15; publication requires final signed APK and acceptance. [Status and release gates](STATUS.md).

Subscription v2 and saved profiles remain compatible; protocol AUTO is local, independent of subscription and exit. Profile switching can interrupt existing flows.

> Earlier examples and observations below belong to their described version; verify against current architecture and actual deployment.

# Profiles and subscriptions — 1.0.0-rc.1
[Русский](ru/ANDROID_MULTI_SUBSCRIPTIONS.md)

Use Profiles to change location, add a direct connection or HTTPS subscription, view saved subscriptions and access advanced actions. One selected profile is active. Changing the selected profile can restart the VPN and interrupt connections; editing/deleting some items requires disconnecting. Refresh subscriptions after the server migration. A direct profile must have an explicit `egress_id`; obtain an updated link if it does not. Subscription v2 may contain several exit profiles; no flag metadata or universal flag support is promised. Never share subscription links or PSKs. See [user guide](GETTING_STARTED.md) and [server subscriptions](MBOX_SUBSCRIPTIONS.md).
