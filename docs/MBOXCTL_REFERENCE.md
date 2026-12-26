# mboxctl command reference — MBox 1.0.0-rc.3

[Русский](ru/MBOXCTL_REFERENCE.md) · [Origin operations](ORIGIN_OPERATIONS.md) · [Implementation](../tools/mboxctl/mboxctl.py)

The installed `mboxctl` is the administration CLI, not a tunnel client. Run on the intended Origin with appropriate privileges. Use `mboxctl GROUP COMMAND --help` for the precise argument grammar; do not assume every optional flag is valid for every subcommand. `ID`, `PATH`, `KEY`, `VALUE` and capitalized names are placeholders. Run read-only checks before changes, keep verified backups, and keep secret output off shared terminals and logs. The `mboxctl version` command reports the CLI build identifier; compare the deployed binary with the release source revision and build manifest to establish provenance.

[Find commands in the panel](ADMIN.md)

The panel supports `cover simulate --hours 24 --seed 1`, `logs --lines 80` and `user expiry ID --days 30`. The latter replaces the expiry with 30 days from now. To extend existing time use `user renew`.

For `relay bench`, select 1–500 requests, 1–20 requests per second, 1–16 concurrent workers and a 1–15 second timeout. The CLI also limits concurrency to twice the configured slot count. The panel requires a rate allowing dispatch within 210 seconds. The service stops the job after 240 seconds. Start with a short measurement on your own installation.


## General and service operations

| Command | Purpose / effect |
|---|---|
| `mboxctl version` | Installed CLI version; not proof of running Origin revision |
| `mboxctl status` | Origin status |
| `mboxctl resources` | Limits, process/cgroup and runtime resource counters |
| `mboxctl doctor` | Configuration, database, keys, upstream and service checks |
| `mboxctl logs -n 100` / `logs -f` | Recent/follow service logs |
| `mboxctl server status` | Service status |
| `mboxctl server start` / `stop` / `restart` | Change service state; interruption possible |
| `mboxctl sync` | Regenerate runtime config and request auth reload |
| `mboxctl sync --restart` | Regenerate and restart; interrupts sessions |
| `mboxctl db check` / `db vacuum` | Database integrity / maintenance; schedule vacuum appropriately |
| `mboxctl admin status` | Admin service status |

## Configuration and initialization

| Command | Purpose / effect |
|---|---|
| `mboxctl init` | Initialize a new installation interactively |
| `mboxctl init --force` | **Destructive** reinitialization after backup, not an upgrade |
| `mboxctl migrate legacy --server-json PATH` | Migrate legacy config; only for the appropriate old installation |
| `mboxctl config show` | View operator configuration; treat output as sensitive |
| `mboxctl config get KEY` | Read a setting |
| `mboxctl config set KEY VALUE` | Modify an existing `section.key`; except for `quic`, restarts Origin and regenerates Origin/relay bundles |
| `mboxctl config upgrade` | Upgrade configuration schema |
| `mboxctl config validate` | Validate operator configuration |
| `mboxctl origin paths` | Show Origin path information |
| `mboxctl origin caddy` | Display Caddy configuration guidance; review before applying |
| `mboxctl site set [theme]` / `status` / `rollback` | Install, inspect or restore the VPS site |
| `mboxctl site caddy [--apply]` | Preview or add the Origin domain route |
| `mboxctl site caddy --shared [--apply / --undo]` | Check a shared host with imports, apply or remove the site block. Choose at most one flag. |
| `mboxctl site verify origin` / `relay` | Check the published website over HTTPS |
| `mboxctl site relay [theme] [--apply]` / `relay-rollback [--apply]` | Preview, publish or restore using the saved SSH profile |
| `mboxctl cover status` / `test` | Inspect/test optional cover settings |
| `mboxctl cover enable` / `disable` | Change optional cover setting and restart Origin |
| `mboxctl cover simulate --hours 24 --seed 1` | Simulate cover schedule; not a deployment or security proof |

`init` also supports `--public-url`, `--origin-url`, `--base-path`, `--first-user`, `--listen`, `--upstream`, `--max-slots`, `--max-body-bytes`, `--relay-runtime-dir`. Do not reinitialize to upgrade to RC3; use the supported Origin upgrade procedure. `migrate legacy` optionally accepts public and Origin URL overrides. Source configuration and runtime JSON are different; use supported operator configuration commands and avoid hand-editing generated JSON. After a change, validate and follow the specific operation's reload/restart requirements; do not automatically restart every service.

### Configuration keys and limits

