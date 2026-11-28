#!/usr/bin/env bash
# Separate MBox Origin instance. Never use production mboxctl or production paths.
set -euo pipefail
umask 077
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
source "$ROOT/tools/installer-progress.sh"
NAME=lab
LAB_ROOT=''
PORT=19449
UPSTREAM=127.0.0.1:19080
PUBLIC_URL=''
ORIGIN_URL=''
BASE_PATH=''
FIRST_USER=lab-android
MODE=install

usage() {
  cat <<'HELP'
Usage: ./install.sh --experimental [--name lab] [--root /opt/mbox-lab]
           [--port 19449] [--upstream 127.0.0.1:19080]
           [--public-url https://lab.example.com] [--origin-url https://origin-lab.example.com]
           [--base-path /edge/LAB] [--first-user lab-android]
           [--check | --install]

Experimental installs use independent keys, SQLite database, binaries,
Linux user, systemd unit and loopback port. No public ingress is deployed.
This first-stage installer supports a NEW instance only, not upgrades.
Root must be inside /opt, /srv, or /var/lib (not the production paths).
HELP
}

while (($#)); do
  case "$1" in
    --name|--root|--port|--upstream|--public-url|--origin-url|--base-path|--first-user)
      (($# >= 2)) || { echo "Missing value for $1" >&2; exit 2; }
      case "$1" in
        --name) NAME=$2 ;; --root) LAB_ROOT=$2 ;; --port) PORT=$2 ;;
        --upstream) UPSTREAM=$2 ;; --public-url) PUBLIC_URL=$2 ;;
        --origin-url) ORIGIN_URL=$2 ;; --base-path) BASE_PATH=$2 ;;
        --first-user) FIRST_USER=$2 ;;
      esac
      shift 2 ;;
    --check) MODE=check; shift ;;
    --install) MODE=install; shift ;;
    --help|-h) usage; exit 0 ;;
    *) echo "Unknown experimental option: $1" >&2; usage >&2; exit 2 ;;
  esac
done

