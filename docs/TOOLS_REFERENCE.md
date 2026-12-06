# Repository tools — MBox 1.0.0-rc.1

[Русский](ru/TOOLS_REFERENCE.md) · [Origin operations](ORIGIN_OPERATIONS.md) · [CLI reference](MBOXCTL_REFERENCE.md)

This inventory distinguishes operator tools, development checks and historical experiments. Paths below are relative to the repository root. Read the script and its linked guide before execution; some scripts do not implement `--help` and can perform work even when given unfamiliar arguments. Never run the entire directory as a batch. Use a disposable lab for invasive tests and verify host, component version, target and backup before any deployment.

## Server and hosting tools

| Path | Where / function / reference |
|---|---|
| `install.sh` | VPS, interactive installation and explicit component updates; [operations](ORIGIN_OPERATIONS.md) |
| `tools/deploy-origin-root.sh` | Workstation, read-only SSH preflight by default; `--apply` replaces Origin + CLI only; [operations](ORIGIN_OPERATIONS.md) |
| `tools/install-relay.sh` | Local build/install of relay and CLI, no remote upload or Origin/QUIC restart; `install.sh --relay-only` |
| `tools/build-relay.sh` | Build and validate FastCGI from full source; [relay guide](REG_RU_SHARED_HOSTING.md) |
| `tools/relay-setup.sh` | Interactive optional shared-host deployment wizard; includes dry-run preview, `install.sh --deploy-relay`; [SSH deployment](SAFE_SSH_RELAY_DEPLOY.md) |
| `tools/install-experimental.sh` | Isolated test Origin, separate user/root/service/ports; inspect `install.sh --experimental --help`; [staging](STAGING_ORIGIN.md) |
| `tools/restore-origin.py` | Interactive local software rollback from installer backup, not DB/key/config restore; `install.sh --restore-backup` |
| `tools/installer-progress.sh` | Internal installer progress helpers, sourced by scripts; not a standalone installer |
| `tools/mboxctl/mboxctl.py` | Installed as `mboxctl`; [complete command inventory](MBOXCTL_REFERENCE.md) |
| `tools/mbox-subscription/mbox_subscription.py` | Subscription issuer and CLI; [subscriptions](MBOX_SUBSCRIPTIONS.md) and [operations](ORIGIN_OPERATIONS.md) |
| `tools/mbox-subscription/caddy_route.py` | Subscription Caddy route tooling; review existing config and TLS before deployment |
| `tools/mbox-admin/mbox_admin.py`, `config_ui.py`, `index.html` | Admin service, configuration helpers and UI; use installer `--with-admin` or `--with-subscriptions`; [admin](ADMIN.md) |
| `tools/mbox-admin/deploy-monitor-admin.sh` | Update admin code/UI only, retain rollback; not a complete Origin upgrade |
| `tools/mbox-admin/qr-preflight.sh` | Admin QR preflight; see source/admin guide |
| `tools/mbox-admin/setup-relay-monitor.py`, `relay_monitor_remote.py` | Optional relay monitoring configuration/remote worker; review host/SSH scope; not mandatory for Origin |
| `tools/mbox-audit-vps.sh` | Read-only SSH drift audit of selected source/system files, not private keys/DB; review target first |
| `tools/mbox-relay-rotation.py` | Optional relay worker rotation: `--status` local state, `--dry-run` SSH preflight without signals, `--once` timer operation; leave disabled unless validated with compatible binary |
| `tools/quic-caddy-sync.sh` | Explicit-env `--check`, `--stage`, `--sync`; stages/synchronizes operator-controlled QUIC certs, does not overwrite Caddy files; [TLS guide](QUIC_DOMAIN_TLS.md) |
| `tools/quic-cert-renew.sh` | Optional QUIC renewal, may hold CA private key on VPS; not auto-enabled; [rotation](QUIC_TLS_ROTATION.md) |
| `tools/singbox_route_audit.py` | Route audit, check selected egress configuration; [routing](SINGBOX.md) |
| `tools/staging-health.py` | Staging health checks; use only the intended test instance |
| `tools/fcgi-staging/run.sh`, `origin_stub.py` | Isolated FastCGI test harness and stub, not production components |

## Key, link and network utilities

| Path | Purpose |
|---|---|
| `tools/mbox-key/main.go` | Key generation/derivation; `go run ./tools/mbox-key -h` shows `-mode`, `-private`, `-public`; never overwrite deployed identity to upgrade |
| `tools/mbox-link/main.go` | Import/export helper; `mbox-link` reports supported `export` / `import` modes; treat all profile input/output as secret |
| `tools/mbox-netprobe/main.go` | Network stage diagnostics for an authorized HTTPS URL; `go run ./tools/mbox-netprobe -json -timeout 5s https://YOUR_HOST/PATH`; not authenticated tunnel acceptance |
| `tools/mbox-fingerprint-check.py` | Fingerprint research/checking; results are not a guarantee of traffic indistinguishability |
| `tools/android_socks_probe.py` | Android test connectivity probe; use an authorized lab and do not assume production exposes a TCP SOCKS port |

