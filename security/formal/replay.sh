#!/usr/bin/env bash
# Independent source proof first; then replay the full unrestricted model.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
[[ $# == 1 && $1 == /* ]] || { echo 'Usage: bash replay.sh /absolute/path/to/new-output' >&2; exit 2; }
for cmd in python3 tamarin-prover maude timeout; do command -v "$cmd" >/dev/null; done
out=$1
mkdir -- "$out"
python3 replay.py prepare "$out/archived"
tamarin-prover --version 2>&1 | tee "$out/tamarin-version.txt"
for job in source-only all; do
  case $job in
    source-only) input=mbox_source_only.spthy; kind=source ;;
    all) input=mbox_all.spthy; kind=all ;;
  esac
  timeout --kill-after=30s "${TAMARIN_TIMEOUT:-2h}" tamarin-prover \
    "$out/archived/$input" --prove --derivcheck-timeout=300 --quit-on-warning \
    +RTS -N"${THREADS:-16}" -RTS 2>&1 | tee "$out/$job.log"
  python3 replay.py "check-$kind" "$out/$job.log"
done
echo 'PASS: independent source lemma and all 13 full-model assertions replayed.'
