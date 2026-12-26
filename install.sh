#!/usr/bin/env bash
# MBox staged installer: explicit production actions only.
# Preserve existing mbox-quic and mbox-quic-staging; no implicit origin restart.
set -euo pipefail
umask 077
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
source "$ROOT/tools/installer-progress.sh"
pick_site() {
  site_name=${MBOX_SITE:-}
  if [[ -z "$site_name" && -t 0 ]]; then
    echo 'VPS site: nebosvod (cloud atlas), pulse (network), duet (chat), pigment (photos), takt (music)'
    read -r -p 'Site name [-1 = your static directory, Enter = random]: ' site_name
  fi
  site_name=${site_name:-random}
  case "$site_name" in
    random|nebosvod|pulse|duet|pigment|takt) ;;
    -1)
       site_path=${MBOX_SITE_DIR:-}
       if [[ -z "$site_path" && -t 0 ]]; then read -r -p 'Root-owned path, e.g. /srv/my-site: ' site_path; fi
       python3 - "$ROOT" "$site_path" <<'VALIDATE'
import sys,runpy
files=runpy.run_path(sys.argv[1]+'/tools/mbox-site.py')['import_site'](sys.argv[2])
print('Checked static files',len(files))
VALIDATE
       ;;
    *) echo 'Unknown MBOX_SITE'; exit 2 ;;
  esac
}
set_site() {
  if [[ "$site_name" == -1 ]]; then
    mboxctl site set --from-dir "$site_path"
  else
    mboxctl site set "$site_name"
  fi
}
site_setup() {
  [[ $EUID == 0 && -t 0 ]] || { echo 'Run interactively as root.'; exit 1; }
  mboxctl site status
  echo 'Existing managed public files can change immediately. For routes only, skip file installation.'
  read -r -p 'Install or replace managed files? Type SITE: ' choice
  if [[ "$choice" == SITE ]]; then pick_site; set_site; fi
  python3 "$ROOT/tools/mbox-web.py"
}
if [[ $# == 1 && $1 == --setup-reg-ru ]]; then exec mboxctl relay setup; fi
if [[ $# == 1 && $1 == --site-setup ]]; then site_setup; exit; fi
# Relay-only installation is deliberately separate from origin and TLS.
if [[ $# == 1 && $1 == --relay-only ]]; then
  exec bash "$ROOT/tools/install-relay.sh"
fi
# Remote deployment and local software restore are independent, explicit actions.
if [[ $# == 1 && $1 == --deploy-relay ]]; then
  exec bash "$ROOT/tools/relay-setup.sh" --saved-or-new
fi
if [[ $# == 1 && $1 == --restore-backup ]]; then
  exec python3 "$ROOT/tools/restore-origin.py"
fi
CHECK_ONLY=0
UPGRADE_ORIGIN=0
FRESH_INSTALL=0
WITH_QUIC=0
WITH_ADMIN=0
WITH_SUBSCRIPTIONS=0
usage() {
  cat <<'EOF'
Usage: ./install.sh --check|--upgrade-origin|--with-admin|--with-subscriptions|--fresh-install|--relay-only|--experimental|--deploy-relay|--restore-backup
  --experimental    Separate Origin in /opt/mbox-lab (or custom staging root); no production changes.
  --relay-only      Build/test/install local Relay and CLI; no services restarted, no REG.RU upload.
  --setup-reg-ru    Check and configure REG.RU for an installed Origin.
  --site-setup      Install or replace the VPS site or integrate an existing HTTPS host.
  --deploy-relay    Deploy local relay to REG.RU after preview and confirmation; no Origin restart.
  --restore-backup  Restore Origin software from a local installer backup; preserve current state.
  --check           Read-only: source and toolchain prerequisites, no changes.
  --upgrade-origin  Explicit upgrade of main origin / CLI (may interrupt sessions).
  --with-admin      Install/update SSH-only admin UI + mboxctl; NO origin restart.
  --with-subscriptions Install/update subscription server + SSH admin UI; NO origin restart.
  --fresh-install   Explicit first installation. Refuses an existing installation.
  --with-quic       Disabled for now: existing 7443/7444 gateways are managed
                    separately, preventing port collisions and trust changes.
  Without a flag:   No changes. Install and upgrade are never implicit.

Do not run --upgrade-origin merely to enable new client-side QUIC TLS support.
EOF
}
# MBOX_BETA43_RELEASE_CONSISTENCY9: explicit opt-in interactive installer.
# No arguments in a terminal show a menu; noninteractive no-args stays a no-op.
if (( $# == 0 )) && [[ -t 0 && -t 1 ]]; then
  printf '\nMBox %s · installer\n' "$(cat "$ROOT/VERSION")"
  printf '  1) New server installation (empty VPS; creates keys and first user)\n'
  printf '  2) Update admin panel only (keeps VPN running)\n'
  printf '  3) Update subscriptions and admin panel (keeps VPN running)\n'
  printf '  4) Check prerequisites (read-only)\n'
  printf '  5) Upgrade origin (backup + restart; interrupts active VPN sessions)\n'
  printf '  6) Build/install local relay tools (no REG.RU upload or service restart)\n'
  printf '  7) Install isolated experimental Origin (separate lab, not production)\n'
  printf '  8) Deploy relay to REG.RU (preview + explicit confirmation)\n'
  printf '  9) Restore Origin software backup (keeps current users/config; restarts VPN)\n'
  printf ' 10) Install or replace website / integrate existing HTTPS host\n'
  printf ' 11) REG.RU setup and checks (SSH, HTTPS, sites, monitoring, rotation)\n'
  printf '  0) Exit without changes\n'
  read -r -p 'Choose [0]: ' choice
  case "${choice:-0}" in
    1) set -- --fresh-install ;;
    2) set -- --with-admin ;;
    3) set -- --with-subscriptions ;;
    4) set -- --check ;;
    5)
      read -r -p 'This restarts production origin. Type UPGRADE: ' confirm
      [[ "$confirm" == UPGRADE ]] || { echo 'Cancelled.'; exit 0; }
      set -- --upgrade-origin ;;
    6) exec bash "$ROOT/tools/install-relay.sh" ;;
    7) set -- --experimental ;;
    8) exec bash "$ROOT/tools/relay-setup.sh" --saved-or-new ;;
    9) exec python3 "$ROOT/tools/restore-origin.py" ;;
    10) site_setup; exit ;;
    11) exec mboxctl relay setup ;;
    0) echo 'No changes.'; exit 0 ;;
    *) echo 'Unknown selection. Nothing changed.' >&2; exit 2 ;;
  esac
