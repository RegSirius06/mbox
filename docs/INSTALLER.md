# Installer, upgrades and recovery

[Handbook](README.md) · [Русский](ru/INSTALLER.md)

From the verified checkout on the target host, run `sudo bash install.sh` in an interactive terminal. Each number selects one action. For scripts use the corresponding flag and review its prompts first. Running the installer without flags outside a terminal does not install anything.

| Menu | Flag | When to choose it | Impact |
| --- | --- | --- | --- |
| 1 | `--fresh-install` | [First installation](FIRST_SERVER.md) | Creates keys and the first account. Starts Origin. Refuses an existing installation. |
| 2 | `--with-admin` | Install or refresh the panel and CLI | Restarts the panel, keeps Origin running. |
| 3 | `--with-subscriptions` | Update subscription and panel files | Restarts subscriptions and refreshes an active panel. Check the reverse proxy separately. |
| 4 | `--check` | Check prerequisites | Read-only. Does not test a connection. |
| 5 | `--upgrade-origin` | Upgrade the production service | Backs up software and restarts Origin. Active connections can drop. |
| 6 | `--relay-only` | Prepare relay tools locally | No upload or service restart. |
| 7 | `--experimental` | Isolated lab installation | Uses a separate staging directory. |
| 8 | `--deploy-relay` | Deploy to the configured REG.RU host | Review the remote target and confirm the deployment. |
| 9 | `--restore-backup` | Roll back Origin software | Keeps current users and configuration. Restarts the service. |
| 10 | `--site-setup` | Add a website or integrate an existing host | File changes can take effect immediately. A web server reload may interrupt connections. |
| 0 | — | Exit | No changes. |

## Upgrade a working server

1. Identify the current server revision and compatible Android version. Stage a verified checkout of the target release separately. Schedule downtime for **5** or **9**.
2. Back up `/etc/mbox`, panel credentials, user and subscription databases, subscription link key, service overrides, frontend and relay settings. Use a consistent SQLite backup and protect its contents. Verify you can restore it.
3. Run **4** from the target checkout. Resolve failed checks. Choose **5** when ready and confirm with `UPGRADE`. Save the backup path. Passing the flag directly skips this menu confirmation.
4. Use **2** or **3** for those components as needed. Review TLS, QUIC, the remote relay and Caddy separately.
5. Check the commands below. Refresh a test subscription and verify real phone traffic and the exit address.

```bash
sudo mboxctl config validate
sudo mboxctl doctor
sudo mboxctl admin status
sudo mboxctl backup list
```

## If the upgrade fails

Stop and retain the diagnostics privately. Match the backup with the installed revision before selecting **9**. Confirm the old software can read the current configuration and data. If the schema changed, plan a coordinated data restore before proceeding. Never reinitialize an existing server to fix an upgrade. Repeat the checks above.

## Website on the Origin domain

Choose **10**. Skip file replacement for routing changes only. Typing `SITE` enables replacement of managed files. Review the Caddy plan before applying it and preserve existing routes. Check `sudo mboxctl site status` and `sudo mboxctl site verify origin`. The command `sudo mboxctl site rollback` restores site files. Caddy routes are managed separately. [Shared host details](SERVER_QUICKSTART.md)

With [billing periods](PERIODS.md), include MBOX_ACCESS_DIR in backups. Older Origin binaries cannot read version 2 records. Match data and software versions before rollback.

## Coordinated Origin and QUIC upgrade for 1.0.1

Use this procedure on an existing installation with one active gateway, `mbox-quic.service` or `mbox-native-quic.service`, running `/usr/local/bin/mbox-native-quic`. Keep independent SSH access outside this VPN. Take a VPS snapshot or consistent state backups using the previous section. Allow disk space for builds and backups.

On Arch, review the Git index and run `bash tools/check-local.sh --full`. Run `bash tools/stage-stack.sh root@HOST` with an already verified SSH host key. It packages server sources from the index, checks SHA-256 on the VPS and runs the preflight. Uploaded sources remain in a private STAGE directory. This step does not restart services.

Run the printed Apply command during a maintenance window. The command `python3 -B tools/upgrade-stack.py --apply` runs the Origin installer, replaces the production gateway separately and updates previously active subscriptions and admin services. Restarts interrupt connections. Remote REG.RU relay files, active Caddy routes, the staging gateway and certificates stay unchanged. Record BACKUP, QUIC_BACKUP and SUBSCRIPTIONS_BACKUP when present.

Status checks process images, the UDP socket, local upstream TCP connectivity and signed Origin responses. Compare counters before and after a phone test. The probe_accepted counter records accepted probes. The open_accepted counter includes fresh and resumed registrations. Counters aggregate all clients since process startup. The open_busy counter counts only Origin admission failures. The gateway logs `GATEWAY_BUSY` at most once per second per stage (`OPEN`, `DATA` or `CLOSE`). Two of its 16 slots are protected from ordinary traffic. One is exclusive to OPEN and the other also accepts a bodyless CLOSE or DETACH. Origin reserves the smaller of two and one eighth of its limit rounded down. A single reserved slot is exclusive to OPEN. At the VPS gateway up to 14 more UP or DOWN requests may wait up to 150 ms for a shared slot before their bodies are read. No new work is admitted past that bound.

A failed gateway activation triggers an attempt to restore the previous gateway binary. To restore it manually from STAGE, run `python3 -B tools/upgrade-stack.py --restore-quic /root/mbox-quic-backup.XXXXXXXX` with your own backup path. For Origin, use option 9 after checking version compatibility. Check both services after rollback. Each stage is independent. A panel failure leaves the upgraded Origin installed. There is no automatic database or configuration rollback. Finish testing with a real phone over Wi-Fi and cellular.
