# Administration — MBox 1.0.0

[Русский](ru/ADMIN.md) · [Server setup](SERVER_QUICKSTART.md) · [CLI reference](MBOXCTL_REFERENCE.md) · [Panel screenshots](ADMIN_SCREENS.md)


The browser Control Center is the Origin administration panel included in MBox v1.0.0. It is not a browser VPN client. Keep it private by default. A component-local display label does not define the product release or wire-protocol generation. The preferred access path is an SSH tunnel to the private Unix socket:

```bash
ssh -N -L 127.0.0.1:8765:/run/mbox-admin/admin.sock root@YOUR_VPS
```

Then open `http://127.0.0.1:8765/` locally. Public access is optional and requires an explicitly configured TLS frontend and access control; see [public admin access](MBOX_ADMIN_PUBLIC_ACCESS.md).

## What the panel manages

The panel is intended for day-to-day Origin administration:
- users, expiry and concurrent-session limits;
- credentials and subscription issuance/revocation;
- ingress endpoints and explicit country/egress choices;
- Origin configuration and operational/diagnostic views.

The panel is not a replacement for the full `mboxctl` CLI. Some operations remain CLI-only or require a maintenance window. Ingress URLs and egress destinations are different objects. A profile must contain an explicit `egress_id`; do not rely on an implicit default route.

## Find an mboxctl command in the panel

This table covers the 1.0.0 development branch. It uses the Russian tab labels displayed in the panel. It maps actions and option differences. Host acceptance is still pending.

**Отозвать доступ** disables the account and marks it revoked. Its key and links are retained. **Включить** clears the flag, so existing credentials may work again. **Отозвать подписки** revokes subscription links separately. A previously issued profile may still work.

| Command after `mboxctl` | Panel location | Notes |
|---|---|---|
| `init`, `migrate legacy` | CLI | Run setup and migration on the host. Reinitialization may replace keys and data. |
| `user add`, `user delete` | Клиенты | Single or batch. Some creation and deletion flags are CLI-only. |
| `user enable`, `user disable`, `user revoke`, `user rotate` | Клиенты → ⋯ | Type the ID to revoke access. Key rotation also enables the user. |
| `user list`, `user count` | Диагностика | All, enabled or revoked. Output is capped at 12,000 characters. |
| `user show`, `user rename`, `user import`, `user export` | Управление → Пользователи | Selected fields only. Import from /etc/mbox-admin/users.csv. Export enabled users to /root. |
| `user limit`, `user devices` | Клиенты → ⋯ → Сессии | Both spellings set the same concurrent session limit. |
| `user limits`, `user periods` | Клиенты → ⋯ → Устройства и трафик / Общие периоды | Installation and traffic limits, resets and periods. Preview bulk changes first. |
| `user expiry`, `user renew` | Клиенты → ⋯ / Управление → Пользователи | Renew or clear in the client dialog. Operations accepts a date or 1–3650 days from now. Replacing the date may shorten access. |
| `user link`, `user app-link`, `user qr` | Клиенты → ⋯ | Select an exit. The panel generates a QR code separately from the resulting link. Debug flags stay in the CLI. |
| `config show`, `config get`, `config set` | Конфигурация | Field editor with a revision check. The panel omits raw config and masked values. |
| `config validate`, `config upgrade`, `sync` | Управление → Сервер | Sync omits --restart. Restart is a separate action. |
| `server start`, `server stop`, `server restart`, `server status`, `admin status`, `status`, `logs` | Управление → Сервер | Logs are filtered. Select 1–1000 recent lines, default 80. Follow live logs on the host. |
| `doctor`, `resources`, `version` | Диагностика | Select a check and press Выполнить. |
| `db check`, `db vacuum`, `origin paths`, `origin caddy` | Управление → Сервер | The database check is also in Diagnostics. |
| `android assetlinks` | Управление → Сервер | Supply the certificate fingerprint. No custom output path. |
| `cover status`, `cover test`, `cover enable`, `cover disable`, `cover simulate` | Управление → Фоновый трафик | Use the same hours and seed for a repeatable simulation. The original simulation still picks a random seed. |
| `relay setup` | Управление → REG.RU → Настроить | Copy the command to the VPS terminal for host verification and SSH authentication. |
| `relay paths`, `relay status`, `relay test`, `relay stats`, `relay bench` | Управление → Релей | Choose requests, rate, concurrency and timeout for your own /health. Review the values and type bench to confirm. |
| `relay bundle`, `relay deploy`, `relay configure`, `relay rollback` | Управление → Релей | Connection settings come from profiles prepared on the host. Deployment supports a dry run. |
| `relay rotation` | Мониторинг / Управление → Релей | Monitoring includes status, dry run, enable, disable and restart. Uninstall the service via Operations. |
| `backup create`, `backup verify`, `backup list`, `backup prune` | Управление → Архивы | Fixed directory /root. Preview and pruning are separate actions. |
| `link inspect` | Управление → Пользователи | Reads /etc/mbox-admin/profile.mbox and shows version and exit ID. |
| `site set`, `site status`, `site verify`, `site rollback`, `site caddy` | Сайт VPS / Управление → Сайты | Import from /srv/mbox-import via Operations. Shared Caddy has check, apply and route removal controls. |
| `site relay`, `site relay-rollback` | Управление → Сайты | Check and publish a theme. Rollback uses --apply after confirmation. |

