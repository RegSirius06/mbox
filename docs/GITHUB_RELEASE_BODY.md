# MBox v1.0.0-rc.3 · prerelease draft


Android 10+ ARM64, io.mbox.android, versionCode 17. The source candidate is not signed for distribution.

- Settings now offers AUTO, QUIC only and HTTPS only independently of Active or Passive. Recovery Grace moved to Notifications. Both builds remove hidden tools and export a state snapshot and Event Log manually. The support build adds channel and probe details.
- Under Android Lockdown a manual stop attempts to hold the existing TUN and block traffic. Subscription refresh without VPN is opt-in. The existing direct APK updater still supports both VPN states where Android permits it.
- Home opens local traffic statistics with app, network, transport and time filters, a chart and separate JSON export. Accounting samples useful TCP/UDP bytes crossing TUN and HEV on a verified path. Unknown socket owners stay unknown. End-to-end delivery and accuracy at handover need device checks.
- REG.RU operators can opt into a scheduled full FastCGI restart through CLI or the SSH-only panel. Idle rotation remains available. Full restart can interrupt HTTPS.
- The RC2 MBD3, Noise, APTCP, AUTO, DATAGRAM and STREAMS behavior and subscription v2 remain in place. MBD1/MBD2 are unsupported. The new Go test compares one witness to Lean. General refinement is unproved.

## Before distribution

Device packet captures, Samsung sleep, CPU, throughput, battery, signed upgrade, production-like TLS/SOCKS5 and the 72-hour relay trial are pending. Review [status](STATUS.md) and the [checklist](../RELEASE_CHECKLIST.md). Preserve keys, application ID and signing certificate. Back up the Origin and rehearse rollback before upgrading.

- APK · PENDING_SIGNED_APK · PENDING_SIGNED_APK_SHA256
- APK + support · PENDING_SIGNED_APK · PENDING_SIGNED_APK_SHA256
- Git SHA · PENDING_RELEASE_COMMIT
- SHA-256 · PENDING_SIGNER_CERT_SHA256
