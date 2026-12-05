#!/usr/bin/env bash
# Rebuild the exact original HEV release with Android-only private IPC.
# No push, no install, no production access. Requires Git, Python, JDK and NDK.
set -euo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
HEV=c5584feca8f6df70ee53eb2879e034b849a3d15a
CORE=dadbb54bf7509f6dea3c1b30e45198efa400679c
ndk=${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT:-}}
if [[ -z "$ndk" ]]; then
  sdk=${ANDROID_HOME:-${ANDROID_SDK_ROOT:-$HOME/Android/Sdk}}
  if [[ -x "$sdk/ndk/27.3.13750724/ndk-build" ]]; then
    ndk="$sdk/ndk/27.3.13750724"
  elif [[ -d "$sdk/ndk" ]]; then
    ndk=$(find "$sdk/ndk" -mindepth 1 -maxdepth 1 -type d | sort -Vr | head -n 1)
  fi
fi
if [[ -n "$ndk" && -x "$ndk/ndk-build" ]]; then
  NDK_BUILD="$ndk/ndk-build"
elif command -v ndk-build >/dev/null 2>&1; then
  NDK_BUILD=$(command -v ndk-build)
else
  echo 'Android NDK not found. Set ANDROID_NDK_HOME or install NDK r27d (sdkmanager "ndk;27.3.13750724").' >&2
  exit 1
fi
[[ -z "${JAVA_HOME:-}" ]] || export PATH="$JAVA_HOME/bin:$PATH"
command -v javac >/dev/null
command -v jar >/dev/null
command -v python3 >/dev/null
work=$(mktemp -d "${TMPDIR:-/tmp}/mbox-hev.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
src="$work/hev"
git clone --depth 1 --branch 2.19.3 --single-branch https://github.com/heiher/hev-socks5-tunnel.git "$src"
[[ $(git -C "$src" rev-parse HEAD) == "$HEV" ]]
git -C "$src" submodule update --init --recursive
[[ $(git -C "$src/src/core" rev-parse HEAD) == "$CORE" ]]
git -C "$src/src/core" apply --check "$ROOT/third_party/patches/hev-2.19.3-private-unix.patch"
git -C "$src/src/core" apply "$ROOT/third_party/patches/hev-2.19.3-private-unix.patch"
git -C "$src/src/core" diff --check
printf 'HEV source: %s\nHEV core: %s\nNDK: %s\n' "$HEV" "$CORE" "$NDK_BUILD"
[[ ! -f "$(dirname "$NDK_BUILD")/source.properties" ]] || cat "$(dirname "$NDK_BUILD")/source.properties"
git -C "$src" submodule status --recursive
ln -s . "$src/jni"
(cd "$src" && "$NDK_BUILD" APP_MODULES=hev-socks5-tunnel APP_ABI=arm64-v8a -j"${JOBS:-$(nproc)}")
mkdir -p "$work/classes"
javac --release 8 -Xlint:-options -d "$work/classes" "$src/android/hev/htproxy/TProxyService.java"
(cd "$work/classes" && jar cf "$work/classes.jar" .)
python3 - "$src/libs/arm64-v8a/libhev-socks5-tunnel.so" "$work/classes.jar" "$work/hev-socks5-tunnel.aar" <<'PY'
import pathlib, sys, zipfile
native, classes, output = map(pathlib.Path, sys.argv[1:])
blob = native.read_bytes()
assert blob[:4] == b'\x7fELF' and b'MBOX_HEV_PRIVATE_UNIX_V1' in blob, 'private HEV marker absent'
with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED) as z:
    z.writestr('AndroidManifest.xml', '<?xml version="1.0" encoding="utf-8"?>\n<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="hev.socks5.tunnel"><uses-sdk android:minSdkVersion="29"/></manifest>\n')
    z.writestr('proguard.txt', '-keep class hev.htproxy.** { *; }\n')
    z.writestr('classes.jar', classes.read_bytes())
    z.writestr('jni/arm64-v8a/libhev-socks5-tunnel.so', blob)
PY
out="$ROOT/android/app/libs"
install -m 0644 "$work/hev-socks5-tunnel.aar" "$out/hev-socks5-tunnel.aar.new"
mv -- "$out/hev-socks5-tunnel.aar.new" "$out/hev-socks5-tunnel.aar"
(cd "$out" && sha256sum hev-socks5-tunnel.aar > hev-socks5-tunnel.aar.sha256)
(cd "$out" && sha256sum -c hev-socks5-tunnel.aar.sha256)
echo 'Private HEV AAR ready (arm64 only, matching MBox supported ABI).'
