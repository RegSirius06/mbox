# Origin operations handbook — MBox 1.0.0-rc.2

[Русский](ru/ORIGIN_OPERATIONS.md) · [Documentation](README.md) · [CLI reference](MBOXCTL_REFERENCE.md) · [Tools](TOOLS_REFERENCE.md)


## 1. Scope and compatibility

Origin is the trusted server endpoint of the MBox tunnel. It authenticates clients, manages logical MBD3 sessions and their physical carriers, enforces account/resource policy and forwards traffic to configured SOCKS5 exits. A FastCGI relay and a QUIC gateway are optional ingress components; neither is an exit or a trusted issuer of client credentials. An administrator-controlled Linux host, its OS and local egress are trusted. Do not expose administration or unauthenticated SOCKS listeners to the public network.

RC2 retains the MBD3-only path and the hardened Noise/BIND/RESUME protocol integration introduced for RC1; it does not restore MBD1/MBD2 fallback. Do not infer compatibility with earlier beta clients from their MBD3 support. Update the client and Origin as a coordinated, tested pair. Preserve accounts, server key pair, PSKs, subscription tokens, explicit egress IDs and TLS trust unless independently rotating them. Wire generation, subscription JSON v2 and Android package/signing identity are separate version dimensions. The historical [RC1 migration guide](RC1_MBD3_ONLY.md) remains relevant to the beta-to-RC transition; see also [security](../security/README.md).

## 2. Prerequisites and component inventory

Use a Linux system with systemd, administrator access, sufficient storage, a trusted source checkout and working DNS/network access. `install.sh --check` checks the presence of Go, Python 3, OpenSSL, curl, tar, systemctl, getent, groupadd and useradd; it prints the native-QUIC Go requirement. Read `go.mod` and `native-quic/go.mod` for the pinned module requirements. The check is not a full installation test and does not download tools. Ensure a working local SOCKS5 egress and provision the required TLS/ingress configuration separately. Do not assume the installer creates a complete public frontend.

| Component | Typical path / unit | Purpose |
|---|---|---|
| Origin | `/usr/local/bin/mbox-server`, `mbox-server.service` | Tunnel termination |
| CLI | `/usr/local/bin/mboxctl` | Operator interface |
| Admin | `mbox-admin.service`, `/run/mbox-admin/admin.sock` | Private administration UI |
| Subscription issuer | `mbox-subscription.service`, loopback port 18450 | Secret subscription URLs |
| Native QUIC | `mbox-quic.service` (deployment-specific) | QUIC ingress; existing gateway managed separately |
| Local egress | e.g. sing-box on loopback | Configured SOCKS5 exits |
| HTTPS frontend | e.g. Caddy; optional FastCGI shared host | External HTTPS ingress |
| Config and keys | `/etc/mbox/mbox.conf`, `/etc/mbox/server.json`, `/etc/mbox/server.key`, `/etc/mbox/server.pub` | Operator source, generated runtime config, identity |
| Account state | `/var/lib/mbox/users.db` | SQLite users and policy |
| Relay | `/usr/local/lib/mbox/relay.fcgi`, `/var/lib/mbox/regru/current` | Local build and generated relay bundle; remote deployment is separate |

Paths can be customized in an isolated installation. Inspect `systemctl show` and `mboxctl origin paths` instead of assuming production defaults. Keep state/keys private and maintain the service account's required permissions. Do not paste configuration, credentials or subscription URLs into support requests.

## 3. Fresh installation on a new VPS

Obtain the release source, verify the release identity, then run from the source directory on the VPS. For an unpublished candidate, use the reviewed commit rather than assuming a tag exists. The RC2 tag is not assumed to exist until publication; use the exact reviewed commit recorded by the release checklist. For example, on a fresh machine after publication:

```bash
git clone https://github.com/RegSirius06/mbox.git mbox
cd mbox
git checkout --detach ebbb5a9e6e657f11d6271e8b4d1001dcccb7590c
```

Before publication use a trusted exact commit instead of the tag (ordinary clone, then `git checkout --detach COMMIT`). If transferring source from a workstation, transfer the full selected commit tree including local Go modules and `third_party`, not just `install.sh` or `server/`. Do not include signing keys, local config, working credentials or built artifacts in a source archive.

