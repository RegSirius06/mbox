# Server setup — 1.0.0-beta.5.2

<!-- MBOX-BETA52-DOCS -->
> **Preparing 1.0.0-beta.5.2.** Target public versionCode 14. The current private build still identifies as 1.0.0-beta.5.1 (versionCode 13); do not publish it as 5.2. [Status and release gates](BETA52_STATUS.md).

For beta.5.2, enable MBD3 explicitly on a compatible Origin and retain MBD2 for older clients. See [migration](BETA52_MIGRATION.md) before upgrade/rollback. Do not change keys, egress or relay solely for an APK update. `--check` is a preflight, not proof of upgrade success; account for possible tool downloads.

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

Back up configuration, server keys, SQLite users and subscription data before a maintenance window. Clients before beta.5 are not wire-compatible; coordinate their client/profile refresh. beta.5 and beta.5.1 interoperate in short maintainer tests. Do not discard users or rotate keys solely for this upgrade.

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
