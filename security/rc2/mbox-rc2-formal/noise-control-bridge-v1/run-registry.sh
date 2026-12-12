#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
export PATH="$HOME/.elan/bin:$PATH"
command -v lean >/dev/null
command -v systemd-run >/dev/null
python3 check-registry.py
OUT="$HOME/mbox-rc2-formal/results/logs/rc2-registry-v1/$(date -u +%Y%m%dT%H%M%S.%NZ)"
mkdir -p "$OUT"
cp lean/RC2Registry.lean "$OUT/RC2Registry.lean"
sha256sum "$OUT/RC2Registry.lean" > "$OUT/input.sha256"
lean --version > "$OUT/lean-version.txt"
echo "Evidence: $OUT"
# Check the actual cgroup before replacing the guard process with the prover.
GUARD='import os, pathlib, sys
rel=next(l.split(":",2)[2] for l in pathlib.Path("/proc/self/cgroup").read_text().splitlines() if l.startswith("0::"))
p=pathlib.Path("/sys/fs/cgroup")/rel.lstrip("/")
m=(p/"memory.max").read_text().strip()
s=(p/"memory.swap.max").read_text().strip()
q,t=(p/"cpu.max").read_text().split()
if m=="max" or int(m)>4*1024**3 or s!="0" or q=="max" or int(q)>2*int(t):
    sys.exit("RESOURCE_GUARD_FAILED")
print("RESOURCE_GUARD_OK:",m,s,q,t,flush=True)
os.execvp(sys.argv[1],sys.argv[1:])'
set +e
systemd-run --user --scope --quiet -p MemoryMax=4G -p MemorySwapMax=0 -p CPUQuota=200% \
  python3 -c "$GUARD" timeout --kill-after=5s 90s lean "$OUT/RC2Registry.lean" 2>&1 | tee "$OUT/lean.log"
rc=${PIPESTATUS[0]}
set -e
python3 - "$OUT" "$rc" <<'PY'
import pathlib,re,sys
p=pathlib.Path(sys.argv[1]); rc=int(sys.argv[2])
s=(p/'RC2Registry.lean').read_text(); log=(p/'lean.log').read_text(errors='replace')
expected=re.findall(r'^#print axioms (\w+)\s*$',s,re.M)
names=re.findall(r'^theorem (\w+)\b',s,re.M)
assert expected and set(expected)==set(names) and len(expected)==len(set(expected))
allowed={'propext','Quot.sound','Classical.choice'}
verified=[]
for name in expected:
    pattern=(r"^'MBoxRC2Registry\."+re.escape(name)+r"' (?:does not depend on any axioms|depends on axioms: \[(.*?)\])\s*$")
    m=re.search(pattern,log,re.M)
    if m and {a.strip() for a in (m.group(1) or '').split(',') if a.strip()}<=allowed:
        verified.append(name)
status='VERIFIED_LOCAL_REGISTRY' if rc==0 and len(verified)==len(expected) and 'RESOURCE_GUARD_OK:' in log and 'sorryAx' not in log and 'declaration uses' not in log else 'FAILED_OR_INCOMPLETE'
(p/'status.tsv').write_text('scope\tstatus\texit\tchecked\ttotal\n'+f'LOCAL_REGISTRY\t{status}\t{rc}\t{len(verified)}\t{len(expected)}\n')
print(f'{status}: {len(verified)}/{len(expected)} axiom reports; exit {rc}')
print('Evidence:',p/'status.tsv')
print('No executable RC2 refinement theorem is claimed.')
sys.exit(0 if status=='VERIFIED_LOCAL_REGISTRY' else 1)
PY
