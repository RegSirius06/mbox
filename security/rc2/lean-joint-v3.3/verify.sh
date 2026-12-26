#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname -- "$0")"
sha256sum --strict --quiet -c SHA256SUMS
exec python3 -B -I verify.py
