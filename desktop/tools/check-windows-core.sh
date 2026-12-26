#!/usr/bin/env bash
# Compile-only inventory of Windows port blockers. Never changes source or
# runs VPN processes. The current RC2 core is not claimed Windows-compatible.
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
export GOOS=windows GOARCH=amd64 CGO_ENABLED=0
failed=0
check() {
    local name=$1 dir=$2 pkg=$3
    printf '\n=== %s (Windows/amd64) ===\n' "$name"
    if (cd "$dir" && go build -mod=readonly -trimpath -o "$work/$name.exe" "$pkg"); then
        printf '%s: BUILD PASS (compile only)\n' "$name"
    else
        printf '%s: BUILD FAILED; see compiler/dependency diagnostics above\n' "$name" >&2
        failed=1
    fi
}
check mbox-core "$root" ./client
check mbox-native-quic "$root/native-quic" .
exit "$failed"
