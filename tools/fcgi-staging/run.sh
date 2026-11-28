#!/usr/bin/env bash
# Disposable *localhost only* Apache/mod_fcgid + TLS Origin test.
# Run on a VM/container with apache2, mod_fcgid, openssl and curl installed.
# No production DNS, SSH, REG.RU requests, or system Apache config changes.
set -Eeuo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
for binary in openssl python3 go curl; do command -v "$binary" >/dev/null || { echo "NOT_RUN: missing $binary" >&2; exit 2; }; done
# Both Debian and Arch distributions are supported without editing system Apache.
if command -v apache2 >/dev/null; then apache_bin=apache2
elif command -v httpd >/dev/null; then apache_bin=httpd
else echo 'NOT_RUN: install Apache for this isolated test' >&2; exit 2
fi
if [[ $(id -u) == 0 ]]; then echo 'NOT_RUN: execute in an unprivileged staging user (never root)' >&2; exit 2; fi
# Arch mod_fcgid with suEXEC requires a root Apache parent. Keep the
# test runner and generated relay unprivileged; elevate ONLY local httpd.
command -v sudo >/dev/null || { echo 'NOT_RUN: sudo required for local Apache with suEXEC' >&2; exit 2; }
sudo -v || { echo 'NOT_RUN: could not authorize isolated Apache startup' >&2; exit 2; }
module_dir="${MBOX_APACHE_MODULE_DIR:-}"
if [[ -z "$module_dir" ]]; then
  if [[ -d /usr/lib/apache2/modules ]]; then module_dir=/usr/lib/apache2/modules
  else module_dir=/usr/lib/httpd/modules; fi
fi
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
apache_started=0
stage_passed=0
crash_test=${MBOX_FCGI_INJECT_CRASH:-0}
[[ "$crash_test" == 0 || "$crash_test" == 1 || "$crash_test" == 2 || "$crash_test" == 3 || "$crash_test" == 4 ]] || { echo 'MBOX_FCGI_INJECT_CRASH must be 0, 1, 2, 3 or 4' >&2; exit 2; }
stage_workers=4
[[ "$crash_test" == 0 ]] || stage_workers=1
crash_curl_pids=()
# Only match executables from THIS mktemp directory, never arbitrary relay.fcgi.
staging_worker_pids() {
  local pid exe
  while IFS= read -r pid; do
    exe=$(readlink "/proc/$pid/exe" 2>/dev/null || true)
    if [[ "$exe" == "$work/www/relay.fcgi" || "$exe" == "$work/www/relay.fcgi (deleted)" ]]; then
      printf '%s\n' "$pid"
    fi
  done < <(pgrep -u "$(id -u)" -x relay.fcgi || true)
}
cleanup() {
  local rc=$? pid attempt
  trap - EXIT
  # Stop only curls started by this optional crash scenario.
  for pid in "${crash_curl_pids[@]}"; do kill -TERM "$pid" 2>/dev/null || true; done
  # Apache may leave FastCGI children orphaned even after -k stop.
  if [[ "$apache_started" == 1 ]]; then
    if ! sudo -n "$apache_bin" -k stop -f "$work/httpd.conf" >/dev/null 2>&1; then
      echo "STAGING_FAILED: Apache stop failed; inspect $work/httpd.pid" >&2
      rc=1
    fi
  fi
  # Only terminate same-user relay processes whose executable is our staging binary.
  while IFS= read -r pid; do kill -TERM "$pid" 2>/dev/null || true; done < <(staging_worker_pids)
  for attempt in {1..20}; do
    [[ -z $(staging_worker_pids) ]] && break
    sleep 0.1
  done
  while IFS= read -r pid; do kill -KILL "$pid" 2>/dev/null || true; done < <(staging_worker_pids)
  if [[ -n $(staging_worker_pids) ]]; then
    echo "STAGING_FAILED: orphaned relay.fcgi survived cleanup" >&2
    rc=1
  else
    echo 'STAGING_CLEANUP_PASS: no relay.fcgi workers from this run remain'
  fi
  [[ -z "$origin_pid" ]] || kill "$origin_pid" 2>/dev/null || true
  if [[ -f "$work/httpd-error.log" ]]; then
    if grep -q 'fcgid:emerg' "$work/httpd-error.log"; then
      echo 'STAGING_WARNING: mod_fcgid emergency log line detected; inspect shutdown ordering' >&2
    fi
    echo "STAGING_ERROR_LOG: $work/httpd-error.log"
  fi
  rm -f "$work/origin.key" "$work/origin.crt" "$work/origin.secret"
  if [[ "$rc" == 0 && "$stage_passed" == 1 ]]; then
    if [[ "$crash_test" == 3 || "$crash_test" == 4 ]]; then
      echo 'APACHE_FCGID_STAGING_PASS: 100 sequential, 100 concurrent, POST echo, 16 abrupt disconnects, real watchdog + 20 recovery requests; cleanup verified'
    else
      echo 'APACHE_FCGID_STAGING_PASS: 100 sequential, 100 concurrent, POST echo, bounded slow Origin, 16 abrupt client disconnects, 20 recovery requests; cleanup verified'
    fi
  fi
  exit "$rc"
}
trap cleanup EXIT
mkdir -m 0700 "$work/www" "$work/relay-runtime" "$work/fcgid-ipc"
# Mode 3 exercises the *actual* fcgiWatchdog callback, not SIGKILL.
# Compile a separate, fail-closed test-only binary with a 2s limit;
# production builds still use their unchanged 45s limit.
if [[ "$crash_test" == 3 || "$crash_test" == 4 ]]; then
  (cd "$root" && CGO_ENABLED=0 GO111MODULE=off go build \
     -tags mbox_fcgistage_watchdog -o "$work/www/relay.fcgi" ./relay)
