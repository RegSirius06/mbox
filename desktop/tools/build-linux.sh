#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
[[ $(go env GOHOSTOS) == linux && $# == 1 ]] || { echo "Usage: $0 OUTPUT_DIRECTORY (Linux host)" >&2; exit 2; }
mkdir -p -- "$1"
out=$(cd -- "$1" && pwd)
cd "$root"
GOOS=linux GOARCH=$(go env GOHOSTARCH) go build -trimpath -o "$out/mbox-core" ./client
(cd native-quic && GOOS=linux GOARCH=$(go env GOHOSTARCH) go build -trimpath -o "$out/mbox-native-quic" .)
(cd desktop && CGO_ENABLED=0 go build -trimpath -o "$out/mbox" ./cmd/mbox)
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
git clone --depth 1 --branch 2.19.3 --single-branch https://github.com/heiher/hev-socks5-tunnel.git "$work/hev"
[[ $(git -C "$work/hev" rev-parse HEAD) == c5584feca8f6df70ee53eb2879e034b849a3d15a ]]
git -C "$work/hev" submodule update --init --recursive
[[ $(git -C "$work/hev/src/core" rev-parse HEAD) == dadbb54bf7509f6dea3c1b30e45198efa400679c ]]
# The private Unix implementation is identical; only enable its existing
# Android conditional for this dedicated Linux build, not for upstream HEV.
sed 's/^+#ifdef __ANDROID__$/+#if defined(__ANDROID__) || defined(__linux__)/' "$root/third_party/patches/hev-2.19.3-private-unix.patch" > "$work/private.patch"
git -C "$work/hev/src/core" apply --check "$work/private.patch"
git -C "$work/hev/src/core" apply "$work/private.patch"
make -C "$work/hev" -j"${JOBS:-$(nproc)}"
bin="$work/hev/bin/hev-socks5-tunnel"
[[ -x $bin ]] && grep -aFq MBOX_HEV_PRIVATE_UNIX_V1 "$bin"
install -m 755 "$bin" "$out/hev-socks5-tunnel"
printf 'Built Linux development binaries: %s\n' "$out"