[[ "$NAME" =~ ^[a-z][a-z0-9-]{0,18}$ ]] || { echo 'Invalid experimental name' >&2; exit 2; }
[[ "$FIRST_USER" =~ ^[A-Za-z0-9._-]{1,63}$ ]] || { echo 'Invalid first user ID' >&2; exit 2; }
[[ "$PORT" =~ ^[1-9][0-9]{3,4}$ ]] && ((PORT >= 1024 && PORT <= 65535)) || { echo 'Invalid unprivileged TCP port' >&2; exit 2; }
[[ "$UPSTREAM" =~ ^(127\.0\.0\.1|\[::1\]):[0-9]{2,5}$ ]] || { echo 'UPSTREAM must be an explicit local SOCKS5 host:port' >&2; exit 2; }
up_port=${UPSTREAM##*:}
[[ "$up_port" =~ ^[1-9][0-9]{3,4}$ ]] || { echo 'Invalid upstream port' >&2; exit 2; }
((up_port >= 1024 && up_port <= 65535 && up_port != PORT && PORT != 18449)) || { echo 'Invalid/overlapping upstream port' >&2; exit 2; }
[[ -z "$BASE_PATH" || "$BASE_PATH" =~ ^/[A-Za-z0-9/_-]{3,128}$ ]] || { echo 'Invalid base path' >&2; exit 2; }
[[ -z "$BASE_PATH" || "$BASE_PATH" != */ ]] || { echo 'Base path cannot end with /' >&2; exit 2; }
[[ "$PUBLIC_URL" != *'@'* && "$ORIGIN_URL" != *'@'* ]] || { echo 'Credentials inside URLs forbidden' >&2; exit 2; }
# URLs are required before modifying the system. They describe a future frontend;
# this command does NOT create a Caddy or REG.RU deployment.
if [[ "$MODE" == install ]] && [[ -z "$PUBLIC_URL" || -z "$ORIGIN_URL" ]] && [[ -t 0 ]]; then
  [[ -n "$PUBLIC_URL" ]] || read -r -p 'Experimental public HTTPS URL (separate hostname): ' PUBLIC_URL
  [[ -n "$ORIGIN_URL" ]] || read -r -p 'Experimental origin HTTPS URL (separate hostname): ' ORIGIN_URL
fi
if [[ "$MODE" == install ]]; then
  [[ "$PUBLIC_URL" =~ ^https://[A-Za-z0-9.-]+(:[0-9]{2,5})?/?$ ]] || { echo 'Use an experimental HTTPS public URL' >&2; exit 2; }
  [[ "$ORIGIN_URL" =~ ^https://[A-Za-z0-9.-]+(:[0-9]{2,5})?/?$ ]] || { echo 'Use an experimental HTTPS origin URL' >&2; exit 2; }
  [[ "$PUBLIC_URL" != "$ORIGIN_URL" ]] || { echo 'Public and origin URLs must differ' >&2; exit 2; }
fi
[[ -n "$LAB_ROOT" ]] || LAB_ROOT="/opt/mbox-$NAME"
# Canonicalize and prevent symlink redirection into production locations.
LAB_ROOT="$(python3 - "$LAB_ROOT" <<'PY'
import os, re, sys
from pathlib import Path
p=Path(sys.argv[1]); raw=str(p)
if not p.is_absolute() or '..' in p.parts:
    sys.exit('Experimental root must be an absolute non-traversing path')
q=p.resolve(strict=False)
if not re.fullmatch(r'/[A-Za-z0-9._/-]+', str(q)):
    sys.exit('Experimental root contains unsupported characters')
if not any(str(q).startswith(prefix) for prefix in ('/opt/', '/srv/', '/var/lib/')):
    sys.exit('Experimental root must be beneath /opt, /srv or /var/lib')
if q in (Path('/opt'), Path('/srv'), Path('/var/lib')) or len(q.parts)<3:
    sys.exit('Experimental root is too broad')
if q == Path('/var/lib/mbox') or Path('/var/lib/mbox') in q.parents or q in Path('/var/lib/mbox').parents:
    sys.exit('Production data path is reserved')
for part in (p, *p.parents):
    if part.is_symlink(): sys.exit(f'Symlink in experimental path: {part}')
print(q)
PY
)"
SERVICE="mbox-$NAME.service"
ETC="$LAB_ROOT/etc"
STATE="$LAB_ROOT/state"
BIN="$LAB_ROOT/bin"
RUNTIME="/run/mbox-$NAME"
UNIT="/etc/systemd/system/$SERVICE"
LISTEN="127.0.0.1:$PORT"

printf 'Mode: %s\nInstance: %s\nService: %s\nRoot: %s\nListen: %s\nSOCKS upstream: %s\n' \
  "$MODE" "$NAME" "$SERVICE" "$LAB_ROOT" "$LISTEN" "$UPSTREAM"
if [[ "$MODE" == check ]]; then
  printf 'READ ONLY: no changes. Production service remains mbox-server.service.\n'
  exit 0
fi

[[ ${EUID:-$(id -u)} -eq 0 ]] || { echo 'Run --experimental with sudo/root on the staging VPS' >&2; exit 1; }
for cmd in go python3 systemctl useradd groupadd install ss; do
  command -v "$cmd" >/dev/null 2>&1 || { echo "Missing required command: $cmd" >&2; exit 1; }
done
[[ ! -e "$LAB_ROOT" && ! -L "$LAB_ROOT" ]] || { echo "Instance root already exists: $LAB_ROOT (fresh install only)" >&2; exit 1; }
[[ ! -e "$UNIT" && ! -L "$UNIT" ]] || { echo "Systemd unit exists: $UNIT" >&2; exit 1; }
! id "$NAME" >/dev/null 2>&1 || { echo 'Linux username already exists; choose a different --name' >&2; exit 1; }
! id "mbox-$NAME" >/dev/null 2>&1 || { echo 'Linux staging service user exists' >&2; exit 1; }
! getent group "mbox-$NAME" >/dev/null 2>&1 || { echo 'Linux staging group exists' >&2; exit 1; }
if ss -H -ltn | awk '{print $4}' | grep -Eq "(^|:|\\])$PORT$"; then
  echo "TCP $PORT is already listening; choose another --port" >&2; exit 1
fi
[[ -f "$ROOT/server/main.go" && -f "$ROOT/tools/mboxctl/mboxctl.py" && -f "$ROOT/tools/build-relay.sh" ]] || {
  echo 'Complete MBox sources required' >&2; exit 1;
}
# Refuse production TCP port and any existing production hostnames.
python3 - "$PUBLIC_URL" "$ORIGIN_URL" "$PORT" <<'PY'
import configparser, sys
from pathlib import Path
from urllib.parse import urlsplit
prod = Path('/etc/mbox/mbox.conf')
if prod.exists():
    cp=configparser.ConfigParser(interpolation=None); cp.read(prod)
    hostnames={urlsplit(cp.get('server', key, fallback='')).hostname
               for key in ('public_url', 'origin_url')}
    for url in sys.argv[1:3]:
        if urlsplit(url).hostname in hostnames:
            sys.exit('Experimental hostname duplicates production hostname')
    listen=cp.get('server', 'listen', fallback='').rsplit(':', 1)
    if len(listen)==2 and listen[1] == sys.argv[3]:
        sys.exit('Experimental TCP port duplicates production port')
PY
printf '\nThis ONLY installs %s at %s. Production remains unchanged.\n' "$SERVICE" "$LAB_ROOT"
if [[ -t 0 ]]; then
  read -r -p 'Type INSTALL-LAB to create isolated instance: ' confirm
  [[ "$confirm" == INSTALL-LAB ]] || { echo 'Cancelled.'; exit 0; }
else
  echo 'Refusing unattended first install (requires TTY confirmation)' >&2
  exit 2
fi

installer_begin "experimental-$NAME" 10
# Build all dependencies BEFORE creating the root, user or systemd unit.
TMP="$(mktemp -d /var/tmp/mbox-experimental-build.XXXXXXXX)"
trap 'rm -rf -- "$TMP"' EXIT
for entry in 'server:mbox-server' 'tools/mbox-key:mbox-key' 'tools/mbox-link:mbox-link'; do
  dir=${entry%%:*}; output=${entry#*:}
  installer_step "Build $output"
  installer_task bash -c 'cd "$1" && GO111MODULE=off go build -trimpath -o "$2" .' _ "$ROOT/$dir" "$TMP/$output"
done
installer_step "Build and validate FastCGI relay (local artifact only)"
installer_task bash "$ROOT/tools/build-relay.sh" "$TMP/relay.fcgi"
installer_step "Validate Python administration CLI"
installer_task python3 -m py_compile "$ROOT/tools/mboxctl/mboxctl.py"

installer_step "Install binaries and tools to isolated filesystem"
# All destinations are staging-only. Stop if a prior failed installation exists.
install -d -m 0700 "$LAB_ROOT" "$BIN" "$ETC" "$STATE"
install -m 0755 "$TMP/mbox-server" "$BIN/mbox-server"
install -m 0755 "$TMP/mbox-key" "$BIN/mbox-key"
install -m 0755 "$TMP/mbox-link" "$BIN/mbox-link"
install -m 0755 "$TMP/relay.fcgi" "$BIN/relay.fcgi"
install -m 0755 "$ROOT/tools/mboxctl/mboxctl.py" "$BIN/mboxctl.py"
install -m 0755 "$ROOT/tools/staging-health.py" "$BIN/health.py"
install -d -m 0700 "$LAB_ROOT/site"
install -m 0644 "$ROOT/deploy/regru/site/index.html" "$LAB_ROOT/site/index.html"
install -m 0644 "$ROOT/deploy/regru/site/404.html" "$LAB_ROOT/site/404.html"

# Wrapper guarantees mboxctl commands can NEVER use the default prod paths or service.
cat > "$BIN/mboxctl" <<WRAPPER
#!/usr/bin/env bash
set -euo pipefail
export MBOX_ETC=$(printf '%q' "$ETC")
export MBOX_STATE=$(printf '%q' "$STATE")
export MBOX_SERVICE=$(printf '%q' "$SERVICE")
export MBOX_GROUP=$(printf '%q' "mbox-$NAME")
export MBOX_KEY_TOOL=$(printf '%q' "$BIN/mbox-key")
export MBOX_RELAY_TEMPLATE=$(printf '%q' "$BIN/relay.fcgi")
export MBOX_SITE_TEMPLATE=$(printf '%q' "$LAB_ROOT/site")
export MBOX_CREDENTIAL_SOCKET=$(printf '%q' "$RUNTIME/credentials.sock")
export MBOX_RUNTIME_STATUS=$(printf '%q' "$RUNTIME/status.json")
export MBOX_COVER_STATUS=$(printf '%q' "$RUNTIME/cover-status.json")
exec /usr/bin/python3 $(printf '%q' "$BIN/mboxctl.py") "\$@"
WRAPPER
chmod 0755 "$BIN/mboxctl"

installer_ok
installer_step "Create isolated unprivileged Linux account"
# A unique OS account keeps both read access and run-time sockets isolated.
groupadd --system "mbox-$NAME"
useradd --system --gid "mbox-$NAME" --home-dir /nonexistent --shell /usr/sbin/nologin "mbox-$NAME"
chown "root:mbox-$NAME" "$LAB_ROOT"
chmod 0750 "$LAB_ROOT"
chmod 0755 "$BIN"

installer_ok
installer_step "Install isolated systemd unit"
cat > "$UNIT" <<UNITFILE
[Unit]
Description=MBox experimental origin ($NAME)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
ExecStart=$BIN/mbox-server -config $ETC/server.json
ExecReload=/bin/kill -HUP \$MAINPID
Restart=on-failure
RestartSec=2s
User=mbox-$NAME
Group=mbox-$NAME
UMask=0077
LimitNOFILE=65536
Environment=GOMEMLIMIT=192MiB
Environment=MBOX_RUNTIME_STATUS=$RUNTIME/status.json
RuntimeDirectory=mbox-$NAME
RuntimeDirectoryMode=0750
NoNewPrivileges=true
PrivateTmp=true
PrivateDevices=true
ProtectHome=true
ProtectSystem=strict
ProtectKernelTunables=true
ProtectKernelModules=true
ProtectKernelLogs=true
ProtectControlGroups=true
RestrictSUIDSGID=true
RestrictNamespaces=true
LockPersonality=true
MemoryDenyWriteExecute=true
CapabilityBoundingSet=
AmbientCapabilities=
RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6
ReadOnlyPaths=$ETC
ReadWritePaths=$RUNTIME

[Install]
WantedBy=multi-user.target
UNITFILE
chmod 0644 "$UNIT"
systemctl daemon-reload
installer_ok
installer_step "Initialize independent keys, SQLite and service"
# mboxctl init creates ONLY the staging config/DB, then enables ONLY staging service.
init_args=(init --listen "$LISTEN" --upstream "$UPSTREAM"
  --public-url "$PUBLIC_URL" --origin-url "$ORIGIN_URL" --first-user "$FIRST_USER")
[[ -z "$BASE_PATH" ]] || init_args+=(--base-path "$BASE_PATH")
"$BIN/mboxctl" "${init_args[@]}"
systemctl is-active --quiet "$SERVICE"
installer_ok
installer_step "Verify authenticated Origin health"
installer_task python3 "$BIN/health.py" "$LAB_ROOT"
echo 'EXPERIMENTAL ORIGIN READY (loopback only). No public HTTPS/QUIC/REG.RU ingress configured.'
echo "Staging CLI: sudo $BIN/mboxctl user list"
echo "Readiness: sudo python3 $BIN/health.py $LAB_ROOT"
echo "Logs: journalctl -u $SERVICE -f"
echo 'Never use the production /usr/local/bin/mboxctl for this instance.'
installer_done