```bash
cat VERSION
git rev-parse HEAD
bash install.sh --help
bash install.sh --check
sudo bash install.sh
```

The interactive menu requires a terminal. Without a terminal and without arguments it makes no changes. Choose one operation at a time.

| Item / command | When to use it and what changes |
|---|---|
| 1 / `--fresh-install` | Empty VPS only: new keys, first account, SQLite, Origin and local tools; offers the REG.RU wizard afterwards. Never use to upgrade. |
| 2 / `--with-admin` | Install/update private SSH admin and CLI; restarts admin, not Origin. |
| 3 / `--with-subscriptions` | Install/update the subscription issuer and admin on an existing Origin; no VPN restart. Caddy is separate. |
| 4 / `--check` | Check prerequisites/version without modifying files or services. |
| 5 / `--upgrade-origin` | Update Origin, CLI, client/key/link and local relay; backup and restart Origin. Menu requires `UPGRADE`. Remote REG.RU and QUIC are unchanged. |
| 6 / `--relay-only` | Rebuild local FastCGI and CLI; no REG.RU upload or VPN restart. Usually unnecessary after item 5, which also builds relay. |
| 7 / `--experimental` | New lab instance with its own keys, DB, Linux user, port and service. No production changes or public ingress deployment. See `--experimental --help`. |
| 8 / `--deploy-relay` | Deploy the installed local relay to REG.RU. Saved deployment profile or explicit interactive wizard; dry-run then `DEPLOY`. Remote deploy checks health and attempts rollback on failure. No Origin restart. |
| 9 / `--restore-backup` | Select an installer software backup and confirm `RESTORE`. Restores the local executable set and restarts Origin; current accounts, keys, configuration, subscriptions and remote REG.RU remain unchanged. |
| 0 | Exit without changes. |

The explicit equivalent of option 1 is `sudo bash install.sh --fresh-install`. It refuses an existing installation. Follow the prompts for public HTTPS URL, Origin URL and first account. The installer builds components, backs up relevant existing files, creates a service account, installs binaries/units, initializes state, starts Origin and runs `mboxctl doctor`. The optional first-install relay wizard is separate; declining it leaves the Origin installed. `--with-quic` is deliberately refused: existing QUIC gateways and TLS credentials are managed separately. Fresh install installs the native-QUIC binary but does not automatically configure a working QUIC gateway, Caddy or sing-box.

```bash
sudo mboxctl version
sudo mboxctl config validate
sudo mboxctl doctor
sudo mboxctl resources
sudo systemctl status mbox-server --no-pager
```

Configure the local egress according to [SOCKS routing](SINGBOX.md), then install the admin/subscription service if wanted (section 6). Configure and validate public TLS/ingress using the dedicated guides: [shared hosting](REG_RU_SHARED_HOSTING.md), [native QUIC](../native-quic/README.md), [QUIC domain TLS](QUIC_DOMAIN_TLS.md), [TLS rotation](QUIC_TLS_ROTATION.md). Check each actual service, not just Origin. An unauthenticated relay probe returning 404 checks reachability only. Test a signed RC2 client with a valid profile and confirm the intended exit address. For recorded installer evidence, see [RC2 Origin installation acceptance](RC2_ORIGIN_INSTALL_ACCEPTANCE.md). A dependency preflight is not a successful clean installation test.

## 4. Upgrading an existing deployment

Prepare both matched signed Android APKs and the server source/binary before the maintenance window. Save old APK, old binaries, keys, configuration, a verified SQLite snapshot, subscription data and service units/drop-ins. Warn users of the incompatibility. Ensure console/SSH access independent of the VPN. Active tunnels will be interrupted; do not rely on APTCP to survive an Origin process restart.

```bash
sudo mboxctl status
sudo mboxctl resources
sudo mboxctl config validate
sudo mboxctl doctor
sudo mboxctl backup create
sudo mboxctl backup list
# Verify the actual archive path printed above:
sudo mboxctl backup verify /root/mbox-backup-YYYYMMDD-HHMMSS.tar.gz
```

Use either supported update path, not both just to repeat the operation.

### A. Source installation on the VPS

From the reviewed source directory:

```bash
bash install.sh --check
sudo bash install.sh --upgrade-origin
sudo mboxctl version
sudo mboxctl doctor
```

