#!/usr/bin/env bash
# Symbolic/invariant verification only. No production, no real credentials.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
if [[ $# != 1 || "$1" != /* ]]; then echo "Usage: bash verify.sh /absolute/path/to/formal-logs" >&2; exit 2; fi
mkdir -p -- "$1"
logs=$(realpath -- "$1")
for cmd in lean tamarin-prover python3 timeout; do
  command -v "$cmd" >/dev/null || { echo "Missing $cmd; formal gate NOT RUN" >&2; exit 1; }
done
lean --version | tee "$logs/lean-version.txt"
tamarin-prover --version 2>&1 | tee "$logs/tamarin-version.txt"
if grep -Eiq 'unsupported version|Maude version .*unsupported' "$logs/tamarin-version.txt"; then
  echo 'Unsupported Maude: install a supported version; gate NOT RUN' >&2; exit 1
fi
if ! lean MBox.lean 2>&1 | tee "$logs/lean.txt"; then
  echo 'Lean gate FAIL' >&2; exit 1
fi
# Reject admitted proofs even if Lean itself exits successfully.
if grep -Eiq 'sorryAx|declaration uses .sorry.|(^|[^[:alpha:]_])admit([^[:alpha:]_]|$)' "$logs/lean.txt" ||
   grep -Eq '^[[:space:]]*(axiom|constant|opaque)[[:space:]]' MBox.lean; then
  echo 'Unresolved or unaudited proof assumption; Lean gate FAIL' >&2; exit 1
fi
# Positive evidence that every explicitly requested axiom report was emitted.
python3 - "$logs/lean.txt" <<'PY'
import pathlib, re, sys
src = pathlib.Path('MBox.lean').read_text()
log = pathlib.Path(sys.argv[1]).read_text()
names = re.findall(r'^#print axioms\s+(\S+)', src, re.M)
if not names or any(n not in log for n in names):
    raise SystemExit('Missing Lean axiom reports; manual review required')
print('Lean: compiled, required axiom reports present; review allowed axioms manually')
PY
# A successful program exit is not proof of all lemmas.
for theory in mbox_boundaries; do
# Limit the total proof search; a timeout is INCOMPLETE, not PASS.
if ! timeout --kill-after=30s "${TAMARIN_TIMEOUT:-2h}" tamarin-prover --quit-on-warning --derivcheck-timeout="${DERIVCHECK_TIMEOUT:-300}" --prove "$theory.spthy" +RTS -N"${THREADS:-16}" -RTS 2>&1 | tee "$logs/$theory.txt"; then
  echo 'Tamarin failed or timed out; formal gate INCOMPLETE' >&2; exit 1
fi
python3 - "$logs/$theory.txt" "$theory.spthy" <<'PY'
import pathlib, re, sys
src = pathlib.Path(sys.argv[2]).read_text()
log = pathlib.Path(sys.argv[1]).read_text()
names = re.findall(r'^lemma\s+([A-Za-z0-9_]+)\s*:', src, re.M)
if (not names or 'summary of summaries' not in log.lower()
    or 'All wellformedness checks were successful.' not in log
    or re.search(r'\bsorry\b|analysis incomplete|falsified', log, re.I)):
    raise SystemExit('No recognizable Tamarin summary; manual review required')
summary = re.split(r'summary of summaries', log, flags=re.I)[-1]
# Standard Tamarin CLI summary: name (all-traces/exists-trace): verified (...)
failed = []
for name in names:
    match = re.search(r'^\s*' + re.escape(name) + r'\s*\((?:all-traces|exists-trace)\)\s*:\s*verified\b', summary, re.M)
    print(('VERIFIED ' if match else 'NOT VERIFIED ') + name)
    if not match:
        failed.append(name)
if failed or re.search(r'warning|wellformedness.*fail', summary, re.I) or re.search(r'wellformedness[^\n]*(?:fail|warning)|warning[^\n]*wellformedness', log, re.I):
    raise SystemExit('Tamarin gate INCOMPLETE/FAIL; inspect full log')
print('All listed symbolic lemmas and reachability witnesses verified; review warnings in full log')
PY
done
bash replay.sh "$logs/rc1-v08"
# The intended exists-trace counterexample is positive evidence of the early OPEN limitation.
echo 'Lean/Tamarin gates finished. Computational CryptoVerif proof: NOT PROVIDED / NOT RUN.'
echo 'Do not claim computational security or full MBox verification from these results.'
