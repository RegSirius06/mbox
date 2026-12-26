#!/usr/bin/env bash
# Developer checks. No deployment, signing or publishing.
set -euo pipefail
mode=${1:---quick}
if [[ ($mode != --quick && $mode != --full) || $# -gt 2 || ($# == 2 && ${2:-} != --install) ]]; then
  echo 'Usage: bash tools/check-local.sh [--quick|--full] [--install]' >&2
  exit 2
fi
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
if [[ $mode == --full && -n ${JAVA_HOME:-} ]]; then export PATH="$JAVA_HOME/bin:$PATH"; fi

# Install missing host packages only on explicit request. Keep SDKs operator-managed.
check_host() {
  missing=()
  command -v git >/dev/null || missing+=(git)
  local minor=10
  if [[ $mode == --full ]]; then minor=11; fi
  python3 -c 'import sqlite3, ssl, sys; sys.exit(sys.version_info < (3, int(sys.argv[1])))' "$minor" 2>/dev/null || missing+=(python)
  node -e 'process.exit(Number(process.versions.node.split(".")[0]) < 16 ? 1 : 0)' 2>/dev/null || missing+=(nodejs)
  [[ $(pandoc --version 2>/dev/null) == "pandoc 3."* ]] || missing+=(pandoc-cli)
  if [[ $mode == --full ]]; then
    command -v openssl >/dev/null || missing+=(openssl)
    (GOTOOLCHAIN=local go version >/dev/null && command -v gofmt >/dev/null) 2>/dev/null || missing+=(go)
    command -v "${CC:-cc}" >/dev/null || missing+=(gcc)
    python3 -c 'import pytest' 2>/dev/null || missing+=(python-pytest)
    (java -version && javac -version && command -v jar) &>/dev/null || missing+=(jdk17-openjdk)
  fi
}
check_host
if [[ ${2:-} == --install && ${#missing[@]} -gt 0 ]]; then
  if [[ ! -f /etc/arch-release ]]; then
    echo '--install is for Arch Linux. See docs/HANDBOOK_BUILD.md for other systems.' >&2
    exit 2
  fi
  sudo pacman -S --needed "${missing[@]}"
  hash -r
  check_host
fi
if (( ${#missing[@]} )); then
  echo "Missing or incompatible tools (Arch packages): ${missing[*]}" >&2
  echo "Arch: bash tools/check-local.sh $mode --install" >&2
  echo 'Check PATH and docs/HANDBOOK_BUILD.md for required versions.' >&2
  exit 1
fi
if [[ $mode == --full ]]; then
  if [[ $(go env CGO_ENABLED) != 1 ]]; then
    echo 'Go race tests need CGO_ENABLED=1 and a working C compiler.' >&2
    exit 1
  fi
  sdk=${ANDROID_HOME:-${ANDROID_SDK_ROOT:-$HOME/Android/Sdk}}
  if [[ ! -f android/local.properties ]]; then
    export ANDROID_HOME="$sdk"
    if [[ ! -f "$sdk/platforms/android-36/android.jar" || ! -d "$sdk/build-tools/36.0.0" ]]; then
      echo 'Set ANDROID_HOME and run sdkmanager "platforms;android-36" "build-tools;36.0.0".' >&2
      exit 1
    fi
  fi
  if [[ ! -s android/app/libs/hev-socks5-tunnel.aar ]]; then
    echo 'Build the private AAR with bash android/tools/build-hev-private.sh (requires Android NDK).' >&2
    exit 1
  fi
fi

git diff --check
git diff --cached --check
python3 tests/test_access_period_api.py
node tests/quota_panel.cjs
python3 tools/check-source-layout.py
python3 tools/check-release-docs.py
python3 tools/build-handbook.py
if [[ $mode == --quick ]]; then exit 0; fi
go version
unformatted=$(gofmt -l client/mbd3_paths{,_test}.go native-quic/protected_dial{,_test}.go server/access.go server/access_period.go server/access_period_test.go)
if [[ -n $unformatted ]]; then echo "gofmt required: $unformatted" >&2; exit 1; fi
(cd common/originauth && go test -race -count=1 .)
go vet ./server
python3 security/rc3/check_trace.py
go test -race -count=1 ./server
go test -race -count=1 ./client
(cd native-quic && go test -race -count=1 .)
python3 -m pytest -q tests
(cd android && ./gradlew :app:testDebugUnitTest --tests io.mbox.android.SubscriptionCompatibilityTest && ./gradlew :app:lintRelease)
