#!/usr/bin/env bash
# Compatibility wrapper for the current production build with the ORIGINAL production release signer.
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
: "${MBOX_RELEASE_KEYSTORE:?Set MBOX_RELEASE_KEYSTORE to your existing production keystore path}"
: "${MBOX_RELEASE_KEY_ALIAS:?Set MBOX_RELEASE_KEY_ALIAS}"
: "${MBOX_RELEASE_SIGNER_SHA256:?Set trusted production signer certificate SHA-256}"
exec bash "$ROOT/tools/build-release-apk.sh"
