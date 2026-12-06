# Server setup — 1.0.0-rc.1

<!-- MBOX-RC1-DOCS -->
> **1.0.0-rc.1 — release candidate in preparation (not published).** Android versionCode 15; publication requires final signed APK and acceptance. [Status and release gates](STATUS.md).

RC.1 requires MBD3 and is wire-incompatible with beta due to cryptographic hardening. Prepare both endpoints before a coordinated upgrade/rollback. `--check` is only a preflight. See [migration](RC1_MBD3_ONLY.md) and the [complete Origin handbook](ORIGIN_OPERATIONS.md).

[Русский](ru/SERVER_QUICKSTART.md) · [Admin](ADMIN.md)

Use a Linux VPS with root SSH, required Go/system packages, configured TLS and network endpoints. A separate FastCGI shared host is optional. Origin routes to a configured local SOCKS5 exit; the relay is an ingress, not the exit.

From the checked-out release source on the VPS:

```bash
bash install.sh --check
# ONLY for a fresh server:
bash install.sh --fresh-install
mboxctl version
mboxctl doctor
```

The check is a preflight; it is not proof of a successful installation. Fresh install must not be used on an existing deployment. Configure explicit exit IDs in the admin panel, check the local SOCKS5 services, and provision profiles with an explicit egress. See [subscriptions](MBOX_SUBSCRIPTIONS.md).

## Existing deployment

Back up configuration, server keys, SQLite users and subscription data before a maintenance window. Prepare the matched signed RC.1 APK first. Earlier beta clients, including MBD3 beta.5.2, are incompatible with the new Origin. Upgrade both endpoints in one window; preserve users and keys. The alternative workstation-based update is documented in the [Origin handbook](ORIGIN_OPERATIONS.md).

```bash
bash install.sh --check
bash install.sh --upgrade-origin
bash install.sh --with-subscriptions
mboxctl config validate
mboxctl doctor
```

Origin restarts; sessions may reconnect. Preserve printed backup paths. Subscriptions/admin install separately; existing QUIC and Caddy are not automatically upgraded or configured by these commands. Check the native gateway against the chosen release independently. See [admin access](MBOX_ADMIN_PUBLIC_ACCESS.md) and [subscriptions](MBOX_SUBSCRIPTIONS.md).

For an optional REG.RU relay, use `mboxctl relay deploy --dry-run` and review the intended remote webroot and private directory before explicit `mboxctl relay deploy`. Preserve `BACKUP_ID`; `mboxctl relay rollback --help` describes the supported rollback parameters. Keep rotation disabled unless deliberately configured and validated. Check `mboxctl relay status`, `mboxctl relay stats` and a small authorized `mboxctl relay bench --requests 12 --concurrency 1 --rps 1 --timeout 5 --confirm`. See [shared hosting](REG_RU_SHARED_HOSTING.md). Do not assume the beta.5 relay is stable merely because deployment succeeds.

After upgrade check service status, user count, real QUIC and HTTPS, and correct exit IP. Restore only appropriate components from verified backups; do not blindly overwrite a live database. Full fresh-install/rollback acceptance remains open (#32).
