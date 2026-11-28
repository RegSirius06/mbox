#!/usr/bin/env bash
# Side-by-side MBox Lab APK. NEVER touches production release/signing outputs.
set -euo pipefail
umask 077
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
APK="$ROOT/app/build/outputs/apk/lab/app-lab.apk"

step() { printf '\n[%s] %s\n' "$(date +%H:%M:%S)" "$1"; }
run_visible() {
    local title="$1"; shift
    (while sleep 5; do printf '[%s] ... %s still running\n' "$(date +%H:%M:%S)" "$title"; done) &
    local heartbeat=$!
    local rc=0
    "$@" || rc=$?
    kill "$heartbeat" 2>/dev/null || true
    wait "$heartbeat" 2>/dev/null || true
    return "$rc"
}
on_failure() { printf '\nERROR: MBox Lab build failed at line %s. Production APK was not modified.\n' "$1" >&2; }
trap 'on_failure "$LINENO"' ERR

step '1/4 · Verifying bundled HEV library'
(cd "$ROOT/app/libs" && sha256sum -c hev-socks5-tunnel.aar.sha256)
step '2/4 · Compiling Android Go core + native QUIC (arm64)'
run_visible "Go core compilation" bash "$ROOT/tools/build-core.sh"
step '3/4 · Building independently installable MBox Lab APK'
(cd "$ROOT" && run_visible "Gradle Lab assemble" ./gradlew --console=plain :app:assembleLab)
step '4/4 · Verifying output exists'
[[ -s "$APK" ]] || { echo "Missing APK: $APK" >&2; exit 1; }
sha256sum "$APK"
printf 'LAB_APK_READY=%s\n' "$APK"
printf '%s\n' 'Package ID: io.mbox.android.lab (verify after install with pm path)'
printf '%s\n' 'No profile credentials or signing keystore were bundled.'