Use `section.key`, e.g. `mboxctl config get limits.max_sessions_global`. `config set` cannot create arbitrary keys. Changing `quic` modifies saved profile settings only; it does not reconfigure a running TLS gateway. Other sections are validated and saved, then Origin is restarted and the local relay/Origin files regenerated. Schedule an interruption. `cover enable/disable` also restarts Origin.

| Section | Keys and meaning |
|---|---|
| `server` | `listen`, `upstream`, `public_url`, `origin_url`, `base_path`, `server_private_key`, `server_public_key`, `origin_hmac_secret`, `credential_dir`, `credential_reload_socket`, `enable_udp`, `enable_udp_lab`, `aptcp_buffer_bytes` |
| `relay` | `max_slots` (1–128; default 4), `max_body_bytes` (2097152), `runtime_dir` (private directory) |
| `quic` | `enabled` (default false), `url`, `server_name`, `ca_file` |
| `auth` | `require_authenticated_control` must be true; legacy settings cannot re-enable the previous protocol |
| `camouflage` | `open_path`, `up_path`, `down_path`, `close_path`, `content_type`, `down_max_bytes`, `up_max_bytes`, `padding_classes`, `padding_extra_class_percent`, `padding_random_max_bytes`, `batch_min_bytes`, `noise_chunk_min_bytes`, `noise_chunk_max_bytes`, `idle_min_ms`, `idle_max_ms`, `wake_min_ms`, `wake_max_ms`, `active_jitter_percent`, `active_min_ms`, `active_max_ms`, `active_backoff_max_ms`, `failure_timeout_ms`, `retry_min_ms`, `retry_max_ms` |
| `cover` | `enabled` (true on fresh production Origins, existing choice preserved), `path`, `status_file`, `idle_after_ms`, `start_grace_min_ms`, `start_grace_max_ms`, `max_rps`, `max_requests_per_hour`, `request_timeout_ms`, `quiet_weight`, `casual_weight`, `active_weight`, `burst_weight` |

`server.aptcp_buffer_bytes` accepts 65536–5242880 (default 5242880). URLs must use HTTPS; `public_url` must end with `base_path`, which starts with `/` and does not end with `/`. Credential paths must be absolute. Do not change server keys or routes without a separate migration plan.

| `limits` key | Source default |
|---|---:|
| `max_sessions_global` | 128 |
| `default_max_sessions_per_client` | 4 |
| `max_streams_per_session` | 128 |
| `max_total_streams` | 1024 |
| `max_stream_opens_per_second` | 32 |
| `max_session_opens_per_minute` | 180 |
| `max_concurrent_handshakes` | 32 |
| `max_concurrent_http_requests` | 64 |
| `max_handshake_attempts_per_second` | 64 |
| `max_down_queue_bytes` | 4194304 |
| `max_down_replay_bytes` | 8388608 |
| `global_queued_bytes` | 67108864 |

These are defaults, not a description of a configured server. Inspect `resources` and test before raising limits. See [resources](RESOURCES.md). Configuration validation checks syntax and ranges, not network reachability or the safety of every topology.

## Users and provisioning

| Command (after `mboxctl user`) | Purpose |
|---|---|
| `add ID [ID ...]` | Create one or more users; optional `--count`, `--prefix`, `--width`, `--note`, `--max-sessions` / `--max-devices`, `--unlimited`, `--days`, `--expires-at` |
| `import CSV_FILE` | Import CSV: required `id`, optional `label`, `note`, `max_sessions`, `expires_at`; new random PSKs, duplicates rejected |
| `list [--enabled] [--revoked]`, `show ID`, `count` | Inspect users |
| `rename ID NEW_ID` | Rename; verify issued profiles and subscription mappings afterwards |
| `enable ID`, `disable ID`, `revoke ID` | Modify access state; check impact on existing sessions |
| `rotate ID [--print-link] [--name NAME]` | Rotate PSK, enable user and clear revocation; old credentials cannot open new sessions |
| `limit ID N`, `devices ID N` | Set concurrent-session policy; alternatively `--unlimited` |
| `limits ID` | Installations, traffic and schedule. Use `--devices` for installations. The `user devices` alias changes the session limit |
| `periods --period-days N` | Preview a bulk change. Review the result before using `--apply HASH`. See [Periods](PERIODS.md) |
| `expiry ID --days N` / `--at DATE` / `--clear` | Set/remove expiry |
| `renew ID DAYS` | Renew expiry |
| `delete ID [ID ...]` | Delete users; confirmation required unless explicitly using `--yes` |
| `link ID --egress-id EGRESS` | Generate secret direct profile |
| `app-link ID --egress-id EGRESS` | Generate secret app link |
| `qr ID --egress-id EGRESS` | Generate secret QR; optional `--app-link` |
| `export ID --egress-id EGRESS --output PATH` | Export profiles; optional `--all-enabled`, `--no-qr` |

