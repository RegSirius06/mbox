#!/usr/bin/env bash
# Disposable *localhost only* Apache/mod_fcgid + TLS Origin test.
# Run on a VM/container with apache2, mod_fcgid, openssl and curl installed.
# No production DNS, SSH, REG.RU requests, or system Apache config changes.
set -Eeuo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
for binary in apache2 openssl python3 go curl; do command -v "$binary" >/dev/null || { echo "NOT_RUN: missing $binary" >&2; exit 2; }; done
if [[ $(id -u) == 0 ]]; then echo 'NOT_RUN: execute in an unprivileged staging user (never root)' >&2; exit 2; fi
module_dir="${MBOX_APACHE_MODULE_DIR:-/usr/lib/apache2/modules}"
for mod in mpm_event authz_core unixd fcgid mime; do
  [[ -f "$module_dir/mod_${mod}.so" ]] || { echo "NOT_RUN: missing mod_${mod}.so at $module_dir" >&2; exit 2; }
done
# Require the operator to choose free, loopback-only ports.
front_port="${MBOX_FCGI_FRONT_PORT:-19190}"
origin_port="${MBOX_FCGI_ORIGIN_PORT:-19191}"
[[ "$front_port" =~ ^[0-9]{4,5}$ && "$origin_port" =~ ^[0-9]{4,5}$ && "$front_port" != "$origin_port" ]] || {
  echo 'Invalid staging ports' >&2; exit 2; }
work="$(mktemp -d "${TMPDIR:-/tmp}/mbox-fcgi-stage-XXXXXXXX")"
chmod 0700 "$work"
origin_pid=''
apache_pid=''
cleanup() {
  [[ -z "$apache_pid" ]] || kill "$apache_pid" 2>/dev/null || true
  [[ -z "$origin_pid" ]] || kill "$origin_pid" 2>/dev/null || true
  # Preserve error log on failure for inspection, but remove the temporary PSK.
  if [[ -f "$work/httpd-error.log" ]]; then
    echo "STAGING_ERROR_LOG: $work/httpd-error.log"
  fi
  rm -f "$work/origin.key" "$work/origin.crt" "$work/origin.secret"
}
trap cleanup EXIT
mkdir -m 0700 "$work/www" "$work/relay-runtime" "$work/fcgid-ipc"
(cd "$root" && CGO_ENABLED=0 GO111MODULE=off go build -o "$work/www/relay.fcgi" ./relay)
chmod 0700 "$work/www/relay.fcgi"
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj '/CN=localhost' \
  -addext 'subjectAltName=DNS:localhost' -keyout "$work/origin.key" -out "$work/origin.crt" >/dev/null 2>&1
python3 - "$work" "$origin_port" <<'PY'
import json, os, pathlib, sys
root = pathlib.Path(sys.argv[1]); port = int(sys.argv[2])
(root/'origin.secret').write_text(os.urandom(32).hex()+'\n')
(root/'relay.json').write_text(json.dumps({
    'target': f'https://localhost:{port}', 'allowed_exact': ['/health','/slow','/echo'],
    'allowed_prefixes': [], 'max_slots': 4, 'max_body_bytes': 4096,
    'runtime_dir': str(root/'relay-runtime'),
    'origin_hmac_secret_file': str(root/'origin.secret')
}))
PY
chmod 0600 "$work/origin.key" "$work/origin.secret" "$work/relay.json"
# mod_fcgid uses the executable directly and passes inherited FastCGI socket.
cat > "$work/httpd.conf" <<EOF
ServerRoot "$work"
ServerName localhost
Listen 127.0.0.1:$front_port
PidFile "$work/httpd.pid"
ErrorLog "$work/httpd-error.log"
LogLevel warn
LoadModule mpm_event_module "$module_dir/mod_mpm_event.so"
LoadModule authz_core_module "$module_dir/mod_authz_core.so"
LoadModule unixd_module "$module_dir/mod_unixd.so"
LoadModule mime_module "$module_dir/mod_mime.so"
LoadModule fcgid_module "$module_dir/mod_fcgid.so"
TypesConfig /etc/mime.types
DocumentRoot "$work/www"
<Directory "$work/www">
  Require all granted
  Options +ExecCGI -Indexes
  AddHandler fcgid-script .fcgi
</Directory>
FcgidInitialEnv MBOX_RELAY_CONFIG "$work/relay.json"
FcgidInitialEnv SSL_CERT_FILE "$work/origin.crt"
FcgidIPCDir "$work/fcgid-ipc"
FcgidMaxProcesses 4
FcgidMaxProcessesPerClass 4
FcgidIdleTimeout 30
FcgidIOTimeout 35
FcgidConnectTimeout 5
EOF
apache2 -t -f "$work/httpd.conf"
python3 "$root/tools/fcgi-staging/origin_stub.py" --port "$origin_port" --cert "$work/origin.crt" --key "$work/origin.key" &
origin_pid=$!
apache2 -X -f "$work/httpd.conf" &
apache_pid=$!
ready=0
for _ in $(seq 1 45); do
  if curl -fsS --max-time 2 "http://127.0.0.1:$front_port/relay.fcgi/health" >/dev/null 2>&1; then ready=1; break; fi
  sleep 0.2
done
[[ "$ready" == 1 ]] || { echo "STAGING_FAILED: Apache/mod_fcgid did not return healthy response" >&2; exit 1; }
url="http://127.0.0.1:$front_port/relay.fcgi/health"
for _ in $(seq 1 100); do
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 4 "$url")
  [[ "$code" == 200 ]] || { echo "STAGING_FAILED: sequential health status=$code" >&2; exit 1; }
done
for _ in $(seq 1 25); do
  pids=()
  for j in 1 2 3 4; do
    (curl -fsS --max-time 4 "$url" >/dev/null) &
    pids+=("$!")
  done
  for pid in "${pids[@]}"; do wait "$pid" || { echo 'STAGING_FAILED: concurrent request' >&2; exit 1; }; done
  kill -0 "$apache_pid" "$origin_pid" || { echo 'STAGING_FAILED: worker process exited' >&2; exit 1; }
done
echo 'APACHE_FCGID_STAGING_PASS: health 100 sequential + 100 concurrency-4 requests; no unexplained failures'
echo 'NOT_YET_TESTED: stalled FastCGI writer, interrupted body, EOF, 8h soak, production provider quotas'
