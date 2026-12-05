#!/usr/bin/env bash
# Compile and test in a disposable, unprivileged worktree/VM. No deploy/push.
set -euo pipefail
if [[ $# != 1 ]]; then echo 'Usage: bash security/check-linux.sh /absolute/path/to/evidence' >&2; exit 2; fi
[[ $(uname -s) == Linux ]] || { echo 'Run on Linux' >&2; exit 2; }
[[ $(id -u) != 0 ]] || { echo 'Run as an ordinary user, not root' >&2; exit 2; }
cd "$(git rev-parse --show-toplevel)"
[[ "$1" = /* ]] || { echo 'Use absolute evidence path outside repository' >&2; exit 2; }
mkdir -p -- "$1"
out=$(realpath -- "$1")
case "$out/" in "$(pwd -P)/"*) echo 'Evidence must be outside worktree' >&2; exit 2;; esac
[[ ! -e "$out/status.tsv" ]] || { echo 'Choose a new evidence directory' >&2; exit 2; }
mkdir -p "$out/bin"
printf 'stage\tstatus\n' > "$out/status.tsv"
run() {
  local name=$1; shift
  printf '\n=== %s ===\n' "$name"
  if "$@" 2>&1 | tee "$out/$name.log"; then
    printf '%s\tPASS\n' "$name" | tee -a "$out/status.tsv"
  else
    printf '%s\tFAIL\n' "$name" | tee -a "$out/status.tsv"
    exit 1
  fi
}
modrun() { local dir=$1; shift; (cd "$dir" && "$@"); }
format_check() {
  local result
  result=$(git diff --name-only -z HEAD -- '*.go' | xargs -0 -r gofmt -l) || return 1
  if [[ -n "$result" ]]; then printf '%s\n' "$result"; return 1; fi
}
meta() { uname -a; git rev-parse HEAD; git status --short; go version; go env GOOS GOARCH CGO_ENABLED GOTOOLCHAIN; }
export GOOS=linux
unset MBOX_MBD3_E2E MBOX_MBD3_GATEWAYS MBOX_MBD3_UDP MBOX_MBD3_KEY_EXHAUSTION MBOX_LONG_TEST
python=${PYTHON:-python3}
run environment meta
git diff HEAD --binary > "$out/applied.diff"
sha256sum "$out/applied.diff" > "$out/applied.diff.sha256"
run whitespace git diff HEAD --check
run gofmt format_check
run build-client go build -o "$out/bin/mbox-client" ./client
run build-origin go build -o "$out/bin/mbox-server" ./server
run build-relay go build -o "$out/bin/mbox-relay" ./relay
run build-root go build ./...
run build-native-quic modrun native-quic go build -o "$out/bin/mbox-native-quic" .
run build-native-quic-all modrun native-quic go build ./...
for module in . common/dgram common/originauth native-quic; do
  tag=${module//\//-}; [[ $tag != . ]] || tag=root
  run "vet-$tag" modrun "$module" go vet ./...
  run "test-$tag" modrun "$module" go test -count=1 -timeout=15m ./...
  run "race-$tag" modrun "$module" go test -race -count=1 -timeout=20m ./...
done
run mbd3-integration env MBOX_MBD3_E2E=1 MBOX_MBD3_GATEWAYS=1 MBOX_MBD3_UDP=1 \
  go test -race -v -count=1 -timeout=5m -run '^TestMBD3HTTPIndependentSessions$' ./server
run mbd3-key-exhaustion env MBOX_MBD3_E2E=1 MBOX_MBD3_UDP=1 MBOX_MBD3_KEY_EXHAUSTION=1 \
  go test -race -v -count=1 -timeout=5m -run '^TestMBD3HTTPIndependentSessions$' ./server
run pytest "$python" -m pytest -q tests
run source-layout "$python" tools/check-source-layout.py
run release-docs "$python" tools/check-release-docs.py
run finite-model "$python" security/formal/check_model.py
run reference-vectors "$python" security/formal/reference_vectors.py
if [[ ${FUZZ:-1} == 1 ]]; then
  run fuzz-control go test -run='^$' -fuzz=FuzzRejectTamperedControlMetadata -fuzztime=15s ./common/controlmeta
  run fuzz-record go test -run='^$' -fuzz=FuzzNoiseTransportRecord -fuzztime=15s ./client
  run fuzz-query go test -run='^$' -fuzz=FuzzControlQueryParser -fuzztime=15s ./server
else
  printf 'fuzz\tNOT_RUN\n' >> "$out/status.tsv"
fi
if [[ ${LONG_TEST:-0} == 1 ]]; then
  run long-transport env MBOX_LONG_TEST=1 go test -race -count=1 -run '^TestMultiGBUploadChunking$' -timeout=30m ./client
else
  printf 'long-transport\tNOT_RUN\n' >> "$out/status.tsv"
fi
printf 'lean-tamarin\tSEPARATE_GATE\ncryptoverif\tOPEN_RESEARCH\nandroid-staging\tNOT_RUN\nreal-network-recovery-staging\tNOT_RUN\n' >> "$out/status.tsv"
echo "Linux test stages finished: $out/status.tsv"
echo 'No deployment. This is not a formal proof or release approval.'
