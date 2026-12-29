# Server setup — MBox 1.0.1

[Русский](ru/SERVER_QUICKSTART.md) · [Admin](ADMIN.md) · [Origin operations](ORIGIN_OPERATIONS.md) · [1.0.1 status](STATUS.md)


1.0.1 uses the MBD3-only client/Origin path. Legacy MBD1/MBD2 OPEN is rejected. Use only Origin artifacts built and verified from the reviewed 1.0.1 release source. The release checklist records the exact source revision, artifact identity and checksums.

## Fresh installation

Use a supported Linux VPS with systemd, administrator access, required build packages, configured TLS/ingress and a working local SOCKS5 egress. FastCGI shared hosting is optional; the relay is an ingress, not an exit.

Use tag `v1.0.1` and compare the commit SHA with the [release notes](https://github.com/RegSirius06/mbox/releases/tag/v1.0.1).

```bash
git clone https://github.com/RegSirius06/mbox.git
cd mbox
git checkout --detach refs/tags/v1.0.1
git rev-parse HEAD

bash install.sh --help
bash install.sh --check
```

`--check` is a preflight, not a successful-install test. For a genuinely empty host only:

```bash
sudo bash install.sh --fresh-install
mboxctl doctor
mboxctl config validate
```

Never use `--fresh-install` on an existing deployment. Keep server keys, configuration, SQLite state and subscription material backed up.

## Existing deployment

Schedule a maintenance window. Back up `/etc/mbox/mbox.conf`, server keys, SQLite user state, subscription state and any local relay configuration. Prepare the matched client and Origin artifacts before changing either endpoint.

```bash
bash install.sh --check
sudo bash install.sh --upgrade-origin
sudo bash install.sh --with-subscriptions
mboxctl config validate
mboxctl doctor
```

The Origin upgrade may restart the service and cause sessions to reconnect. Subscription/admin installation is separate. Caddy, remote REG.RU relay and the live QUIC gateway are not automatically migrated by these commands. Verify each component independently and preserve the printed backup paths.

## After installation

- Confirm the Origin service and local SOCKS5 upstream are healthy.
- Confirm explicit `egress_id` values in issued profiles.
- Verify subscription retrieval through the intended TLS frontend.
- Verify a real client connection and the actual egress IP.
- Check QUIC and HTTPS ingress separately.
- Do not expose admin or SOCKS5 ports publicly.

See the [Origin operations handbook](ORIGIN_OPERATIONS.md), [admin guide](ADMIN.md), [subscriptions](MBOX_SUBSCRIPTIONS.md) and [shared-hosting caveats](REG_RU_SHARED_HOSTING.md).

Relay maintenance is available in panel monitoring and via `mboxctl relay rotation status`. See [modes and limits](REG_RU_SHARED_HOSTING.md).

## Static site on a shared Caddy host

Open the HTTPS root of the hostname in `server.origin_url`. The relay has its own hostname. Access the admin panel through an [SSH tunnel](ADMIN.md).

If Origin shares a domain with other applications, preserve their routes. The `--shared` mode expects a single-host block on 443 with explicit proxy paths and a final `file_server`. Caddy expands `import` directives. A separate virtual host can serve the same name on another port.

```bash
mboxctl site status
# Only for initial installation or deliberate replacement
mboxctl site set takt
mboxctl site caddy --shared
# After PLAN_OK, when clients can reconnect
mboxctl site caddy --shared --apply
mboxctl site verify origin
```

Alternatively run `sudo bash install.sh --site-setup`. Skip file replacement to keep your current site. Select `s` for shared Caddy, review the result and enter `APPLY`. This adds only the static site. Configure Origin and subscription routes first.

The check compares the expanded configurations. If paths overlap or the layout is unsupported, stop and inspect the virtual host manually. MBox backs up the config to `/root/mbox-site-backup-*/Caddyfile`, validates it, reloads Caddy and checks the public site. A failed check after writing triggers restoration. WebSockets can disconnect on reload. Test other applications separately.

Switching bundled themes changes live files immediately. Use `mboxctl site rollback` to restore files. Use `mboxctl site caddy --shared --undo` to remove only an intact shared site block. If a matching MBox block is already present, the check reports `ROUTE_ALREADY_INSTALLED` and no reinstallation is needed. Integrate custom paths and custom site directories manually.
