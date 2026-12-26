# MBox v1.0.0 · draft


Android 10+ ARM64, io.mbox.android, versionCode 18. Do not distribute an APK until the signer and hash have been verified.

- QUIC recovery after sleep is faster. Time to the first application response depends on the device and network.
- The admin panel adds compact client rows, search and an action menu. The VPS site tab switches between five bundled sites, verifies HTTPS and restores previous files. Use `mboxctl site caddy --shared` to check a shared Caddy host. Applying a route may disconnect WebSockets.
- Settings now offers AUTO, QUIC only and HTTPS only independently of Active or Passive. Recovery Grace moved to Notifications. The single APK exports a state snapshot, Event Log, notification details and last probe RTT on request. The hidden menu is gone.
- In AUTO + Active over HTTPS, QUIC probes target a 15-second interval. After 5 consecutive failures they pause for 30 minutes. A network change resets the pause. A failed HTTPS connection still triggers immediate recovery.
- **Known limitation.** On Android 13, force-stopping and reopening the app exposed DNS names to the Wi-Fi access point despite configured Lockdown. Full IPv6, mobile handover and upgrade coverage remains unverified.
- Under Android Lockdown a manual stop attempts to hold the existing TUN and block traffic. Subscription refresh without VPN is opt-in. The existing direct APK updater still supports both VPN states where Android permits it.
- Home opens local traffic statistics with app, network, transport and time filters, a chart and separate JSON export. Accounting samples useful TCP/UDP bytes crossing TUN and HEV on a verified path. Unknown socket owners stay unknown. End-to-end delivery and accuracy at handover need device checks.
- Daily REG.RU full worker rotation defaults to 24 h from Origin upgrade after SSH and health checks. Existing preferences are preserved. HTTPS can be interrupted.
- AUTO prefers authenticated QUIC within a shared 5 s probe window. Subscription v2 adds optional platform negotiation, denial reasons and per-Origin installation and traffic limits.
- The existing MBD3, Noise, APTCP, DATAGRAM and STREAMS behavior and subscription v2 remain in place. MBD1/MBD2 are unsupported. The new Go test compares one witness to Lean. General refinement is unproved.

## Before distribution

Retest Samsung Wi-Fi wake after the QUIC recovery changes. The operator confirmed completion of the 72-hour REG.RU trial. CPU, throughput, battery, signed upgrade and production-like TLS/SOCKS5 checks remain pending. Review [status](STATUS.md) and the [checklist](../RELEASE_CHECKLIST.md). Preserve keys, application ID and signing certificate. Back up the Origin and rehearse rollback before upgrading.

- APK · PENDING_SIGNED_APK · PENDING_SIGNED_APK_SHA256
- Git SHA · PENDING_RELEASE_COMMIT
- SHA-256 · PENDING_SIGNER_CERT_SHA256
