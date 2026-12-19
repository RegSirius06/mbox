# REG.RU shared-hosting frontend — MBox v1.0.0-rc.3


[Русская версия](ru/REG_RU_SHARED_HOSTING.md) · [RC3 architecture](ARCHITECTURE.md) · [RC3 acceptance status](STATUS.md)

> **RC3 scope:** REG.RU shared hosting/FastCGI is an optional HTTPS ingress, not an Origin or egress. The provider controls CPU/process quotas. The RC3 Origin installation lab did not test a remote REG.RU deployment, and the project has not established a universally safe worker/concurrency level.

## Current RC3 integration

FastCGI remains an optional HTTPS ingress and uses the MBD3 relay path. Remote REG.RU deployment, provider quota headroom and live traffic through a production shared-host account are outside the recorded RC3 acceptance. Keep worker rotation disabled unless separately validated. Do not infer remote deployment acceptance from a local relay build or self-check.

## Historical provider and network observations

The plan-selection, domain-category, mobile allow-list and beta-era measurements below were collected during earlier test periods. They are retained as hypotheses and historical observations, not as current RC3 acceptance evidence. Re-check the provider's current contract, support policy, plan limits and actual account before deployment.

> **Historical beta.4.4 risk note:** shared-host FastCGI CPU/worker exhaustion was identified as a high-priority operational risk. The frontend uses a provider CPU/process budget not controlled by MBox. Aggressive HTTPS polling, idle workers and parallel users can cause throttling or termination; safe concurrency was not measured or guaranteed. Relay self-check validates the binary, not CPU safety. QUIC DATAGRAM bypasses FastCGI and does not solve HTTPS frontend load. Never include credentials or full subscription URLs in issue reports.

## What this project expects

The deployment tested by MBox uses **virtual/shared hosting at REG.RU** as the public HTTPS frontend. The FastCGI relay and ordinary decoy website live there; the MBox origin/server can be a separate VPS in Russia or elsewhere, and the final Internet exit can be another hop again.

```text
Android -> HTTPS -> REG.RU shared hosting/FastCGI -> MBox origin -> sing-box -> exit
```

Do not confuse this with a REG.RU VPS. The value of this topology is the ordinary shared-web-hosting frontend and its network placement.

## Plan selection

REG.RU currently separates Linux shared hosting into speed, economy and VIP groups. For MBox use a normal **speed-class** shared-hosting plan (`Хост-0`, `Хост-1`, `Хост-3` in current REG.RU documentation) rather than the smallest static-page-only economy plan. The reason is not storage: the relay benefits from normal dynamic/FastCGI-capable CPU/I/O headroom and predictable web-host behavior.

REG.RU currently advertises unlimited traffic on shared-hosting plans. Treat that as provider-plan semantics, not as a mathematical/no-policy limit: their contract allows intervention when a nominally unlimited resource creates abnormal load or violates service rules. Unlike many CDN products, the plan is not presented as a simple per-GB egress allowance, but you must still obey current fair-use and acceptable-use rules.

**Provider policy matters.** REG.RU help materials list proxy services among disallowed uses on shared hosting. This repository documents a technically tested frontend topology; it does not grant permission to violate provider terms. Before deployment, verify that your intended use is permitted by the current contract/support policy.

## Identity verification

Hosting customers can be required to complete provider identity verification. Complete it with accurate data. For `.ru/.рф/.su`, Russian rules effective from 2026-09-01 add mandatory administrator identification through ESIA for registration/renewal.

A domain does not have to be registered at REG.RU merely to point at REG.RU shared hosting, but provider/registry identity rules still apply.

## Domain choice and the MegaFon hypothesis

A `.fun` domain has historically worked in the relevant restricted mode on MTS/T2 in this deployment class, while on MegaFon the `.fun` site itself has at times failed in an ordinary browser. That means at least one MegaFon failure mode can occur before MBox.

The next useful test is therefore **not** to change Noise or invent more obfuscation. Put `.fun` and `.ru` hostnames on the same shared-host backend and compare them. A `.ru` name may be treated differently by an operator allow-list/category system, but that is only a hypothesis until measured.

Keep as much as possible identical:

- same shared-host account/webroot/backend;
- same relay;
- same origin;
- same MBox paths;
- same phone/APN/time window;
- valid certificates for both hostnames.

Then run the matrix in [`OPERATOR_TEST.md`](OPERATOR_TEST.md).

## Deploy the relay

Generate the bundle on the MBox admin/origin host:

```bash
sudo mboxctl relay bundle
sudo mboxctl relay paths
```

Deploy the RC3 relay bundle through the **secure SSH** workflow described in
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

## Scheduled relay maintenance in RC3

Origin updates with a saved deployment profile and no prior schedule enable daily full rotation after SSH and health checks. Admin and relay-only installs only stage the timer. The RC2 two-field configuration keeps idle mode. Use the existing saved SSH deploy profile, a private key usable in batch mode and an independently verified host key in root's known_hosts. Never store a password in the profile. Check the URL in server.public_url. The SSH account needs Python with pidfd support, readable /proc and the rotatable relay binary with a valid configuration. Missing capabilities cause refusal.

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


## RC3 sites and background traffic

A fresh installation offers `nebosvod`, `pulse`, `duet`, `pigment` and `takt`. Enter draws once from all five. Set `MBOX_SITE` to skip this selection. Upgrades preserve the installed site. Duet uses a direct browser connection and Pulse can display only information available to the browser.

On an existing Origin, inspect `sudo mboxctl site status`. Run `sudo mboxctl site set random` once or specify a theme. This writes to `/srv/mbox-site`. Preview with `sudo mboxctl site caddy` and add the route with `sudo mboxctl site caddy --apply` for an existing standalone Origin host block. For a new host or complex configuration review `sudo mboxctl origin caddy` and preserve API, subscription and admin routes. Configure HTTPS separately.

Preview the saved SSH target with `sudo mboxctl site relay` and publish with `sudo mboxctl site relay --apply`. Both default to the VPS theme rendered for the frontend domain. Specify the same explicit alternative theme in both commands to override. Run `sudo mboxctl site verify origin` and `sudo mboxctl site verify relay`. Check links and relay health. Existing FastCGI rules must permit static files. The publisher preserves `.htaccess`, recognizes unmodified Private Rooms by hash and refuses collisions with custom files. Replacements are atomic per file. One previous site is kept outside the webroot. Restore with `sudo mboxctl site rollback` locally or `sudo mboxctl site relay-rollback --apply` remotely. Restore Caddy separately from its backup. Inspect the result after SSH interruptions.

Fresh production Origins enable server cover. Upgrades preserve the setting. Run `sudo mboxctl cover test` before `sudo mboxctl cover enable`. Enabling or disabling restarts Origin. Use `sudo mboxctl cover status`, `sudo mboxctl cover disable` and the offline `sudo mboxctl cover simulate --hours 24 --seed 42`. After a random 60–180 second grace the engine selects quiet, casual, active or burst with weights 35/40/20/5 per draw. Real sessions suppress cover. An error ends the profile. Defaults limit one process to 4 attempts per second and 1200 per rolling hour. This consumes hosting resources via your own HTTPS frontend. It adds no phone traffic and offers no guarantee of indistinguishability.

The first explicit rotation enable without saved settings selects a full cycle every 24 hours. Old idle settings persist. DAILY in the new SSH profile wizard selects full mode. A missed cycle can run shortly after activation.
