#!/usr/bin/env bash
# Each operation is independent. A failed gate stops this invocation.
set +x
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
[[ "$(cat VERSION)" == 1.0.0-rc.3 ]]
apk=dist/release/MBox-1.0.0-rc.3-android-arm64.apk

android_env() {
  export JAVA_HOME="${JAVA_HOME:-/usr/lib/jvm/java-17-openjdk}"
  export ANDROID_HOME="${ANDROID_HOME:-$HOME/Android/Sdk}"
  export PATH="$JAVA_HOME/bin:$ANDROID_HOME/platform-tools:$ANDROID_HOME/build-tools/36.0.0:$PATH"
}
case "${1:-}" in
  verify)
    git diff --check
    git diff --cached --check
    python3 tools/check-source-layout.py
    python3 tools/check-release-docs.py
    python3 security/rc3/check_trace.py
    python3 -m pytest -q tests
    go vet ./client ./server ./relay
    go test -race -count=1 ./...
    MBOX_MBD3_E2E=1 MBOX_MBD3_GATEWAYS=1 MBOX_MBD3_UDP=1 go test -race -count=1 -run '^TestMBD3HTTPIndependentSessions$' -timeout=3m ./server
    echo RC3_VERIFY_OK
    ;;
  apk)
    android_env
    [[ -t 0 && -z "$(git status --porcelain)" ]] || { echo 'Use an interactive terminal and a clean commit.' >&2; exit 1; }
    : "${MBOX_RELEASE_SIGNER_SHA256:?Set trusted signer SHA-256}"
    export MBOX_RELEASE_KEYSTORE="${MBOX_RELEASE_KEYSTORE:-$HOME/.local/share/mbox-signing/mbox-release.p12}"
    export MBOX_RELEASE_KEY_ALIAS="${MBOX_RELEASE_KEY_ALIAS:-mbox-release}"
    [[ -f "$MBOX_RELEASE_KEYSTORE" && "$MBOX_RELEASE_SIGNER_SHA256" =~ ^[[:xdigit:]]{64}$ ]]
    if [[ -e "$apk" || -e "$apk.sha256" ]]; then
      backup=$(mktemp -d "$HOME/mbox-apk-backup.XXXXXXXX")
      echo "Saved earlier artifacts in $backup"
      for file in "$apk" "$apk.sha256"; do
        if [[ -f "$file" ]]; then mv -- "$file" "$backup/"; fi
      done
    fi
    bash tools/build-release-apk.sh
    git rev-parse HEAD > "$apk.commit"
    sha256sum "$apk"
    ;;
  phone)
    android_env
    [[ "$(cat "$apk.commit")" == "$(git rev-parse HEAD)" ]]
    (cd dist/release && sha256sum -c "$(basename "$apk").sha256")
    bash tools/check-production-apk.sh "$apk"
    adb get-state | grep -qx device
    adb shell getprop ro.product.model
    read -r -p 'Update this device in place? Type INSTALL: ' ok
    [[ "$ok" == INSTALL ]] || exit 1
    adb install -r "$apk"
    path=$(adb shell pm path io.mbox.android | tr -d '\r' | sed -n 's/^package:\(.*\/base\.apk\)$/\1/p')
    [[ "$path" =~ ^/data/app/[A-Za-z0-9_./~+=-]+/base\.apk$ ]]
    expected=$(sha256sum "$apk" | cut -d' ' -f1)
    actual=$(adb exec-out cat "$path" | sha256sum | cut -d' ' -f1)
    [[ "$expected" == "$actual" ]]
    echo APK_DEVICE_MATCH
    ;;
  origin)
    [[ $EUID == 0 && -t 0 ]]
    export PATH="/usr/local/go/bin:/usr/local/bin:$PATH"
    bash install.sh --check
    mboxctl config validate
    systemctl is-active --quiet mbox-server
    python3 tools/mbox-subscription/mbox_subscription.py check
    read -r -p 'Backup and update Origin and subscription service. VPN will restart. Type UPGRADE: ' ok
    [[ "$ok" == UPGRADE ]] || exit 1
    bash install.sh --upgrade-origin
    [[ -S /run/mbox/subscriptions.sock ]] || { echo 'Check custom credential socket path before updating issuer.' >&2; exit 1; }
    bash install.sh --with-subscriptions
    systemctl is-active --quiet mbox-server.service
    systemctl is-active --quiet mbox-subscription.service
    mboxctl doctor
    mboxctl relay rotation status
    echo ORIGIN_SERVICES_OK
    ;;
  relay)
    [[ $EUID == 0 && -t 0 && -s /etc/mbox/relay-deploy.json ]] || { echo 'Requires root, TTY and a saved deployment profile.' >&2; exit 1; }
    mboxctl relay deploy --dry-run
    read -r -p 'Deploy to the saved relay and enable daily full worker rotation? Type DEPLOY: ' ok
    [[ "$ok" == DEPLOY ]] || exit 1
    mboxctl relay deploy
    mboxctl relay test
    mboxctl cover test
    mboxctl cover simulate --hours 24
    mboxctl cover status
    echo 'Deployment complete. Checking unattended SSH for rotation separately.'
    mboxctl relay rotation dry-run --mode full || {
      echo 'Rotation unavailable. Do not redeploy. For ssh_publickey use tools/setup-rotation-key.py.' >&2
      exit 1
    }
    mboxctl relay rotation enable --mode full --hours 24
    mboxctl relay rotation status
    systemctl is-active --quiet mbox-relay-rotation.timer
    echo RELAY_CHECKS_OK
    ;;
  *) echo 'Usage: bash tools/rc3-rollout.sh verify|apk|phone|origin|relay' >&2; exit 2 ;;
esac
