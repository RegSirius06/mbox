<!-- MBOX-BETA52-DOCS -->
> **Preparing 1.0.0-beta.5.2.** Target public versionCode 14. The current private build still identifies as 1.0.0-beta.5.1 (versionCode 13); do not publish it as 5.2. [Status and release gates](BETA52_STATUS.md).

Keep explicit egress IDs and account/credential state. MBD3 enablement is an Origin configuration decision; do not expose admin or SOCKS ports publicly.

> Earlier examples and observations below belong to their described version; verify against current architecture and actual deployment.

# Administration — 1.0.0-beta.5.2
[Русский](ru/ADMIN.md) · [Server setup](SERVER_QUICKSTART.md)

Keep the web admin private by default. Connect from your workstation using `ssh -N -L 127.0.0.1:8765:/run/mbox-admin/admin.sock root@YOUR_VPS` and open `http://127.0.0.1:8765/`. Public access is optional and requires explicit TLS/access control; see [public admin access](MBOX_ADMIN_PUBLIC_ACCESS.md).

Manage users, expiry, concurrent-session limits, subscriptions, ingress endpoints and country exits in the panel. Configure explicit exit IDs and working local SOCKS5 endpoints. Ingress URLs and exits are different objects. There is no implicit legacy default route for an absent egress. Preserve stable IDs, PSKs and subscription URLs. Verify the exit from the VPS and with a refreshed client profile. Do not expose SOCKS5 or admin directly to the public network.

CLI examples (replace the example user):

```bash
mboxctl user add alice --max-devices 2 --days 30
mboxctl user devices alice 3
mboxctl user expiry alice --days 30
mboxctl resources
mboxctl config validate
mboxctl doctor
mboxctl backup list
```

Concurrent session limits are not a hardware enrollment system. Keep `/etc/mbox/mbox.conf`, generated `server.json`, server keys, `/var/lib/mbox/users.db`, and subscription data backed up; do not publish them. Check generated exit configuration permissions (`root:mbox 0640`). Prefer supported config/CLI operations over manual runtime JSON edits. See [subscriptions](MBOX_SUBSCRIPTIONS.md), [resources](RESOURCES.md), and [shared hosting](REG_RU_SHARED_HOSTING.md).
