# MBox v1.0.0-beta.5.1

[Русский](https://github.com/RegSirius06/mbox/blob/v1.0.0-beta.5.1/RELEASE_NOTES.ru.md)

Public stability prerelease, not RC1 or a stable release. Android 10+, ARM64 (`io.mbox.android`, versionCode 13). Compatible with the beta.5 MBD2 protocol and subscription v2 by design. No key or profile migration is required for beta.5. The old wire formats before beta.5 remain unsupported.

## Changes

- AUTO retries QUIC after failed HTTPS, continues transient recovery indefinitely with bounded jittered backoff and warns after 15 failed cycles. Verified sessions reset the consecutive-failure counter; short sessions do not automatically reset backoff. QUIC failback uses adaptive reachability probes. Awake AUTO recovery can race bounded H3/HTTPS HEAD reachability checks before a single Noise OPEN; a late QUIC result can request failback. Full parallel authenticated racing is not implemented.
- Client core: correct fatal exit status, bounded heartbeat/queue waits, passive HTTPS wakeup and downlink progress, temporary HTTP retries, improved handover and event-driven reconnects, TCP/UDP isolation and fresh DATAGRAM epochs.
- Origin: stale DATAGRAM epoch installation guard; existing beta.5 Origin can serve the new client. Gateway and REG.RU relay implementation are unchanged.
- Diagnostics: build ID, local bounded reasons and HTTP status classes, byte/packet/flow counters, DATAGRAM status. Names preserve configured emoji; no external geolocation lookup. Theme-colored selected-profile marker and coalesced VPN notification updates.
- Updates: modal update dialog on each foreground visit, stable channel by default (prerelease fallback if no stable exists), optional stable + beta channel in Diagnostics, explicit APK download via the authenticated VPN, progress/cancel, bounded redirects/size and package/version/signer checks before Android confirmation. GitHub and Telegram links remain. No automatic install or background retry.

## Upgrading and acceptance

Use the [migration guide](https://github.com/RegSirius06/mbox/blob/v1.0.0-beta.5.1/docs/BETA51_MIGRATION.md). Install over beta.5 using the existing production signer; do not uninstall or replace existing keys. Test against the current Origin before separately upgrading it. Local mixed-version HTTP/Noise/TCP smoke tests passed in both directions; actual Android, QUIC/HTTPS and DATAGRAM compatibility are not certified by that test.

Maintainer smoke tests on 1 December 2026 confirmed beta.5 ↔ beta.5.1 client/Origin interoperability in both directions, in-place APK installation, real Telegram UDP/DATAGRAM, HTTPS YouTube, panel edits and subscription emoji without duplicate profiles. Patch 08 (`8114852`, 445 Python tests reported passing) recovered after a network change via HTTPS in about 0.90 s and returned to verified QUIC in another 0.36 s; the exported log covers only 48 seconds of that build. These are short maintainer tests, not a comprehensive transport/device matrix.

REG.RU HTTP 500 and FastCGI stability are still unresolved (#28, #41); provider CPU/worker quotas are not validated. Battery, prolonged sleep, network transitions, physical IPv4/IPv6/DNS/UDP leaks and Lockdown, updater installation, rollback, and full authenticated racing (#29–42) remain acceptance work. No universal availability or independent security audit is claimed. See [development checkpoint](https://github.com/RegSirius06/mbox/blob/v1.0.0-beta.5.1/docs/BETA51_STATUS.md).

Report sanitized diagnostics only. Never publish keys, secret subscriptions, user traffic or IPs.

Next: MBD3/APTCP experiment in beta.5.2, with MBD2 retained as the production default. See [roadmap](https://github.com/RegSirius06/mbox/blob/v1.0.0-beta.5.1/docs/PLATFORM_ROADMAP.md).

## Artifact verification

- APK: `MBox-1.0.0-beta.5.1-android-arm64.apk`
- SHA-256: `PENDING_SIGNED_APK_SHA256`
- Git SHA: `PENDING_FINAL_GIT_SHA`
- Verification: `PENDING_FINAL_VERIFICATION`