## Android and release engineering

| Path | Purpose |
|---|---|
| `tools/build-release-apk.sh` | Signed production RC.1 APK build; `MBOX_DIAGNOSTICS=0` or `1`; [release engineering](ANDROID_RELEASE_ENGINEERING.md) |
| `tools/build-apk.sh` | Development APK build helper; do not treat output as published production |
| `tools/build-beta5-production-apk.sh` | Historical-name wrapper; inspect current implementation; prefer release script for RC.1 |
| `tools/check-production-apk.sh` | Structure, production signer and manifest checks |
| `tools/check-unsigned-apk.py` | Structure only; not a signature check |
| `tools/check-diagnostics-apk.py` | Check diagnostic implementation markers for expected `true`/`false` |
| `tools/check-release-docs.py` | Read-only release identity and active documentation/link gate |
| `tools/check-source-layout.py` | Source tree layout gate |
| `tools/secret-scan.sh` | Repository secret scan; review findings, not proof of no secrets |
| `android/tools/build-core.sh` | Native Go core and QUIC build; verify embedded VCS metadata |
| `android/tools/build-debug.sh`, `build-lab-apk.sh` | Debug/lab build paths; not production APKs |
| `android/tools/build-hev-private.sh` | Build patched private HEV dependency; preserve checksum and provenance |
| `android/tools/configure-quic-lab.sh`, `preflight-lockdown.sh` | Android lab setup/checks; not proof of physical leak-freedom |

Example read-only verification of prepared source and already-built production artifact (requires the correct signing pin environment):

```bash
git diff --check
python3 tools/check-release-docs.py
python3 tools/check-source-layout.py
bash tools/check-production-apk.sh dist/release/MBox-1.0.0-rc.1-android-arm64.apk
python3 tools/check-diagnostics-apk.py dist/release/MBox-1.0.0-rc.1-android-arm64.apk false
(cd dist/release && sha256sum -c MBox-1.0.0-rc.1-android-arm64.apk.sha256)
```

Build both variants from the same clean reviewed source. The build script refuses to overwrite an existing artifact. Move previous APKs and their checksums to a private backup directory deliberately before rebuilding. Set `JAVA_HOME` to the required JDK, `ANDROID_HOME` to the SDK, and `MBOX_RELEASE_KEYSTORE`, `MBOX_RELEASE_KEY_ALIAS`, `MBOX_RELEASE_SIGNER_SHA256` to the publisher's externally stored keystore, alias and separately trusted certificate pin. Do not pass the keystore password on the command line.

```bash
MBOX_DIAGNOSTICS=0 bash tools/build-release-apk.sh
MBOX_DIAGNOSTICS=1 bash tools/build-release-apk.sh
python3 tools/check-diagnostics-apk.py dist/release/MBox-1.0.0-rc.1-android-arm64.apk false
python3 tools/check-diagnostics-apk.py dist/diagnostics/MBox-1.0.0-rc.1-android-arm64.apk true
(cd dist/diagnostics && sha256sum -c MBox-1.0.0-rc.1-android-arm64.apk.sha256)
```

Compare the embedded VCS revision of both APKs with the reviewed source by extracting `lib/arm64-v8a/libmbox.so` to a temporary file and running `go version -m` on it. Do not rely on versionName alone: two different RC.1 builds can have the same displayed version. Preserve the original build outputs; copy them into a separate release staging directory and generate checksums for the distribution filenames.

RC.1 has two signed variants of the same ARM64 package/version. Publish the diagnostic build from `dist/diagnostics` as the canonical `MBox-1.0.0-rc.1-android-arm64.apk`. Publish the build from `dist/release` as `MBox-1.0.0-rc.1-android-arm64-no-diagnostics.apk`. Both retain the user-facing Event Log export; only the first includes Debug Tools. The updater selects the canonical asset, so a future RC update may restore Debug Tools. These are not separate applications. A future stable release must increase `versionCode`, retain the publisher signer and publish its non-diagnostic build under the canonical stable filename. Do not distribute either build until its actual source revision, signature, diagnostic markers, shared export markers and digest have been verified.

## Historical and developer-only tools

| Path | Purpose |
|---|---|
| `tools/create-beta44-issues.sh` | Historical issue creation; mutates GitHub, do not rerun for RC.1 |
| `tools/prepare-beta44-prerelease.sh` | Historical release preparation; not the RC.1 publication path |
| `tools/plan-beta5-routes.py` | Historical routing migration planning; inspect source before any use |
| `security/check-linux.sh` | Reproducible Linux security/regression suite; use isolated lab |
| `security/formal/replay.sh`, `replay.py` | Proof replay and evidence checks; [results](../security/formal/RESULTS.md) |
| `security/formal/verify-local-relay.sh`, `verify.sh` | Formal model check scripts; read corresponding research documentation and requirements before executing |

Historical reports are preserved, not rebranded as evidence for RC.1. See [testing](TESTING.md) and [security overview](../security/README.md).
