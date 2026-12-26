# REG.RU shared hosting for MBox 1.0.0

[Русский](ru/REG_RU_SHARED_HOSTING.md) · [Architecture](ARCHITECTURE.md) · [Release readiness](STATUS.md)

Use **shared hosting without root access** for the site and the optional FastCGI HTTPS relay. The MBox Origin runs on a separate VPS. Run the `sudo mboxctl` commands below on the Origin.

> **Before paying**, confirm that the provider permits this use. [REG.RU's plan guide](https://help.reg.ru/support/hosting/zakaz-hostinga-rabota-s-uslugoy/sovety-po-vyboru-tarifa-hostinga) lists proxy services among its restrictions. Deploy the relay only where permitted. Buying VIP does not grant permission.

## Choose a plan

- **Skip Хост-Лайт (Lite).** This deployment requires SSH. Also check that you can run a custom FastCGI handler and make outbound connections to the Origin.
- **For a small group**, a standard plan with those features may suffice. Test concurrent connections and check process and CPU limits.
- **For a large audience**, start with VIP and load-test before rollout. Disk space and advertised unlimited traffic do not predict concurrent capacity.

## Choose a domain

We recommend `.ru` for a new setup. It had the lowest combined purchase and renewal cost when we compared options for this project. Check both prices before paying. You can keep an existing domain.

REG.RU may already require passport details and [identity verification](https://help.reg.ru/support/pravovyye-voprosy/personalnyye-dannyye/protsedura-identifikatsii-personalnykh-dannykh) for hosting. Check with the registrar for any additional requirements for a `.ru` administrator.

**The tested `.fun` domain now works on MegaFon.** A DNS cache may have retained the old IP after an address change. The cause was never confirmed. This observation gives no reason to rule out the entire domain zone. [Check DNS after an address change](OPERATOR_TEST.md)

## Deploy the relay

Generate the bundle on the MBox admin/origin host:

```bash
sudo mboxctl relay bundle
sudo mboxctl relay paths
```

Deploy the 1.0.0 relay bundle through the **secure SSH** workflow described in
[`SAFE_SSH_RELAY_DEPLOY.md`](SAFE_SSH_RELAY_DEPLOY.md). It requires explicit
`--remote-private-dir`, `--origin-config` and `--relay-binary` inputs, and
supports `--dry-run` and `relay rollback`. It never silently uses the old
binary template or generates a fresh HMAC key. It also checks HTTP health
and rolls back on failure.

FTPS deployment is **disabled for HMAC-protected relay bundles**, because a shared-host
FTP jail often cannot access an HMAC-key directory outside the webroot.
Normal deployment preserves the website and `.htaccess`. The old `--site` flag now stops with instructions to use `mboxctl site relay` separately.

## Verify the frontend

```bash
sudo mboxctl relay test
```

An unauthenticated transport probe normally receives an ordinary 404. For operator diagnosis use `tools/mbox-netprobe` and the stage diagnostics rather than interpreting one browser error as proof of the failure layer.

## Historical white-list qualification (2026-11-05)

On 2026-11-05 a single Android device running the updated beta.2.2 code (now beta.3) connected via this unchanged REG.RU FastCGI frontend to the RU VPS under active mobile allow-list restrictions; Telegram and web traffic worked. Carrier was not identified. This does not establish cross-carrier compatibility, future availability, or leak-free behavior. Published beta.2.1 APK is incompatible with strict origin `cmac`.

## Provider references checked for this guide

- REG.RU shared hosting / FAQ: https://reg-panel.reg.ru/hosting/shared
- REG.RU plan-selection guide: https://help.reg.ru/support/hosting/zakaz-hostinga-rabota-s-uslugoy/sovety-po-vyboru-tarifa-hostinga
- REG.RU identity procedure: https://help.reg.ru/support/pravovyye-voprosy/personalnyye-dannyye/protsedura-identifikatsii-personalnykh-dannykh

Provider plans and terms change; re-check them before deployment.


### FastCGI worker recycling after deployment

A successful relay upload replaces the executable on disk, but `mod_fcgid` may
keep workers running the old (deleted) ELF. The deploy and rollback scripts now
recycle **only stale relay workers belonging to the SSH account and the exact
configured webroot**, before the HTTP health probe. The new workers start on
the next request. An upload made manually with `scp` does **not** run this step;
use `mboxctl relay deploy` for upgrades. In-flight HTTP requests on recycled
workers may be interrupted; arrange a maintenance window for production.

## Scheduled relay maintenance in 1.0.0

Origin updates with a saved deployment profile and no prior schedule enable daily full rotation after SSH and health checks. Admin and relay-only installs only stage the timer. The legacy two-field configuration keeps idle mode. Use the existing saved SSH deploy profile, a private key usable in batch mode and an independently verified host key in root's known_hosts. Never store a password in the profile. Check the URL in server.public_url. The SSH account needs Python with pidfd support, readable /proc and the rotatable relay binary with a valid configuration. Missing capabilities cause refusal.

When the default Python lacks signal.pidfd_send_signal, the restricted key helper tries /usr/bin/python3.12. If os.pidfd_open is absent, it opens /proc/PID as a process descriptor, verifies signal 0 and checks for exit through that directory. If the required operations fail, rotation stops. Signals are never sent by numeric PID.

To refresh an existing helper, run `python3 tools/setup-rotation-key.py` as root on Origin from the updated source with normal SSH access. This reuses the saved target's key and replaces the hosting-side helper. After ROTATION_KEY_OK, verify the dry run and enable the schedule separately. No FastCGI rebuild is required.

```bash
sudo mboxctl relay rotation status
sudo mboxctl relay rotation dry-run --mode full
sudo mboxctl relay rotation enable --mode full --hours 24
sudo mboxctl relay rotation restart
sudo mboxctl relay rotation enable --mode idle --hours 24
sudo mboxctl relay rotation disable
sudo mboxctl relay rotation uninstall
```

These commands illustrate separate choices. Restart is immediate even with the schedule off and can interrupt all HTTPS sessions. Disable stops the timer and preserves settings. Uninstall also removes both systemd units. The monitoring page provides the same operations except uninstall. Idle asks at most one eligible worker to drain. Full mode checks the complete matching worker set under the SSH UID, pins each exact executable with a pidfd, sends TERM and waits for exit. Apache should spawn replacements on demand. HTTP 200 on /health alone cannot confirm tunnel recovery.

One Origin coordinates deployment, rollback, profile changes and maintenance with a non-blocking lock. Do not schedule from multiple VPSs. The timer checks once a minute. Full cycles of 1–168 hours start at the last successful Origin update. Relay uploads preserve that anchor. An older installation without a recorded deploy uses first activation as its initial anchor. Skipped health checks, failed deploys and rollback do not advance it. The private schedule under /var/lib/mbox/relay-rotation survives reboot and catches up once. SSH preflight failure defers the operation. An uncertain reply after the operation is claimed requires inspection before a manual retry. Three failed HTTPS checks allow one recovery attempt, followed by at most three more checks. Review the unit journal and status fields, confirm independent QUIC and inspect real HTTPS traffic. The cause of the reported HTTP 500 is unconfirmed.


## 1.0.0 sites and background traffic

A fresh installation offers `nebosvod`, `pulse`, `duet`, `pigment` and `takt`. Enter draws once from all five. Set `MBOX_SITE` to skip this selection. Upgrades preserve the installed site. Duet uses a direct browser connection and Pulse can display only information available to the browser.

On an existing Origin, inspect `sudo mboxctl site status`. Run `sudo mboxctl site set random` once or specify a theme. This writes to `/srv/mbox-site`. Preview with `sudo mboxctl site caddy` and add the route with `sudo mboxctl site caddy --apply` for an existing standalone Origin host block. For a new host or complex configuration review `sudo mboxctl origin caddy` and preserve API, subscription and admin routes. Configure HTTPS separately.

Preview the saved SSH target with `sudo mboxctl site relay` and publish with `sudo mboxctl site relay --apply`. Both default to the VPS theme rendered for the frontend domain. Specify the same explicit alternative theme in both commands to override. Run `sudo mboxctl site verify origin` and `sudo mboxctl site verify relay`. Check links and relay health. Existing FastCGI rules must permit static files. The publisher preserves `.htaccess`, recognizes unmodified Private Rooms by hash and refuses collisions with custom files. Replacements are atomic per file. One previous site is kept outside the webroot. Restore with `sudo mboxctl site rollback` locally or `sudo mboxctl site relay-rollback --apply` remotely. Restore Caddy separately from its backup. Inspect the result after SSH interruptions.

Fresh production Origins enable server cover. Upgrades preserve the setting. Run `sudo mboxctl cover test` before `sudo mboxctl cover enable`. Enabling or disabling restarts Origin. Use `sudo mboxctl cover status`, `sudo mboxctl cover disable` and the offline `sudo mboxctl cover simulate --hours 24 --seed 42`. After a random 60–180 second grace the engine selects quiet, casual, active or burst with weights 35/40/20/5 per draw. Real sessions suppress cover. An error ends the profile. Defaults limit one process to 4 attempts per second and 1200 per rolling hour. This consumes hosting resources via your own HTTPS frontend. It adds no phone traffic and offers no guarantee of indistinguishability.

The first explicit rotation enable without saved settings selects a full cycle every 24 hours. Old idle settings persist. DAILY in the new SSH profile wizard selects full mode. A missed cycle can run shortly after activation.
