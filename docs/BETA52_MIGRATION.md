> **Historical record — not an RC2 runbook.** This page preserves the design, commands and evidence from the named beta/RC1 period. For current operation use the [MBox RC2 documentation](README.md) and [RC2 acceptance status](STATUS.md).

# Migration to beta.5.2



<!-- MBOX-BETA52-DOCS -->

[Русский](ru/BETA52_MIGRATION.md) · [Server setup](SERVER_QUICKSTART.md) · [Checklist](../RELEASE_CHECKLIST.md)

1. Keep the existing publisher certificate, app data, server static keys, client PSKs, users, subscription DB and token derivation key. Subscription v2 and explicit exit IDs do not change. Do not uninstall the existing app merely to upgrade. MBD1 and pre-beta.5 wire formats are unsupported.
2. Test the new client against the existing Origin. If that Origin only supports MBD2, use manual MBD2 until AUTO fallback has been verified on your device. AUTO does not silently change the requested exit. The new Android release uses versionCode 14; previous private versionCode 13 artifacts must not be published as 5.2.
3. Back up the Origin, SQLite, configuration, systemd/ACL and relay state. Use `bash install.sh --check` then the separately approved `bash install.sh --upgrade-origin` on the compatible source. Do not use fresh-install on an existing deployment. Keep MBD2 enabled while old clients remain. Test MBD3 on an authorized canary before enabling it for users.
4. Check `mboxctl doctor`, `mboxctl config validate`, actual QUIC/HTTPS, explicit exit IP, UDP and old-client compatibility. Configuration keys: `server.legacy_mbd2_enabled` and `server.mbd3_enabled`. Inspect current values and available commands with `mboxctl config --help`. Enabling MBD3 must be explicit, not assumed from the client version. A config apply can restart Origin and destroy logical sessions.
5. Gateway/relay deployments are separate; do not redeploy the working FastCGI relay for a client-only fix. Preserve backups and record exact component versions. See [safe relay deploy](SAFE_SSH_RELAY_DEPLOY.md).
6. Rollback: on the client choose MBD2 in Diagnostics while disconnected. Server operators can disable MBD3 while keeping MBD2 enabled after reviewing the consequences; existing MBD3 sessions may be lost. Restore only appropriate backups using supported procedures. Android may refuse a lower versionCode; a signed old APK alone is not proof of safe rollback. Never erase app data to force downgrade without a verified backup and restore plan.
7. Complete the [acceptance checkpoint](BETA52_STATUS.md). Do not advertise physical no-leak, independent audit, or uninterrupted traffic based on a successful reconnect.

Historical beta.5/5.1 migration: [previous guide](BETA51_MIGRATION.md).
