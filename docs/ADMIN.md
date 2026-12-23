# Administration — MBox 1.0.0-rc.3

[Русский](ru/ADMIN.md) · [Server setup](SERVER_QUICKSTART.md) · [CLI reference](MBOXCTL_REFERENCE.md)


The browser Control Center is the Origin administration panel included in MBox v1.0.0-rc.3. It is not a browser VPN client. Keep it private by default. A component-local display label does not define the product release or wire-protocol generation. The preferred access path is an SSH tunnel to the private Unix socket:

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