Or choose menu item 5. This path builds and installs Origin, CLI, local client/key/link tools and local relay; upgrades/migrates configuration and renders runtime config; preserves the existing Origin systemd unit and DATAGRAM ACL hooks; leaves existing QUIC services and remote relay unchanged. It stages renewal tooling without enabling it. Save the printed `BACKUP` directory. Item 9 can roll back software from this backup within the same release; full state recovery remains a manual operation.

### B. Narrow update from a Linux workstation (historical RC1 field-tested procedure; revalidate on the exact RC2 build)

Use this only for an existing root-managed Origin on a compatible target. The target host key must already be independently verified and in SSH known_hosts. For an x86-64 Linux VPS, from the reviewed checkout:

```bash
mkdir -p dist/vps
CGO_ENABLED=0 GOOS=linux GOARCH=amd64 GOAMD64=v1 \
  go build -trimpath -ldflags='-s -w' -o dist/vps/mbox-server ./server
go version -m dist/vps/mbox-server
(cd dist/vps && sha256sum mbox-server > mbox-server.sha256 && sha256sum -c mbox-server.sha256)
read -r -p 'Origin SSH (root@HOST): ' ORIGIN
bash tools/deploy-origin-root.sh --host "$ORIGIN"
```

Compare the embedded VCS revision to the intended source, require a clean build, and check target architecture. The default script invocation is a read-only SSH preflight. Only when ready:

```bash
bash tools/deploy-origin-root.sh --host "$ORIGIN" --apply
```

The script creates a private remote staging directory, copies **only** the binary and CLI, checks their SHA-256, runs `mboxctl backup create` (including test restore), saves previous executables under `/root/mbox-rollback.*`, replaces binaries, restarts Origin, runs `doctor`, and checks the hash of `/proc/<MainPID>/exe` and installed executables. On failure it attempts to restore the previous executables and restart. It is not a full deployment/configuration migration tool; do not use it to create a fresh server or to change subscription/admin/QUIC/relay versions. On success retain the rollback path.

## 5. Post-update and rollback

```bash
sudo mboxctl version
sudo mboxctl config validate
sudo mboxctl doctor
sudo mboxctl resources
sudo mboxctl user count
sudo systemctl show mbox-server -p MainPID -p ActiveState -p FragmentPath
sudo journalctl -u mbox-server -n 50 --no-pager
```

Install the matched signed APK in place (ADB `adb install -r APK` for a test phone); refresh the subscription, check the selected profile, both configured carriers, ordinary network changes, and real application traffic. If a carrier is unavailable, inspect selected transport mode before modifying server files. Do not treat CONNECTED or HTTP 200 alone as full traffic acceptance. Do not update the remote relay merely because its candidate hash differs from the active one.

For rollback, coordinate the matching old client and server versions. For the narrow update, if no configuration/state changes requiring rollback have occurred, restore the saved `mbox-server` and `mboxctl` executables using the exact private rollback directory printed by the script:

```bash
# Run as root; replace the directory with the actual retained rollback path.
B=/root/mbox-rollback.REPLACE_ME
(
  set -euo pipefail
  test -x "$B/mbox-server" && test -x "$B/mboxctl"
  systemctl stop mbox-server
  install -m 0755 "$B/mbox-server" /usr/local/bin/.mbox-server.rollback
  install -m 0755 "$B/mboxctl" /usr/local/bin/.mboxctl.rollback
  mv -f /usr/local/bin/.mbox-server.rollback /usr/local/bin/mbox-server
  mv -f /usr/local/bin/.mboxctl.rollback /usr/local/bin/mboxctl
  systemctl start mbox-server
  mboxctl doctor
)
```

For a full installer software rollback run `sudo bash install.sh --restore-backup` (or item 9). Select a private `/root/mbox-preinstall-*/files.tar.gz` backup. The tool checks regular files of the software set, CLI version and configuration, and prints the old Origin VCS identity. Confirm actual protocol/client compatibility, not merely versionName. After `RESTORE`, it saves a fresh verified state backup and current binaries, stops Origin, replaces the binaries and checks the restarted service. On failure it attempts to restore the previous software set. It does not restore DB, configuration, service units, certificates, remote relay or subscriptions. `mboxctl backup create` archives without binaries are for separate state recovery. Cross-release rollback requires coordinated manual migration; full VPS recovery is not automated.

