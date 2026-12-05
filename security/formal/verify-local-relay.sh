#!/usr/bin/env bash
# Independent post-handshake contract; never runs against production.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
[[ $# -ge 1 && $# -le 2 && "$1" = /* && "${2:-}" =~ ^(--inspect)?$ ]] || {
    echo 'Usage: bash verify-local-relay.sh /absolute/new/evidence-directory [--inspect]' >&2; exit 2;
}
mkdir -- "$1"
out=$(realpath -- "$1")
python3 - "$out" <<'PY'
import hashlib, pathlib, re, sys, tarfile
out = pathlib.Path(sys.argv[1])
archive = pathlib.Path('evidence/rc1-v10.tar.gz')
expected_hash = '85cd58fb665051acd13e4551909b39238c40f997968842223f0e7d5e36f8f6ee'
if hashlib.sha256(archive.read_bytes()).hexdigest() != expected_hash:
    raise SystemExit('Evidence archive digest mismatch')
root = 'rc1-v10-debug-20261205T201429Z/'
with tarfile.open(archive, 'r:gz') as t:
    for name in ('original.spthy', 'mbox_auto.spthy', 'mbox_source_only.spthy',
                 'independent-source.log', 'all-proof.log'):
        m = t.getmember(root + name)
        if not m.isfile():
            raise SystemExit('Unexpected archive member: ' + name)
        (out / name).write_bytes(t.extractfile(m).read())
if (out / 'original.spthy').read_bytes() != pathlib.Path('mbox_local_relay.spthy').read_bytes():
    raise SystemExit('Archived original differs from current model')
full = (out / 'mbox_auto.spthy').read_text()
source = (out / 'mbox_source_only.spthy').read_text()
if full.split('lemma local_uplink_authentic:')[0] != source.split('lemma AUTO_typing')[0]:
    raise SystemExit('Source-only and full rules differ')
if re.search(r'^\s*(restriction|axiom)\s+', full + '\n' + source, re.M):
    raise SystemExit('Unexpected trace restriction or axiom')
if re.findall(r'^lemma\s+([^\n]+)', source, re.M) != ['AUTO_typing [use_induction]:']:
    raise SystemExit('Unexpected source-only lemmas')
def formula(s):
    return re.sub(r'\s+', '', re.search(r'lemma AUTO_typing[^:]*:\s*all-traces\s*"([^"]*)"', s).group(1))
if formula(full) != formula(source):
    raise SystemExit('Source lemma formula differs')
if re.findall(r'^lemma[^\n]*\[([^\]]+)\]', full, re.M) != ['sources']:
    raise SystemExit('Unexpected full theory lemma attributes')
print('PASS: exact archived inputs, matching source formula and rules, original model unchanged')
PY
check_log() {
    python3 - "$1" "$2" <<'PY'
import pathlib, re, sys
src, log = (pathlib.Path(p).read_text() for p in sys.argv[1:])
expected = {name: quant for name, quant in re.findall(
    r'^lemma\s+(\w+)(?:\s*\[[^\]]+\])?\s*:\s*(all-traces|exists-trace)', src, re.M)}
if len(expected) not in (1, 10) or 'All wellformedness checks were successful.' not in log:
    raise SystemExit('Missing model assertions or wellformedness result')
if re.search(r'\bsorry\b|analysis incomplete|falsified', log, re.I):
    raise SystemExit('Incomplete or falsified proof')
parts = re.split(r'summary of summaries:', log, flags=re.I)
if len(parts) != 2:
    raise SystemExit('Missing or ambiguous summary')
rows = re.findall(r'^\s*(\w+)\s+\((all-traces|exists-trace)\):\s+verified\s+\((\d+) steps?\)', parts[1], re.M)
if len(rows) != len(expected) or {n:q for n,q,_ in rows} != expected:
    raise SystemExit('Not all expected assertions verified')
print(f'PASS: {pathlib.Path(sys.argv[2]).name}: {len(rows)} assertions, {sum(int(s) for _,_,s in rows)} steps')
PY
}
check_log "$out/mbox_source_only.spthy" "$out/independent-source.log"
check_log "$out/mbox_auto.spthy" "$out/all-proof.log"
if [[ ${2:-} == --inspect ]]; then
    echo 'Archived evidence checked; no new prover execution.'
    exit 0
fi
for cmd in tamarin-prover maude timeout; do command -v "$cmd" >/dev/null; done
tamarin-prover --version > "$out/tamarin-version.txt" 2>&1
sha256sum "$(command -v tamarin-prover)" "$(command -v maude)" > "$out/tools.sha256"
for model in mbox_source_only mbox_auto; do
    timeout --kill-after=30s "${TAMARIN_TIMEOUT:-30m}" tamarin-prover "$out/$model.spthy" \
        --prove --derivcheck-timeout=300 --quit-on-warning +RTS -N"${THREADS:-8}" -RTS \
        2>&1 | tee "$out/$model.replay.log"
    check_log "$out/$model.spthy" "$out/$model.replay.log"
done
echo 'PASS: independent source lemma, then all 10 assertions; not code refinement.'
