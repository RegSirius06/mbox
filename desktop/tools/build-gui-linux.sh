#!/usr/bin/env bash
set -euo pipefail
[[ $(go env GOHOSTOS) == linux && $# == 1 ]] || { echo "Usage: $0 OUTPUT_DIRECTORY (Linux host)" >&2; exit 2; }
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
mkdir -p -- "$1"
out=$(cd -- "$1" && pwd)
cd "$root/desktop/gui"
# One exact Android asset, not a second independently maintained icon.
install -m 644 "$root/android/app/src/main/res/mipmap-xxxhdpi/ic_launcher.png" assets/ic_launcher.png
# Default upstream Go GLFW 3.4 includes both; spell out both tags so that
# an environment-specific single-backend build flag cannot select only one.
GOOS=linux GOARCH=$(go env GOHOSTARCH) CGO_ENABLED=1 go mod tidy
GOOS=linux GOARCH=$(go env GOHOSTARCH) CGO_ENABLED=1 go build -mod=readonly -tags=x11,wayland -trimpath -o "$out/mbox-gui" .
printf 'Built MBox GUI (X11 + Wayland): %s/mbox-gui\n' "$out"