fi

if [[ "${1:-}" == "--experimental" ]]; then
  shift
  exec bash "$ROOT/tools/install-experimental.sh" "$@"
fi

for opt in "$@"; do
  case "$opt" in
    --check) CHECK_ONLY=1 ;;
    --upgrade-origin) UPGRADE_ORIGIN=1 ;;
    --fresh-install) FRESH_INSTALL=1 ;;
    --with-quic) WITH_QUIC=1 ;;
    --with-admin) WITH_ADMIN=1 ;;
    --with-subscriptions) WITH_SUBSCRIPTIONS=1 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $opt" >&2; usage >&2; exit 2 ;;
  esac
done
if (( CHECK_ONLY + UPGRADE_ORIGIN + FRESH_INSTALL + WITH_QUIC + WITH_ADMIN + WITH_SUBSCRIPTIONS > 1 )); then
  echo 'Choose exactly one mode; install operations are deliberately separate.' >&2
  exit 2
fi
if (( WITH_QUIC )); then
  echo 'REFUSED: native QUIC 7443/7444 is managed separately with LoadCredential.' >&2
  echo 'Do not create a competing service or replace TLS while users are connected.' >&2
  exit 2
fi
if (( ! CHECK_ONLY && ! UPGRADE_ORIGIN && ! FRESH_INSTALL && ! WITH_ADMIN && ! WITH_SUBSCRIPTIONS )); then
  echo 'NO OPERATION: production unchanged. Use --check or an explicit mode.'
  exit 0
fi

need() { command -v "$1" >/dev/null 2>&1; }
say() { printf '\n==> %s\n' "$*"; }
# Never install a mixed client/server release by mistake.
source_version=$(cat "$ROOT/VERSION")
[[ "$source_version" == "1.0.0-rc.3" ]] || {
  echo "Expected MBox 1.0.0-rc.3; found: $source_version" >&2; exit 1;
}
grep -Fq "mboxctl $source_version" "$ROOT/tools/mboxctl/mboxctl.py" || {
  echo "CLI version differs from VERSION; refusing mixed release" >&2; exit 1;
}

for path in server client relay deploy/systemd/mbox-access-origin.conf deploy/systemd/mbox-access-issuer.conf tools/mbox-web.py tools/install-sites.sh tools/mbox-site.py tools/mbox-subscription/caddy_route.py deploy/five-sites.zip tools/mboxctl/mboxctl.py tools/mbox-key tools/mbox-link native-quic/go.mod deploy/mbox-server.service tools/mbox-admin/mbox_admin.py tools/mbox-admin/config_ui.py tools/mbox-admin/index.html deploy/systemd/mbox-admin.service tools/mbox-subscription/mbox_subscription.py deploy/systemd/mbox-subscription.service tools/quic-cert-renew.sh deploy/systemd/mbox-quic-renew.service deploy/systemd/mbox-quic-renew.timer tools/mbox-relay-rotation.py tools/setup-rotation-key.py tools/mbox-relay-setup.py tools/mbox-admin/setup-relay-monitor.py tools/mbox-admin/relay_monitor_remote.py deploy/systemd/mbox-relay-rotation.service deploy/systemd/mbox-relay-rotation.timer; do
  [[ -e "$ROOT/$path" ]] || { echo "Missing repository component: $path" >&2; exit 1; }
