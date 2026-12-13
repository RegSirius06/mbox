> **Historical record — not an RC2 runbook.** This page preserves the design, commands and evidence from the named beta/RC1 period. For current operation use the [MBox RC2 documentation](README.md) and [RC2 acceptance status](STATUS.md).

# 1.0.0-rc.1 updater: direct physical network (#31)



[Русский](ru/RC1_UPDATER.md) · [Security](SECURITY.md)

Implementation description and acceptance plan. Published beta.5.1/beta.5.2 retain their existing VPN-dependent updater. Prepare the signed RC APK before the incompatible coordinated client/Origin migration; manual distribution may be needed. The updater selects the canonical versioned ARM64 APK, not an arbitrary attached file. For RC.1 the canonical asset includes hidden Debug Tools; the optional `-no-diagnostics.apk` asset is for manual installation only. Both support Event Log export. The next RC update may restore Debug Tools. Stable 1.0.0 is planned without Debug Tools, with Event Log export, a higher versionCode and the same publisher signing identity. See [migration](RC1_MBD3_ONLY.md) and [release tools](TOOLS_REFERENCE.md).

Release discovery and user-initiated APK downloads use an explicit physical `Network.openConnection` with `Proxy.NO_PROXY`; no process binding, `allowBypass`, UID exclusion, custom DNS or global routing change. Discovery uses only the fixed public GitHub API, without redirects. Download uses the release asset URL and bounded HTTPS redirects to the existing GitHub asset-host allowlist; no profile data or credentials are sent. Physical DNS and GitHub/CDN connections reveal the real connection IP to the provider. The service's Lockdown state blocks the direct updater; before the service is present, only an active non-VPN default network is eligible. Android network restrictions still apply; no workaround for blocked access. If connectivity fails, cached discovery is retained and the download can be retried. No new polling timer or automatic install. SHA-256 metadata is mandatory for in-app download, followed by package/version/signer checks and Android installation confirmation. Releases without a valid asset digest may still be opened manually in the browser.

## Acceptance on Android (not yet executed)

- [ ] Discovery and explicit download while disconnected, while connected, and while Origin/carrier is unreachable; use a controlled newer signed release fixture, not an unapproved public RC tag.
- [ ] Cached offer on cold start, first-click download, dialog dismissal/reopening, rotation, progress, cancel/retry, install permission denial, notification permission denied, stable/beta selection and malformed/older metadata.
- [ ] Wi-Fi/mobile transition, airplane mode, loss of selected network, recovery and retry. A failed transfer leaves no installable partial APK.
- [ ] Lockdown off/on, including toggling during transfer and cold startup. Direct requests must be blocked under Lockdown; never weaken system settings automatically. Confirm with physical IPv4/IPv6/DNS captures. When allowed, classify only GitHub release API/asset traffic as the updater exception, alongside the already authorized carrier traffic. All unrelated app payload must stay inside the tunnel or be blocked.
- [ ] GitHub API denial, invalid TLS, unapproved redirect, oversized/truncated APK, missing/wrong digest, wrong signer/package/version, downgrade and debuggable APK; no invalid package install.
- [ ] RU/EN, both themes and narrow displays; update dialog must not require reentering the app to make an eligible download available.

A JVM test double or source assertion is not a physical Android routing, Lockdown or APK-install result. Attach sanitized evidence to #31/#30 before closure.