### Why some options require the host

- Run setup, reinitialization and migration in the VPS console. They can replace keys or disconnect the panel itself. Check backup recovery first.
- Verify SSH fingerprints and enter passwords on the VPS. Saved target profiles keep credentials and arbitrary remote destinations out of the web form.
- Site and user import, profile inspection, backups and exports use fixed locations to prevent arbitrary file access as root. Use the CLI for custom paths and writing Asset Links to a file.
- The panel bounds batch changes, masks secrets and filters logs. Use the console for advanced user creation and deletion, diagnostic links and continuous log output so the operator controls the scope and visibility.

## Operational safety

- Never expose the admin socket or SOCKS5 listener directly to the public Internet.
- Back up `/etc/mbox/mbox.conf`, server keys, `/var/lib/mbox/users.db`, subscription state and the subscription-link key.
- Treat generated runtime JSON, database exports, tokens, PSKs and panel session cookies as secrets.
- Use supported CLI/config operations rather than editing generated runtime files.
- Verify the actual egress from the VPS and a refreshed client profile.

Useful checks:

```bash
mboxctl admin status
mboxctl config validate
mboxctl doctor
mboxctl backup list
```

Relay maintenance is available in panel monitoring and via `mboxctl relay rotation status`. See [modes and limits](REG_RU_SHARED_HOSTING.md).

## Clients and the VPS site

Filter clients by ID. The subscription button displays a personal link. The “⋯” menu contains expiry, session, device, traffic and key controls. Sessions show online connections and the limit. Filtering clears the selection for bulk deletion.

The VPS site tab offers five bundled sites. Random selection still needs installation confirmation. Verify HTTPS after changing files. To add the site to a shared virtual host, expand the shared Caddy section and run the check before applying. Removing the route and restoring files are separate actions. See [requirements and rollback](SERVER_QUICKSTART.md).

[Quotas and periods](PERIODS.md) · [API compatibility](COMPATIBILITY.md)

The visible overview and client list refresh every 5 seconds. The open limits dialog refreshes every 3 seconds. Close it with ×, Escape or a click on the backdrop. Use the separate **Общие периоды** tab for bulk changes. Starting REG.RU sampling remains manual.

## REG.RU setup

On the installed Origin VPS run `sudo mboxctl relay setup` (installer option 11). Add `--check` for diagnostics only. For a new profile, provide the SSH user@host, absolute webroot and a separate private directory outside it. Verify the host fingerprint with the provider. Enter passwords only at the SSH prompt.

- `SAVE` checks directories and saves the profile. `DEPLOY` separately confirms relay deployment if HTTPS fails. Check DNS, TLS, hosting logs and FastCGI settings first.
- The wizard automatically configures missing or failed keys for checks, bundled theme publishing and rollback, monitoring and rotation. It retains working keys. The rotation schedule stays unchanged. After changing the domain or templates run `sudo mboxctl relay setup --refresh sites`.
- `REGISTER` backs up and registers the existing index.html and 404.html if there are no other conflicts. Publish separately from the panel. After resolving a problem rerun the command and refresh the access check in the panel.

FastCGI monitoring covers relay processes. Check the hosting provider’s statistics for daily CPU usage across all sites.
