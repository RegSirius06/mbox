# MBox v1.0.0-beta.5

Public experimental beta, not RC1. Android 10+, ARM64 (`io.mbox.android`, versionCode 12). This release updates both client and server components. Older clients are not considered compatible with the new Origin.

## What's new

- **AUTO and recovery:** QUIC preference, HTTPS fallback after QUIC failure, a five-second transport activation budget, automatic recovery stops after five unsuccessful cycles, and failure diagnostics. A QUIC failback probe is scheduled every 30 minutes when conditions permit, without first disconnecting working HTTPS. Manual modes remain available. A full parallel race between authenticated transport candidates is not implemented.
- **HTTPS:** event-driven operation removes periodic keepalive in full idle, with on-demand recovery and less background activity. Background notifications may be delayed; long idle and post-expiry recovery require field testing.
- **UDP:** the separate authenticated, on-demand QUIC DATAGRAM lane retains replay protection and reliable-stream fallback in AUTO UDP mode. Manual STREAMS-only and DATAGRAM-only remain diagnostic modes. TCP and control messages use reliable streams.
- **Android:** simplified profile screen, local direct profiles and subscriptions, selected connection switching, improved dialogs and English/Russian localization. Bounded local event journal with export and clearing, plus transport diagnostics. Logs are not uploaded automatically.
- **Routing and protocol:** mandatory MBD2 Noise OPEN, explicit `egress_id`, no implicit default exit, and mandatory authenticated control messages. Subscriptions issue profiles with explicit exits. MBD2 is not the HTTP subscription API version.
- **Server and operations:** updated Origin, administration panel, subscription generator and operator tools. Source includes optional FastCGI worker rotation; it should remain disabled by default. Explicit upgrades and backup procedures remain available.

## Upgrading

Operators should follow the updated migration instructions and make backups first. Do not change keys or user data unnecessarily. Users should install the production-signed APK over the existing installation using the same certificate, then refresh profiles/subscriptions after the coordinated server upgrade. Do not uninstall solely to update. The APK contains no pre-provisioned VPN credentials.

## Known limitations

- [#7](https://github.com/RegSirius06/mbox/issues/7), [#23](https://github.com/RegSirius06/mbox/issues/23): REG.RU HTTPS intermittently returns HTTP 500 or FastCGI disconnects. Field tests under allowlist-only networks showed high latency, failed connections and unstable Telegram calls. The root cause remains unproven. The test deployment retains the previous relay; the new beta.5 relay is not operationally accepted. Temporary SSH unavailability may have been an infrastructure incident, but does not explain all HTTPS failures conclusively.
- [#24](https://github.com/RegSirius06/mbox/issues/24), [#25](https://github.com/RegSirius06/mbox/issues/25): AUTO/failback and passive HTTPS need further validation; parallel selection between two authenticated candidates remains unfinished.
- [#8](https://github.com/RegSirius06/mbox/issues/8), [#9](https://github.com/RegSirius06/mbox/issues/9), [#16](https://github.com/RegSirius06/mbox/issues/16): controlled power measurements, physical IPv4/IPv6/DNS/UDP and Lockdown checks, and extended sleep on multiple devices remain incomplete. No independent security audit has been performed.
- [#10](https://github.com/RegSirius06/mbox/issues/10), [#12](https://github.com/RegSirius06/mbox/issues/12), [#19](https://github.com/RegSirius06/mbox/issues/19): end-to-end release alert, full installation/rollback matrix and system icon appearance need separate verification.
- [#20](https://github.com/RegSirius06/mbox/issues/20), [#21](https://github.com/RegSirius06/mbox/issues/21), [#22](https://github.com/RegSirius06/mbox/issues/22): country flags are not a publication gate; causes of individual website failures and VPN detection by external services remain unknown.

## Help improve MBox

Report reproducible failures in GitHub Issues. Include app version, Android version, network type, active transport, time, reproduction steps and recovery outcome. If needed, attach a redacted diagnostic journal export. Never publish user IP addresses, PSKs, secret subscription URLs, session IDs, MACs or user traffic.

Universal availability under network filtering, leak-freedom without a physical audit, and reliable voice calls on all networks are not guaranteed.

## Artifact verification

- APK: `MBox-1.0.0-beta.5-android-arm64.apk`
- SHA-256: `PENDING_SIGNED_APK_SHA256`
- Git SHA: `PENDING_FINAL_GIT_SHA`
- Verification: `PENDING_FINAL_VERIFICATION`

**REG.RU resource limits:** CPU and FastCGI worker quotas remain unverified under representative load. QUIC DATAGRAM does not resolve HTTPS frontend CPU limits.

## Additional open work

- #13, #15: false CONNECTED states and network handover
  reliability require further field investigation.
- #14: bounded event logging, rotation and manual export
  are implemented. Core packet, byte and stream counters
  are not available yet.
- #19: notification icon appearance across Android
  devices remains unverified.
- #25: passive HTTPS is implemented; operational
  reliability remains tracked under #16 and #23.

Publication of this beta does not imply completion
of every milestone issue.