For `link`, `app-link`, `qr`, optional arguments include `--name`, `--network-debug`, `--android-http-stack {cronet,go}`, `--deterministic-transport`, `--quic-url`, `--quic-ca-file`, `--quic-server-name`. These are provisioning controls; use the documented TLS trust settings and avoid diagnostic flags in ordinary profiles. Explicit egress selection is mandatory for these commands and export. Treat the results as credentials. The device/session limit does not attest physical device ownership. See [subscriptions](MBOX_SUBSCRIPTIONS.md) and [security](../security/README.md).

Example on a configured server, with an existing valid egress ID `exit1`:

```bash
mboxctl user add alice --max-devices 2 --days 30
mboxctl user show alice
mboxctl user devices alice 3
mboxctl user expiry alice --days 30
mboxctl user link alice --egress-id exit1
```

Send the resulting link over a confidential authenticated channel. Do not copy it into issue reports. Revoking a subscription URL does not revoke already imported credentials; revoke the account or rotate its PSK as appropriate.

## Relay management

These commands control the optional relay on an authorized hosting account. They are distinct from updating Origin. See [shared hosting](REG_RU_SHARED_HOSTING.md) and [safe SSH deployment](SAFE_SSH_RELAY_DEPLOY.md).

| Command (after `mboxctl relay`) | Purpose |
|---|---|
| `setup` | Checks HTTPS and REG.RU access. Automatically configures missing or failed SSH keys. Publish the site separately. |
| `setup --check` | Checks access without installing keys or changing the profile |
| `setup --refresh sites` | Reinstalls publishing rules after theme or domain changes. Also accepts `checks`, `monitor`, `rotation`. |
| `bundle [--output PATH]` | Generate relay bundle |
| `paths` | Print local relay paths |
| `configure --ssh HOST --remote-dir DIR --remote-private-dir DIR` | Configure deployment target |
| `deploy --dry-run` | Preview target and deployment; review before applying |
| `deploy` | Explicit upload using selected deployment options; save backup ID |
| `rollback --ssh HOST --remote-dir DIR --remote-private-dir DIR --backup-id ID` | Restore specified remote backup (`latest` is default) |
| `status` | Local/remote candidate hash and deployment status; optional SSH/directory overrides |
| `test` | Unauthenticated reachability probe; HTTP 404 is expected, not end-to-end authentication |
| `stats` | Slot and worker statistics |
| `bench --requests 12 --concurrency 1 --rps 1 --timeout 5 --confirm` | Small authorized benchmark; not a production stress test |

Deploy flags include `--ssh`, `--ftp-host`, `--ftp-user`, `--ftp-plain`, `--remote-dir`, `--remote-private-dir`, `--origin-config`, `--relay-binary`, `--relay-sha256`, `--skip-health-check`. Prefer authenticated SSH, preserve existing frontend and backup, and leave health checks enabled. Publish site files separately with `mboxctl site relay`. Plain FTP risks credential exposure. `--skip-health-check` bypasses automatic health check/rollback and is not normal maintenance. A hash mismatch is not by itself a fault: the active remote binary may be an intentionally retained older build.

## Backup and other utilities

| Command | Purpose |
|---|---|
| `mboxctl backup create [--output PATH]` | Create backup and perform isolated test restore |
| `mboxctl backup verify PATH` | Verify/test restore without replacing live state |
| `mboxctl backup list [--directory DIR]` | List backups (default `/root`) |
| `mboxctl backup prune --keep 3 --dry-run` | Preview pruning; remove dry-run only after review |
| `mboxctl link inspect PATH --redact` | Inspect a local profile with redaction; still review output |
| `mboxctl android assetlinks --sha256-cert SHA256 [--output PATH]` | Generate Android App Links association data for the publisher certificate |

`backup create` archives the current `MBOX_ETC` directory (normally `/etc/mbox`) as `etc-mbox` plus an online SQLite `users.db` snapshot, mode 0600. It is not a full copy of `/var/lib/mbox`, binaries, units or external keys/data. Back up missing components separately. There is no general `mboxctl backup restore` subcommand in this parser. Follow the [rollback procedure](ORIGIN_OPERATIONS.md) and check the archive contents, subscription state, credentials and service configuration before restoring. Do not overwrite a live SQLite database. Keep an independent copy of the publisher certificate fingerprint; an APK file hash and certificate hash are different values.

[Quotas and periods](PERIODS.md) · [API compatibility](COMPATIBILITY.md)
