# RC2 Origin installation, upgrade and rollback acceptance

[Русский](ru/RC2_ORIGIN_INSTALL_ACCEPTANCE.md) · [Overall RC2 status](STATUS.md)


> **RC2 installation evidence — scope note.** This report records a disposable Ubuntu 24.04 lab run against the `ccdb2d8` checkout with a local dependency-bootstrap patch. It is evidence for the scenarios listed below, not a clean replay of the exact final merge commit `ebbb5a9` and not full production/egress acceptance. See [overall RC2 status](STATUS.md).


Date: 2026-12-11 UTC. Tracking: #32.

## Scope and reproducibility

A disposable Ubuntu 24.04 (Noble), amd64 security-lab VM was used as an
initially uninstalled Origin host. The source checkout was `develop/rc.2`,
commit `ccdb2d84928ae07ec28fefd8dd8a89bb8e48e8a9`, with a local installer
patch for dependency bootstrap (`vcs.modified=true` in the Go build metadata).
The tested checkout carried predecessor-candidate build identifiers for the server and CLI. This is a historical lab observation, not the release identity of MBox RC2 and not an artifact-signing check.
No production credentials, public DNS/TLS frontend or remote relay deployment
were needed. Placeholder `.invalid` URLs and two disposable accounts were used.
The observations below are based on the operator's terminal output, not on
an independently replayed complete VM image. Raw private backups and logs are
not included in this repository.

## Acceptance matrix

| Scenario | Result | Evidence |
| --- | --- | --- |
| Missing Go prerequisite | Reproduced | Original interactive installer refused with `Missing tools: go`. |
| Automatic dependency bootstrap | PASS | Patched fresh install installed Ubuntu Go 1.22 packages and selected/downloaded Go 1.23.0 and 1.26.0 for the two modules. Other listed packages were already present. |
| Interactive fresh Origin install | PASS | 11/11 installer steps in 97 s after dependency preparation, including Go builds, relay build/tests, native QUIC build and Python CLI validation. |
| Initial state and service | PASS | Config validated, SQLite integrity `ok`, one enabled user, server key pair present, service active and listening on loopback TCP 18449. |
| Optional remote relay deployment declined | PASS | Operator answered `n`; installer logged that deployment was skipped. No production deployment was requested. |
| Fresh install over an existing installation | PASS | Explicit `--fresh-install` refused the populated deployment. |
| Same-version explicit upgrade | PASS | `--upgrade-origin`, with `GOFLAGS=-tags=mbox_lab_upgrade`, completed 10/10 steps in 9 s. Server binary checksum changed. |
| Existing state after upgrade | PASS | SHA-256 of server key pair, HMAC key, custom systemd unit and native QUIC binary unchanged. All previous configuration values preserved despite file checksum change. Full ordered user-row digest unchanged; two enabled accounts; SQLite integrity `ok`. |
| Pre-upgrade backup | PASS | Online SQLite snapshot integrity `ok`; archived original Origin binary matched pre-upgrade SHA-256. |
| Artificial service failure | PASS (fault reproduced) | Installed server temporarily replaced by a shell stub returning 42; systemd recorded exit 42 and repeated restart attempts. Service then stopped and failed state reset. |
| Explicit software rollback | PASS | `--restore-backup`, selected populated pre-upgrade backup, confirmed `RESTORE`. Installer returned `RESTORE_OK`; original server binary SHA-256 restored, post-upgrade config SHA-256 unchanged, two users present, SQLite integrity `ok`, service active. Restore also verified that the running executable was the restored binary. |
| Post-test cleanup | Operator action | After successful rollback verification the operator manually reinstalled the saved healthy upgraded binary and issued a service start. No subsequent independent checksum/health output was supplied. |

## Dependency bootstrap change

An explicit fresh installation on Ubuntu/Debian checks installed APT packages
and installs missing build/runtime requirements, including a bootstrap Go
compiler when necessary. It prepares the module-specific Go toolchains before
staging MBox software. The read-only `--check` path uses `GOTOOLCHAIN=local`
to avoid an implicit Go toolchain download. Upgrade and panel-only paths do
not invoke APT through this change. Debian, other Ubuntu versions, and the
absence of every listed package were not separately exercised.

## Failure and rollback semantics

The failure was injected **after a successful upgrade**, into the installed
Origin executable. This verifies recovery via the existing manual software
restore workflow, not an automatic rollback of an unsuccessful upgrade.
The restore operation intentionally retains the current configuration and
live database; it does not overwrite them with historical state.
The pre-upgrade backup was selected explicitly. The restore menu also listed
an initial empty-host backup, which is not a suitable software rollback target.
No test of rollback failure or automatic recovery from a failed restore was
performed.

## Remaining coverage and limitations

- The default SOCKS5 upstream on loopback TCP 2080 was absent. `doctor` reported
  `upstream: FAILED` throughout. Origin process and installation acceptance
  passed, but end-to-end VPN egress was not tested on this deployment.
- Native QUIC was built and its installed binary was preserved during upgrade;
  a running gateway, its TLS credentials, DATAGRAM socket ACL/hooks and
  session behavior were not exercised in this VM.
- Subscription service state, tokens and signing keys, custom relay credentials,
  separate admin deployment, and actual remote relay/TLS migration were not
  exercised. Local relay compilation and configuration self-check are not
  equivalent to remote relay acceptance.
- The update was within the same source revision with a different build tag,
  not a migration from a previous release. Fresh install via the interactive
  menu was tested; a separate clean-VM run of the explicit flag was not.
- A fault during the upgrade itself, failed-restore recovery, and a distinct
  second staged host were not tested. No automatic upgrade rollback is claimed.
- Release identity and signed distribution artifacts were not part of this installation test. Verify the exact embedded release identity, signer and checksums in the separate release-artifact acceptance step.

## Verdict

PASS for the exercised local installation, same-version upgrade, state
preservation and explicit software recovery scenarios. The initial missing-Go
blocker was corrected and the correction passed a real fresh installation.
The wider #32 acceptance criteria are not all verified. If this phase is
closed, transfer the remaining deployment/migration checks to a follow-up
issue and link it from #32. Do not interpret this report as certification of a
complete production deployment, end-to-end connectivity, or a successful
cross-release migration.