else
  (cd "$root" && CGO_ENABLED=0 GO111MODULE=off go build -o "$work/www/relay.fcgi" ./relay)
fi
chmod 0700 "$work/www/relay.fcgi"
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj '/CN=localhost' \
  -addext 'subjectAltName=DNS:localhost' -keyout "$work/origin.key" -out "$work/origin.crt" >/dev/null 2>&1
python3 - "$work" "$origin_port" <<'PY'
import json, os, pathlib, sys
root = pathlib.Path(sys.argv[1]); port = int(sys.argv[2])
(root/'origin.secret').write_text(os.urandom(32).hex()+'\n')
(root/'relay.json').write_text(json.dumps({
    'target': f'https://localhost:{port}', 'allowed_exact': ['/health','/slow','/delay','/echo'],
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
# All HTTP and FastCGI request workers drop back to the staging user.
User $(id -un)
Group $(id -gn)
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
EOF
if [[ "$crash_test" == 3 || "$crash_test" == 4 ]]; then
  echo 'FcgidInitialEnv MBOX_FCGI_STAGE_WATCHDOG enabled' >>"$work/httpd.conf"
fi
cat >> "$work/httpd.conf" <<EOF
FcgidIPCDir "$work/fcgid-ipc"
FcgidMaxProcesses $stage_workers
FcgidMaxProcessesPerClass $stage_workers
FcgidIdleTimeout 30
FcgidIOTimeout 35
FcgidConnectTimeout 5
EOF
"$apache_bin" -t -f "$work/httpd.conf"
python3 "$root/tools/fcgi-staging/origin_stub.py" --port "$origin_port" --cert "$work/origin.crt" --key "$work/origin.key" --slow-marker "$work/slow.entered" &
origin_pid=$!
sudo -n "$apache_bin" -X -f "$work/httpd.conf" &
apache_pid=$!
apache_started=1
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
# Test ordinary POST through actual mod_fcgid and signed relay -> local HTTPS Origin.
post_code=$(curl -sS -o /dev/null -w '%{http_code}' --max-time 5 \
  -X POST --data-binary 'staging' "http://127.0.0.1:$front_port/relay.fcgi/echo")
[[ "$post_code" == 204 ]] || { echo "STAGING_FAILED: POST echo status=$post_code" >&2; exit 1; }
# One slow Origin call must fail promptly (20s relay context), then not poison
# the worker or break future requests. This is NOT a 45s watchdog test.
if [[ "$crash_test" != 3 && "$crash_test" != 4 ]]; then
  slow_code=$(curl -sS -o /dev/null -w '%{http_code}' --max-time 30 \
    "http://127.0.0.1:$front_port/relay.fcgi/slow")
  [[ "$slow_code" == 502 ]] || { echo "STAGING_FAILED: bounded slow Origin status=$slow_code" >&2; exit 1; }
else
  # Prove the staging-only build has the shortened limit before testing.
  grep -Eq 'FCGI_WORKER_START .*handler_limit_s=2' "$work/httpd-error.log" || {
    echo 'STAGING_FAILED: real watchdog test binary not active' >&2; exit 1;
  }
fi
# Client sends partial HTTP bodies and disconnects. Apache may buffer and
# discard them before invoking FastCGI; the meaningful invariant is recovery.
python3 - "$front_port" <<'PYPROBE'
import socket, sys
port = int(sys.argv[1])
for _ in range(16):
    with socket.create_connection(('127.0.0.1', port), 2) as conn:
        conn.settimeout(2)
        conn.sendall((
            'POST /relay.fcgi/echo HTTP/1.1\r\n'
            'Host: 127.0.0.1\r\n'
            'Content-Length: 1024\r\n'
            'Connection: close\r\n\r\n'
            'x'
        ).encode('ascii'))
PYPROBE
for _ in $(seq 1 20); do
  code=$(curl -sS -o /dev/null -w '%{http_code}' --max-time 4 "$url")
  [[ "$code" == 200 ]] || { echo "STAGING_FAILED: recovery after abrupt body close status=$code" >&2; exit 1; }
done
kill -0 "$apache_pid" "$origin_pid" || { echo 'STAGING_FAILED: Apache or Origin died' >&2; exit 1; }
# Optional failure injection: with one FastCGI worker, kill exactly the worker
# handling /slow, then measure queued requests and confirmed recovery. A
# SIGKILL models abrupt process death; it does NOT trigger the Go watchdog.
if [[ "$crash_test" == 1 ]]; then
  rm -f "$work/slow.entered"
  curl -s -o /dev/null -w '%{http_code}' --max-time 12 \
    "http://127.0.0.1:$front_port/relay.fcgi/slow" >"$work/injected-slow.status" || : &
  crash_curl_pids+=("$!")
  entered=0
  for _ in {1..100}; do
    if [[ -f "$work/slow.entered" ]]; then entered=1; break; fi
    sleep 0.1
  done
  [[ "$entered" == 1 ]] || { echo 'STAGING_FAILED: injected /slow request did not reach Origin' >&2; exit 1; }
  mapfile -t victims < <(staging_worker_pids)
  [[ "${#victims[@]}" == 1 ]] || { echo "STAGING_FAILED: expected one FastCGI worker, got ${#victims[@]}" >&2; exit 1; }
  victim=${victims[0]}
  # Queue four otherwise healthy requests while the only worker is busy.
  for n in 1 2 3 4; do
    (curl -s -o /dev/null -w '%{http_code}' --max-time 12 "$url" || :) >"$work/queued-$n.status" &
    crash_curl_pids+=("$!")
  done
  sleep 0.3
  # Recheck the exact executable immediately before killing it.
  exe=$(readlink "/proc/$victim/exe" 2>/dev/null || true)
  [[ "$exe" == "$work/www/relay.fcgi" ]] || { echo 'STAGING_FAILED: worker changed before crash injection' >&2; exit 1; }
  kill -KILL "$victim" || { echo 'STAGING_FAILED: crash injection could not terminate worker' >&2; exit 1; }
  for pid in "${crash_curl_pids[@]}"; do wait "$pid" || :; done
  crash_curl_pids=()
  slow_status=$(cat "$work/injected-slow.status")
  [[ "$slow_status" != 200 && "$slow_status" != 204 ]] || { echo 'STAGING_FAILED: killed worker unexpectedly completed /slow' >&2; exit 1; }
  queued_ok=0
  queued_failed=0
  for n in 1 2 3 4; do
    status=$(cat "$work/queued-$n.status")
    if [[ "$status" == 200 ]]; then ((queued_ok+=1)); else ((queued_failed+=1)); fi
  done
  # Apache/mod_fcgid must respawn and handle subsequent healthy requests.
  recovered=0
  for _ in {1..50}; do
    status=$(curl -s -o /dev/null -w '%{http_code}' --max-time 2 "$url" || :)
    if [[ "$status" == 200 ]]; then recovered=1; break; fi
    sleep 0.2
  done
  [[ "$recovered" == 1 ]] || { echo 'STAGING_FAILED: no recovery after injected worker crash' >&2; exit 1; }
  for _ in {1..20}; do
    status=$(curl -s -o /dev/null -w '%{http_code}' --max-time 4 "$url" || :)
    [[ "$status" == 200 ]] || { echo "STAGING_FAILED: post-crash request status=$status" >&2; exit 1; }
  done
  echo "STAGING_INJECTED_WORKER_CRASH: slow_status=$slow_status queued_200=$queued_ok queued_failed=$queued_failed recovery_20=PASS"
  echo 'STAGING_NOTE: SIGKILL simulates sudden worker death; Go watchdog exit itself is covered only by unit tests'
elif [[ "$crash_test" == 2 || "$crash_test" == 3 ]]; then
  # Confirm TWO requests are actively executing inside the SAME Go worker.
  # Unlike the four fast health requests in mode 1, neither may finish
  # before the injected worker death. Thread-specific markers are emitted
  # only after each request has reached the local fake Origin.
  rm -f "$work/slow.entered" "$work"/slow.entered.*
  if [[ "$crash_test" == 3 || "$crash_test" == 4 ]]; then
    watchdog_log_start=$(wc -l < "$work/httpd-error.log")
  fi
  for n in 1 2; do
    (curl -s -o /dev/null -w '%{http_code}' --max-time 12 \
       "http://127.0.0.1:$front_port/relay.fcgi/slow" || :) >"$work/inflight-$n.status" &
    crash_curl_pids+=("$!")
  done
  two_entered=0
  for _ in {1..100}; do
    # glob returns the literal pattern when no match; explicitly count files.
    entered_count=$(find "$work" -maxdepth 1 -type f -name 'slow.entered.*' | wc -l)
    if [[ "$entered_count" -ge 2 ]]; then two_entered=1; break; fi
    sleep 0.1
  done
  [[ "$two_entered" == 1 ]] || { echo 'STAGING_FAILED: two in-flight requests did not reach Origin' >&2; exit 1; }
  mapfile -t victims < <(staging_worker_pids)
  [[ "${#victims[@]}" == 1 ]] || { echo "STAGING_FAILED: expected one worker, got ${#victims[@]}" >&2; exit 1; }
  victim=${victims[0]}
  exe=$(readlink "/proc/$victim/exe" 2>/dev/null || true)
  [[ "$exe" == "$work/www/relay.fcgi" ]] || { echo 'STAGING_FAILED: worker changed before crash' >&2; exit 1; }
  if [[ "$crash_test" == 2 ]]; then
    kill -KILL "$victim"
  fi
  # In mode 3 no signal is injected: the real Go request watchdog must
  # log FCGI_WATCHDOG_EXIT and terminate the worker by itself.
  for pid in "${crash_curl_pids[@]}"; do wait "$pid" || :; done
  if [[ "$crash_test" == 3 || "$crash_test" == 4 ]]; then
    tail -n "+$((watchdog_log_start + 1))" "$work/httpd-error.log" |
      grep -q 'FCGI_WATCHDOG_EXIT reason=request_deadline' || {
        echo 'STAGING_FAILED: no new FCGI_WATCHDOG_EXIT recorded' >&2; exit 1;
      }
    # A zombie PID can survive briefly until Apache reaps the child.
    # Check the actual executable instead of kill -0 on a potentially dead PID.
    for current in $(staging_worker_pids); do
      [[ "$current" != "$victim" ]] || {
        echo 'STAGING_FAILED: watchdog worker still executing' >&2; exit 1;
      }
    done
  fi
  crash_curl_pids=()
  inflight_failed=0
  for n in 1 2; do
    status=$(cat "$work/inflight-$n.status")
    if [[ "$status" != 200 && "$status" != 204 ]]; then
      ((inflight_failed+=1))
    fi
  done
  [[ "$inflight_failed" == 2 ]] || { echo "STAGING_FAILED: only $inflight_failed/2 in-flight requests failed" >&2; exit 1; }
  # A new FastCGI worker must be spawned; the old one must not be reused.
  new_worker=0
  for _ in {1..50}; do
    status=$(curl -s -o /dev/null -w '%{http_code}' --max-time 2 "$url" || :)
    if [[ "$status" == 200 ]]; then
      mapfile -t after_pids < <(staging_worker_pids)
      for candidate in "${after_pids[@]}"; do
        if [[ "$candidate" != "$victim" ]]; then new_worker=1; break; fi
      done
    fi
    [[ "$new_worker" == 1 ]] && break
    sleep 0.2
  done
  [[ "$new_worker" == 1 ]] || { echo 'STAGING_FAILED: no replacement worker after crash' >&2; exit 1; }
  for _ in {1..20}; do
    status=$(curl -s -o /dev/null -w '%{http_code}' --max-time 4 "$url" || :)
    [[ "$status" == 200 ]] || { echo "STAGING_FAILED: multi-inflight recovery status=$status" >&2; exit 1; }
  done
  if [[ "$crash_test" == 3 || "$crash_test" == 4 ]]; then
    echo 'STAGING_REAL_WATCHDOG: inflight=2 failed=2 watchdog_exit=PASS replacement_worker=PASS recovery_20=PASS'
  else
    echo 'STAGING_MULTI_INFLIGHT_CRASH: inflight=2 failed=2 replacement_worker=PASS recovery_20=PASS'
    echo 'STAGING_NOTE: SIGKILL models worker-wide death, NOT real watchdog activation'
  fi
elif [[ "$crash_test" == 4 ]]; then
  # In the same FastCGI worker, one request exceeds the 2s staging watchdog
  # while a separate 3s request is still healthy. The 3s grace must allow the
  # healthy response to reach Apache before the stuck worker exits.
  rm -f "$work/slow.entered" "$work/slow.entered.healthy"
  watchdog_log_start=$(wc -l < "$work/httpd-error.log")
  (curl -s -o /dev/null -w '%{http_code}' --max-time 12 \
    "http://127.0.0.1:$front_port/relay.fcgi/slow" || :) >"$work/inflight-stuck.status" &
  crash_curl_pids+=("$!")
  for _ in {1..100}; do
    [[ -f "$work/slow.entered" ]] && break
    sleep 0.1
  done
  [[ -f "$work/slow.entered" ]] || { echo 'STAGING_FAILED: stuck request not in Origin' >&2; exit 1; }
  mapfile -t victims < <(staging_worker_pids)
  [[ "${#victims[@]}" == 1 ]] || { echo 'STAGING_FAILED: expected one worker before drain' >&2; exit 1; }
  victim=${victims[0]}
  (curl -s -o /dev/null -w '%{http_code}' --max-time 10 \
    "http://127.0.0.1:$front_port/relay.fcgi/delay" || :) >"$work/inflight-healthy.status" &
  crash_curl_pids+=("$!")
  for _ in {1..100}; do
    [[ -f "$work/slow.entered.healthy" ]] && break
    sleep 0.1
  done
  [[ -f "$work/slow.entered.healthy" ]] || { echo 'STAGING_FAILED: healthy request not in Origin' >&2; exit 1; }
  for pid in "${crash_curl_pids[@]}"; do wait "$pid" || :; done
  crash_curl_pids=()
  healthy_status=$(cat "$work/inflight-healthy.status")
  stuck_status=$(cat "$work/inflight-stuck.status")
  [[ "$healthy_status" == 200 ]] || { echo "STAGING_FAILED: healthy in-flight lost status=$healthy_status" >&2; exit 1; }
  [[ "$stuck_status" != 200 && "$stuck_status" != 204 ]] || { echo 'STAGING_FAILED: stuck request unexpectedly succeeded' >&2; exit 1; }
  tail -n "+$((watchdog_log_start + 1))" "$work/httpd-error.log" | grep -q 'FCGI_WATCHDOG_DRAIN grace_ms=3000' || {
    echo 'STAGING_FAILED: drain never started' >&2; exit 1;
  }
  tail -n "+$((watchdog_log_start + 1))" "$work/httpd-error.log" | grep -q 'FCGI_WATCHDOG_EXIT reason=request_deadline' || {
    echo 'STAGING_FAILED: no real watchdog exit' >&2; exit 1;
  }
  new_worker=0
  for _ in {1..50}; do
    status=$(curl -s -o /dev/null -w '%{http_code}' --max-time 2 "$url" || :)
    if [[ "$status" == 200 ]]; then
      mapfile -t after_pids < <(staging_worker_pids)
      for candidate in "${after_pids[@]}"; do
        if [[ "$candidate" != "$victim" ]]; then new_worker=1; break; fi
      done
    fi
    [[ "$new_worker" == 1 ]] && break
    sleep 0.2
  done
  [[ "$new_worker" == 1 ]] || { echo 'STAGING_FAILED: worker not replaced after drain' >&2; exit 1; }
  for _ in {1..20}; do
    status=$(curl -s -o /dev/null -w '%{http_code}' --max-time 4 "$url" || :)
    [[ "$status" == 200 ]] || { echo "STAGING_FAILED: post-drain recovery status=$status" >&2; exit 1; }
  done
  echo "STAGING_WATCHDOG_DRAIN: healthy_200=1 stuck_failed=1 watchdog_exit=PASS replacement_worker=PASS recovery_20=PASS"
else
  echo 'NOT_YET_TESTED: true worker watchdog termination, stalled FastCGI writer, 8h soak, provider-specific quotas'
fi
stage_passed=1