done

# Check build inputs and files copied late in the Origin installation up front.
if (( CHECK_ONLY || FRESH_INSTALL || UPGRADE_ORIGIN )); then
  # sudo may omit a standalone Go installation from PATH.
  if ! need go && [[ -x /usr/local/go/bin/go ]]; then
    export PATH="/usr/local/go/bin:$PATH"
  fi
  for path in go.mod tools/build-relay.sh common/originauth/auth.go relay/origin_auth.go \
              deploy/regru/site/{index,404}.html THIRD_PARTY_LICENSES/ptcp_go-Apache-2.0.txt; do
    [[ -s "$ROOT/$path" ]] || { echo "Missing or empty repository component: $path" >&2; exit 1; }
  done
fi
check_origin_python() {
  python3 -B -c 'import sqlite3, ssl, zlib, zipfile' || {
    echo 'Origin requires Python 3 with sqlite3, ssl, zlib and zipfile.' >&2
    exit 1
  }
}
required=(go python3 openssl curl tar gzip awk systemctl getent groupadd useradd
          mktemp install sha256sum tee mv chmod mkdir rm date id sleep tail)
missing=()
for c in "${required[@]}"; do need "$c" || missing+=("$c"); done
if (( CHECK_ONLY )); then
  echo "MBox source: $ROOT"
  echo "Version: $(cat "$ROOT/VERSION")"
  if ((${#missing[@]})); then printf 'Missing tools: %s\n' "${missing[*]}"; exit 1; fi
  check_origin_python
  GOTOOLCHAIN=local go version
  echo "Native QUIC module requires Go $(awk '$1 == "go" { print $2; exit }' "$ROOT/native-quic/go.mod")"
  echo 'CHECK ONLY: no files modified; no processes restarted; no toolchain download.'
  exit 0
fi
if [[ ${EUID:-$(id -u)} -ne 0 ]]; then
  echo 'Run installer as root (SSH root on server, or appropriate local elevation)' >&2
  exit 1
fi

# Refuse to repurpose a fresh-install path on a populated production server.
existing=0
[[ -s /etc/mbox/mbox.conf || -s /etc/mbox/server.json ]] && existing=1
if (( UPGRADE_ORIGIN && ! existing )); then
  echo 'REFUSED: no existing MBox config; use --fresh-install instead.' >&2
  exit 1
fi
if (( UPGRADE_ORIGIN )) && [[ ! -f /etc/systemd/system/mbox-server.service ]]; then
  echo 'REFUSED: installed origin service unit missing; repair separately.' >&2
  exit 1
fi
if (( FRESH_INSTALL && existing )); then
  echo 'REFUSED: existing MBox installation found; use --upgrade-origin explicitly.' >&2
  exit 1
fi
# Bootstrap only an explicit first installation on Ubuntu/Debian.
# Never install packages during a check, an upgrade, or a panel-only action.
if (( FRESH_INSTALL )); then
  if [[ -e /var/lib/mbox/users.db || -e /etc/mbox/server.key || -e /etc/mbox/server.pub ]]; then
    echo 'REFUSED: existing MBox database or keys found; inspect the installation first.' >&2
    exit 1
  fi
  if [[ ! -d /run/systemd/system ]]; then
    echo 'REFUSED: a running systemd host is required.' >&2
    exit 1
  fi
  pick_site
  echo 'Server cover starts enabled on new production installations. Disable with mboxctl cover disable.'
  if [[ -r /etc/os-release ]]; then
    os_id=$( . /etc/os-release; printf '%s' "$ID" )
    if [[ "$os_id" == ubuntu || "$os_id" == debian ]]; then
      say 'Checking Ubuntu/Debian build and runtime dependencies'
      packages=(ca-certificates curl openssl python3 tar gzip iproute2 passwd libc-bin coreutils git build-essential)
      if ! need go; then packages+=(golang-go); fi
      apt_missing=()
      for pkg in "${packages[@]}"; do
        if [[ $(dpkg-query -W -f='${db:Status-Status}' "$pkg" 2>/dev/null || true) != installed ]]; then
          apt_missing+=("$pkg")
        fi
      done
      if ((${#apt_missing[@]})); then
        printf 'Installing required packages: %s\n' "${apt_missing[*]}"
        apt-get update
        DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "${apt_missing[@]}"
        hash -r
      else
        echo 'Required APT packages already installed.'
      fi
    fi
  fi
  missing=()
  for c in "${required[@]}"; do need "$c" || missing+=("$c"); done
  if ((${#missing[@]})); then
    printf 'Missing tools after dependency preparation: %s\n' "${missing[*]}" >&2
    exit 1
  fi
  # The distribution Go is a bootstrap compiler. Go verifies and selects the
  # newer toolchain required by each module. This affects this installer only.
  export GOTOOLCHAIN=auto
  say 'Preparing Go toolchains before installing MBox files'
  (cd "$ROOT" && go version)
  (cd "$ROOT/native-quic" && go version)
fi

if (( WITH_SUBSCRIPTIONS )); then
  (( existing )) || { echo 'REFUSED: subscription deployment needs existing MBox.' >&2; exit 1; }
  [[ -s /var/lib/mbox/users.db && -s /etc/mbox/mbox.conf ]] || {
    echo 'REFUSED: existing MBox SQLite/config not found.' >&2; exit 1;
  }
  for cmd in python3 systemctl install cp mv; do
    need "$cmd" || { echo "Missing: $cmd" >&2; exit 1; }
  done
  installer_begin production-subscriptions 4
  installer_step "Validate subscription/admin Python"
  installer_task python3 -m py_compile "$ROOT/tools/mbox-subscription/mbox_subscription.py" "$ROOT/tools/mbox-admin/mbox_admin.py" "$ROOT/tools/mbox-admin/config_ui.py"
  installer_step "Check subscription configuration"
  # Validate source-generated subscription ingress endpoints before touching services.
  python3 "$ROOT/tools/mbox-subscription/mbox_subscription.py" check
  installer_ok
  installer_step "Back up subscriptions and active panel files"
  stamp=$(date -u +%Y%m%dT%H%M%SZ)-$$
  backup="/root/mbox-subscriptions-preinstall-$stamp"
  install -d -m 0700 "$backup"
  for f in /usr/local/bin/mbox-subscription /etc/systemd/system/mbox-subscription.service /etc/systemd/system/mbox-admin.service \
           /usr/local/lib/mbox-admin/mbox_admin.py /usr/local/lib/mbox-admin/config_ui.py /usr/local/lib/mbox-admin/index.html; do
    if [[ -f "$f" ]]; then
      install -d -m 0700 "$backup/$(dirname "${f#/}")"
      cp -p -- "$f" "$backup/${f#/}"
    fi
  done
  # Online SQLite backup; never copy a live WAL database with cp.
  python3 - "$backup/users.db" <<'PYBACKUP'
import sqlite3, sys
source = sqlite3.connect('file:/var/lib/mbox/users.db?mode=ro', uri=True)
dest = sqlite3.connect(sys.argv[1])
try:
    source.backup(dest)
    if dest.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
        raise RuntimeError('subscription database backup integrity check failed')
finally:
    source.close(); dest.close()
PYBACKUP
  chmod 0600 "$backup/users.db"
  echo "SUBSCRIPTIONS_BACKUP=$backup"
  # Roll back only files touched by this mode. SQLite schema addition is
  # non-destructive; the live DB is not restored automatically as origin may
  # have written user changes since the backup was made.
  rollback_subscriptions() {
    trap - ERR
    systemctl stop mbox-subscription.service >/dev/null 2>&1 || true
    for f in /usr/local/bin/mbox-subscription /etc/systemd/system/mbox-subscription.service /etc/systemd/system/mbox-admin.service \
             /usr/local/lib/mbox-admin/mbox_admin.py /usr/local/lib/mbox-admin/config_ui.py /usr/local/lib/mbox-admin/index.html; do
      if [[ -f "$backup/${f#/}" ]]; then
        cp -p -- "$backup/${f#/}" "$f"
      else
        rm -f -- "$f"
      fi
    done
    systemctl daemon-reload || true
    if [[ -f "$backup/etc/systemd/system/mbox-subscription.service" ]]; then
      systemctl restart mbox-subscription.service || true
    else
      systemctl disable mbox-subscription.service >/dev/null 2>&1 || true
    fi
    systemctl restart mbox-admin.service >/dev/null 2>&1 || true
    echo "SUBSCRIPTIONS ROLLBACK attempted. Files backed up at $backup" >&2
  }
  installer_ok
  installer_step "Install/restart subscriptions and admin"
  trap 'rc=$?; installer_failed "$rc"; rollback_subscriptions; exit "$rc"' ERR
  install -d -m 0755 /usr/local/lib/mbox-admin
  install -d -m 0700 /var/lib/mbox/config-backups
  install -m 0755 "$ROOT/tools/mbox-subscription/mbox_subscription.py" /usr/local/bin/mbox-subscription
  install -m 0644 "$ROOT/deploy/systemd/mbox-subscription.service" /etc/systemd/system/mbox-subscription.service
  install -m 0644 "$ROOT/deploy/systemd/mbox-admin.service" /etc/systemd/system/mbox-admin.service
  install -d -m 0755 /usr/local/lib/mbox
  install -m 0755 "$ROOT/tools/mbox-relay-rotation.py" /usr/local/lib/mbox/mbox-relay-rotation.py
  install -m 0755 "$ROOT/tools/setup-rotation-key.py" /usr/local/lib/mbox/setup-rotation-key.py
  install -m 0644 "$ROOT/tools/mbox-relay-setup.py" "$ROOT/tools/mbox-admin/setup-relay-monitor.py" "$ROOT/tools/mbox-admin/relay_monitor_remote.py" /usr/local/lib/mbox/
  install -m 0644 "$ROOT"/deploy/systemd/mbox-relay-rotation.{service,timer} /etc/systemd/system/
  install -m 0755 "$ROOT/tools/mbox-admin/mbox_admin.py" /usr/local/lib/mbox-admin/mbox_admin.py
  install -m 0644 "$ROOT/tools/mbox-admin/config_ui.py" /usr/local/lib/mbox-admin/config_ui.py
  install -m 0644 "$ROOT/tools/mbox-admin/index.html" /usr/local/lib/mbox-admin/index.html
  systemctl daemon-reload
  systemctl enable mbox-subscription.service
  systemctl restart mbox-subscription.service
  systemctl is-active --quiet mbox-subscription.service
  if systemctl is-active --quiet mbox-admin.service; then
    systemctl restart mbox-admin.service
    systemctl is-active --quiet mbox-admin.service
  fi
  trap - ERR
  echo 'SUBSCRIPTIONS STAGED: 127.0.0.1:18450 (NOT exposed publicly).'
  echo 'Operator must explicitly add Caddy handle /mbox/sub/* => 127.0.0.1:18450.'
  echo 'No origin/QUIC/Caddy restart. No database users or PSKs changed.'
  installer_ok
  installer_done
  exit 0
fi
if (( WITH_ADMIN )); then
  (( existing )) || { echo 'REFUSED: admin UI requires an existing MBox installation.' >&2; exit 1; }
  [[ -s /etc/mbox/mbox.conf ]] || { echo 'REFUSED: admin UI needs current mbox.conf.' >&2; exit 1; }
  [[ -x /usr/local/bin/mbox-server ]] || { echo 'REFUSED: origin binary missing.' >&2; exit 1; }
  for cmd in python3 systemctl install cp mv; do
    need "$cmd" || { echo "Missing admin dependency: $cmd" >&2; exit 1; }
  done
  installer_begin production-admin 3
  installer_step "Validate admin components"
  installer_task python3 -m py_compile "$ROOT/tools/mboxctl/mboxctl.py" "$ROOT/tools/mbox-admin/mbox_admin.py" "$ROOT/tools/mbox-admin/config_ui.py"
  # Validate the prospective CLI before installing it, without writing config.
  python3 "$ROOT/tools/mboxctl/mboxctl.py" config validate
  installer_step "Back up existing admin files"
  stamp=$(date -u +%Y%m%dT%H%M%SZ)-$$
  backup="/root/mbox-admin-preinstall-$stamp"
  install -d -m 0700 "$backup"
  for f in /usr/local/bin/mboxctl /usr/local/lib/mbox/mbox-relay-rotation.py \
           /etc/systemd/system/mbox-relay-rotation.{service,timer} /etc/systemd/system/mbox-admin.service \
           /usr/local/lib/mbox-admin/mbox_admin.py /usr/local/lib/mbox-admin/config_ui.py /usr/local/lib/mbox-admin/index.html; do
    if [[ -f "$f" ]]; then
      install -d -m 0700 "$backup/$(dirname "${f#/}")"
      cp -p -- "$f" "$backup/${f#/}"
    fi
  done
  echo "ADMIN_BACKUP=$backup"
  installer_ok
  installer_step "Install and restart SSH-only admin UI"
  install -d -m 0755 /usr/local/lib/mbox-admin
  install -d -m 0700 /var/lib/mbox/config-backups
  install -d -m 0700 /etc/mbox-admin
  # Prepare password interactively first. No origin changes even if this fails.
  if [[ ! -f /etc/mbox-admin/password.json ]]; then
    python3 "$ROOT/tools/mbox-admin/mbox_admin.py" init
  fi
  bash "$ROOT/tools/install-sites.sh"
  install -m 0755 "$ROOT/tools/mboxctl/mboxctl.py" "/usr/local/bin/.mboxctl.new.$$"
  mv -f -- "/usr/local/bin/.mboxctl.new.$$" /usr/local/bin/mboxctl
  install -d -m 0755 /usr/local/lib/mbox
  install -m 0755 "$ROOT/tools/mbox-relay-rotation.py" /usr/local/lib/mbox/mbox-relay-rotation.py
  install -m 0755 "$ROOT/tools/setup-rotation-key.py" /usr/local/lib/mbox/setup-rotation-key.py
  install -m 0644 "$ROOT/tools/mbox-relay-setup.py" "$ROOT/tools/mbox-admin/setup-relay-monitor.py" "$ROOT/tools/mbox-admin/relay_monitor_remote.py" /usr/local/lib/mbox/
  install -m 0644 "$ROOT"/deploy/systemd/mbox-relay-rotation.{service,timer} /etc/systemd/system/
  install -m 0755 "$ROOT/tools/mbox-admin/mbox_admin.py" /usr/local/lib/mbox-admin/mbox_admin.py
  install -m 0644 "$ROOT/tools/mbox-admin/config_ui.py" /usr/local/lib/mbox-admin/config_ui.py
  install -m 0644 "$ROOT/tools/mbox-admin/index.html" /usr/local/lib/mbox-admin/index.html
  install -m 0644 "$ROOT/deploy/systemd/mbox-admin.service" /etc/systemd/system/mbox-admin.service
  systemctl daemon-reload
  systemctl enable mbox-admin.service
  systemctl restart mbox-admin.service
  systemctl is-active --quiet mbox-admin.service || {
    echo "Admin service not active. Previous files saved at $backup" >&2; exit 1;
  }
  echo 'ADMIN READY: SSH -N -L 127.0.0.1:8765:/run/mbox-admin/admin.sock root@VPS'
  echo 'Origin, production QUIC, staging QUIC, Caddy and REG.RU were not restarted.'
  installer_ok
  installer_done
  exit 0
fi
if ((${#missing[@]})); then
  printf 'Missing tools: %s\n' "${missing[*]}" >&2
  echo 'Install required tools separately; installer will not run apt on production.' >&2
  exit 1
fi
check_origin_python
# Go's native-quic module requires Go 1.26+. With GOTOOLCHAIN=auto the go tool
# can obtain the required toolchain. If that fails, do not partially install.
installer_begin production-origin "$((10 + FRESH_INSTALL))"
installer_step "Prepare isolated build directory"
say 'Building all server-side components before modifying running services'
BUILD_DIR="$(mktemp -d /var/tmp/mbox-install.XXXXXXXX)"
trap 'rm -rf -- "$BUILD_DIR"' EXIT
installer_ok
installer_step "Build Go server, client and key tools"
for entry in 'server:mbox-server' 'client:mbox-client' 'tools/mbox-key:mbox-key' 'tools/mbox-link:mbox-link'; do
  dir=${entry%%:*}; name=${entry#*:}
  installer_run bash -c 'cd "$1" && GO111MODULE=on go build -trimpath -ldflags="-s -w" -o "$2" .' _ "$ROOT/$dir" "$BUILD_DIR/$name"
done
installer_ok
installer_step "Build and validate FastCGI relay"
installer_task bash "$ROOT/tools/build-relay.sh" "$BUILD_DIR/relay.fcgi"
installer_step "Build optional native QUIC / validate Python CLI"
# An existing QUIC gateway uses an independently managed binary and TLS.
# Do not rebuild or replace it during a routine origin upgrade.
if (( FRESH_INSTALL )); then
  installer_run bash -c 'cd "$1" && GO111MODULE=on GOTOOLCHAIN=auto go build -trimpath -ldflags="-s -w" -o "$2" .' _ "$ROOT/native-quic" "$BUILD_DIR/mbox-native-quic"
fi
installer_run python3 -m py_compile "$ROOT/tools/mboxctl/mboxctl.py"
installer_ok
installer_step "Backup live SQLite safely and archive files"
say 'Creating pre-change backup (SQLite online snapshot + file archive)'
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
BACKUP="/root/mbox-preinstall-${STAMP}"
mkdir -m 0700 "$BACKUP"
# A live SQLite database in WAL mode must not be backed up using plain tar.
if [[ -f /var/lib/mbox/users.db ]]; then
  python3 - /var/lib/mbox/users.db "$BACKUP/users.db" <<'PY'
import sqlite3,sys
src=sqlite3.connect('file:'+sys.argv[1]+'?mode=ro',uri=True,timeout=10)
dst=sqlite3.connect(sys.argv[2])
try:
    src.backup(dst)
    assert dst.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
finally:
    dst.close();src.close()
PY
  chmod 0600 "$BACKUP/users.db"
fi
items=()
for p in /etc/mbox /var/lib/mbox /var/lib/mbox-access /etc/systemd/system/mbox-{server,subscription}.service.d /etc/systemd/system/mbox-server.service \
   /etc/systemd/system/mbox-native-quic.service /etc/systemd/system/mbox-admin.service \
   /etc/systemd/system/mbox-quic.service /etc/systemd/system/mbox-quic-staging.service \
   /etc/systemd/system/mbox-quic-caddy-sync.service /etc/systemd/system/mbox-quic-caddy-sync.timer \
   /usr/local/lib/mbox-admin /etc/mbox-admin \
   /etc/systemd/system/mbox-quic-renew.service /etc/systemd/system/mbox-quic-renew.timer \
   /etc/systemd/system/mbox-relay-rotation.service /etc/systemd/system/mbox-relay-rotation.timer \
   /usr/local/libexec/mbox-quic-cert-renew \
   /usr/local/bin/mbox-server /usr/local/bin/mbox-client /usr/local/bin/mboxctl \
   /usr/local/bin/mbox-key /usr/local/bin/mbox-link /usr/local/bin/mbox-native-quic \
   /usr/local/bin/mbox-native-quic-staging /usr/local/sbin/mbox-quic-caddy-sync \
   /srv/mbox-site /var/lib/mbox-sites /usr/local/share/mbox/five-sites.zip \
   /etc/mbox/quic-caddy /usr/local/lib/mbox /usr/local/share/mbox/regru-site; do
  [[ -e "$p" ]] && items+=("${p#/}")
done
if ((${#items[@]})); then
  tar -C / --exclude='var/lib/mbox/users.db' --exclude='var/lib/mbox/users.db-wal' \
    --exclude='var/lib/mbox/users.db-shm' -czf "$BACKUP/files.tar.gz" "${items[@]}"
else
  tar -czf "$BACKUP/files.tar.gz" --files-from /dev/null
fi
chmod 0600 "$BACKUP/files.tar.gz"
[[ -s "$BACKUP/files.tar.gz" ]] || { echo 'Backup missing files archive' >&2; exit 1; }
if [[ -f /var/lib/mbox/users.db ]]; then
  [[ -s "$BACKUP/users.db" ]] || { echo 'Backup missing SQLite snapshot' >&2; exit 1; }
fi
echo "BACKUP=$BACKUP (rollback is manual, no automatic DB overwrite)"

installer_ok
installer_step "Ensure unprivileged production service account"
say 'Creating unprivileged service account'
if ! getent group mbox >/dev/null 2>&1; then groupadd --system mbox; fi
if ! id -u mbox >/dev/null 2>&1; then useradd --system --gid mbox --home-dir /nonexistent --shell /usr/sbin/nologin mbox; fi

installer_ok
installer_step "Stage production binaries and service unit"
say 'Installing origin binaries (explicit operator-approved action)'
install -d -m 0755 /usr/local/lib/mbox /usr/local/share/mbox/regru-site
origin_bins=(mbox-server mbox-client mbox-key mbox-link)
if (( FRESH_INSTALL )); then origin_bins+=(mbox-native-quic); fi
for n in "${origin_bins[@]}"; do
  install -m 0755 "$BUILD_DIR/$n" "/usr/local/bin/.$n.new.$$"
  mv -f -- "/usr/local/bin/.$n.new.$$" "/usr/local/bin/$n"
done
bash "$ROOT/tools/install-sites.sh"
install -m 0755 "$ROOT/tools/mboxctl/mboxctl.py" "/usr/local/bin/.mboxctl.new.$$"
mv -f -- "/usr/local/bin/.mboxctl.new.$$" /usr/local/bin/mboxctl
install -m 0755 "$BUILD_DIR/relay.fcgi" /usr/local/lib/mbox/relay.fcgi
# Existing explicit schedules take precedence over defaults.
install -m 0755 "$ROOT/tools/mbox-relay-rotation.py" /usr/local/lib/mbox/mbox-relay-rotation.py
install -m 0755 "$ROOT/tools/setup-rotation-key.py" /usr/local/lib/mbox/setup-rotation-key.py
install -m 0644 "$ROOT/tools/mbox-relay-setup.py" "$ROOT/tools/mbox-admin/setup-relay-monitor.py" "$ROOT/tools/mbox-admin/relay_monitor_remote.py" /usr/local/lib/mbox/
install -m 0644 "$ROOT"/deploy/systemd/mbox-relay-rotation.{service,timer} /etc/systemd/system/
install -m 0644 "$ROOT/deploy/regru/site/index.html" /usr/local/share/mbox/regru-site/index.html
install -m 0644 "$ROOT/deploy/regru/site/404.html" /usr/local/share/mbox/regru-site/404.html
# Keep the operator's current systemd unit and DATAGRAM ACL hooks on upgrades.
# Fresh installs still receive the repository's default unit.
if (( FRESH_INSTALL )); then
  install -m 0644 "$ROOT/deploy/mbox-server.service" /etc/systemd/system/mbox-server.service
fi
# Keep operator units intact. StateDirectory is writable under ProtectSystem=strict.
install -d -m 0755 /etc/systemd/system/mbox-{server,subscription}.service.d
install -m 0644 "$ROOT/deploy/systemd/mbox-access-origin.conf" /etc/systemd/system/mbox-server.service.d/30-mbox-access.conf
install -m 0644 "$ROOT/deploy/systemd/mbox-access-issuer.conf" /etc/systemd/system/mbox-subscription.service.d/30-mbox-access.conf
# Stage renewal tooling, but never enable it without an authenticated CA migration.
install -d -m 0755 /usr/local/libexec
install -m 0755 "$ROOT/tools/quic-cert-renew.sh" /usr/local/libexec/mbox-quic-cert-renew
install -m 0644 "$ROOT/deploy/systemd/mbox-quic-renew.service" /etc/systemd/system/mbox-quic-renew.service
install -m 0644 "$ROOT/deploy/systemd/mbox-quic-renew.timer" /etc/systemd/system/mbox-quic-renew.timer

systemctl daemon-reload

installer_ok
installer_step "Initialize/migrate config and credentials"
say 'Upgrading existing config or initializing new deployment'
if [[ -s /etc/mbox/mbox.conf ]]; then
  mboxctl config upgrade
  mboxctl config validate
  mboxctl relay bundle >/dev/null
elif [[ -s /etc/mbox/server.json ]]; then
  mboxctl migrate legacy --server-json /etc/mbox/server.json
else
  echo 'Fresh install: configure public HTTPS frontend, origin URL and first user.'
  mboxctl init
  set_site
  mboxctl relay bundle >/dev/null
  echo 'VPS files installed. For an existing origin domain use mboxctl site caddy, then mboxctl site caddy --apply.'
  echo 'For a new Caddyfile see mboxctl origin caddy.'
  # Web integration follows successful Origin startup.
fi
installer_ok
installer_step "Sync config and restart production origin"
mboxctl sync >/dev/null
systemctl enable mbox-server.service >/dev/null
systemctl restart mbox-server.service
systemctl is-active --quiet mbox-server.service || {
  echo "Origin service failed. Previous state files are in $BACKUP; inspect before manual rollback." >&2
  exit 1
}
installer_ok
installer_step "Verify server health and describe next steps"
say 'Self-check'
mboxctl doctor
python3 /usr/local/lib/mbox/mbox-relay-rotation.py --origin-updated ||
  echo 'WARNING: daily relay rotation not confirmed. Check SSH and mboxctl relay rotation status.' >&2
echo 'Origin installed; existing QUIC services were not modified.'
echo 'REG.RU FastCGI and Caddy/sing-box require separate operator deployment.'
echo 'TLS renewal is NOT auto-enabled; existing QUIC services remain untouched.'
echo "Backup: $BACKUP"
# MBOX_BETA43_POLISH: optional, explicit, first-install-only REG.RU wizard.
# Never change an existing production frontend during --upgrade-origin.
if (( FRESH_INSTALL )); then
  installer_ok
  installer_step "Optional REG.RU setup (interactive)"
  if [[ -t 0 ]]; then
  python3 "$ROOT/tools/mbox-web.py" || echo "Check web integration with --site-setup." >&2
  printf '\nREG.RU shared-host FastCGI relay is optional.\n'
  read -r -p 'Configure and deploy relay now? [y/N] ' relay_answer
  case "${relay_answer,,}" in
    y|yes) mboxctl relay setup ;;
    *) echo 'Relay deployment skipped; origin installation complete.' ;;
  esac
  fi
  installer_ok
else
  installer_ok
fi
# Ship APTCP license with installed MBox resources.
install -d -m 755 /usr/local/share/mbox/licenses
install -m 644 "$ROOT/THIRD_PARTY_LICENSES/ptcp_go-Apache-2.0.txt" /usr/local/share/mbox/licenses/
installer_done