For the full installer, inspect the backup archive and service/config changes; restore only the matching components. Never replace a live SQLite database using `cp`; stop all writers first and use a verified snapshot and documented restore procedure. Account or token changes made after a backup may be lost if the state is rolled back. `mboxctl backup verify` is an isolated test restore, not an in-place restore command. If the old Android version has a lower versionCode, normal production Android installation may refuse downgrade; do not uninstall blindly or lose profiles. Ensure an independent profile backup and compatible signer first.

## 6. Administration, subscriptions and routing

```bash
sudo bash install.sh --with-admin
# Or separately, for an existing Origin with users/config:
sudo bash install.sh --with-subscriptions
```

Both modes avoid restarting Origin; the second sets up the loopback subscription issuer and admin. Default admin access from a workstation:

```bash
ssh -N -L 127.0.0.1:8765:/run/mbox-admin/admin.sock root@YOUR_VPS
```

Open `http://127.0.0.1:8765/`. Keep admin private. See [admin](ADMIN.md) and [explicit public admin access](MBOX_ADMIN_PUBLIC_ACCESS.md) for controlled alternatives. The panel manages users, expiry, concurrent-session limits, subscriptions, ingress endpoints and exits. Ingress and egress are separate; an egress ID is not a VPN server address. Preserve existing explicit route IDs. Check that the selected local SOCKS5 listener works. Subscriptions are v2, bearer-secret URLs; revoke a user's credentials as well if already-issued profiles must stop working.

For the installed subscription CLI, use `mbox-subscription --help` and subcommand help. Supported groups: `check`, `exit-list`, `exit-set ID NAME UPSTREAM`, `exit-delete ID`, `name-get`, `name-set NAME`, `endpoint-list`, `endpoint-set ID NAME URL`, `endpoint-delete ID`, `issue ID` / `ensure ID`, `revoke-all ID`, `serve --port`. `serve` is the service entry point, not a second production service to launch manually. See [subscriptions](MBOX_SUBSCRIPTIONS.md) for Caddy and token handling. Validate and reload the existing Caddy config separately; never overwrite it with an example.

## 7. Routine maintenance and troubleshooting

- Health: `mboxctl doctor`, `status`, `resources`, `db check`, `config validate`; inspect `mboxctl logs -n 100` or `-f`. Check memory, queues, session counts, available disk, timestamps and exit availability. Do not run `sync --restart` as a first diagnostic step.
- Users: `mboxctl user list`, `user show ID`, `user limit`, `user expiry`, `user rotate`, `user revoke`; see the [CLI reference](MBOXCTL_REFERENCE.md). Treat links/QR/exports as passwords. Concurrent-session policy is not hardware enrollment.
- Backups: create and verify regularly, protect off-host copies, review a `backup prune --dry-run` before deletion. Include subscription and TLS/relay state not covered by a particular archive; confirm coverage, don't assume it.
- Logs: `journalctl -u mbox-server`, `journalctl -u mbox-quic`, `journalctl -u mbox-admin`, `journalctl -u mbox-subscription`; service names vary. Redact secrets and addresses before sharing.
- Connection failures: distinguish physical network loss, selected carrier, failed preflight/authentication, server authorization, unavailable local egress, and resource exhaustion. Check matching client/Origin revisions and account/egress policy. Check [diagnostics](NETWORK_DIAGNOSTICS.md) and [resources](RESOURCES.md).
- Relay: local build, remote deployment, status, health, statistics, authorized benchmarks and rollback are separate operations. See [shared hosting](REG_RU_SHARED_HOSTING.md); do not load test production without explicit authorization. A provider quota may limit availability even when all local checks pass.
- Certificates: inspect actual deployed TLS identity and expiry; use the [QUIC TLS guides](QUIC_TLS_ROTATION.md) for rotation. Do not enable a timer or replace trust anchors without coordinated client provisioning.
- Isolated testing: use `bash install.sh --experimental --help` and a separate staging root/identity/ports. Never point staging credentials or tests at production. See [staging](STAGING_ORIGIN.md) and [test guide](TESTING.md).
