#!/usr/bin/env python3
"""One bounded job at a time; save results immediately, including failures."""
import argparse
import datetime
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
MODEL = ROOT / "models/05_data_plane_contract.spthy"
OUT = Path.home() / "mbox-rc2-formal/results/logs/rc2-data-plane-v1"
EXTRA = Path.home() / "mbox-security-lab/tools"
os.environ["PATH"] = f"{EXTRA}/maude-3.5.1:{EXTRA}/bin:{Path.home()}/.elan/bin:" + os.environ.get("PATH", "")

GUARD = """
import os, pathlib, sys
rel = next(x.split(':', 2)[2] for x in pathlib.Path('/proc/self/cgroup').read_text().splitlines() if x.startswith('0::'))
p = pathlib.Path('/sys/fs/cgroup') / rel.lstrip('/')
m = (p/'memory.max').read_text().strip()
s = (p/'memory.swap.max').read_text().strip()
q,t = (p/'cpu.max').read_text().split()
if m == 'max' or int(m) > int(sys.argv[1]) or s != '0' or q == 'max' or int(q) > 2*int(t):
    sys.exit('RESOURCE_GUARD_FAILED: ' + m + ' ' + s)
print('RESOURCE_GUARD_OK: memory.max=' + m + ' memory.swap.max=' + s + ' cpu.max=' + q + ' ' + t, flush=True)
os.execvp(sys.argv[2], sys.argv[2:])
"""

def classify(rc, log, name, kind):
    if 'RESOURCE_GUARD_OK:' not in log:
        return 'CAP_NOT_VERIFIED'
    if rc == 124:
        return 'TIMEOUT'
    if rc in (9, 137, -9):
        return 'KILLED_OR_OOM'
    if 'wellformedness checks failed' in log.lower() or 'quit-on-warning mode selected - aborting' in log:
        return 'MODEL_WARNING'
    if name is None:
        return 'PARSED' if rc == 0 else 'PARSE_FAILED'
    # The summary, not pretty-printed unfinished goals, is the evidence.
    summary = log.rsplit('summary of summaries:', 1)[-1] if 'summary of summaries:' in log else ''
    line = re.search(r'^\s*' + re.escape(name) + r' \(' + kind + r'\):\s*(.*)$', summary, re.M)
    if line and line.group(1).startswith('falsified'):
        return 'FALSIFIED'
    if rc == 0 and line and line.group(1).startswith('verified') and 'All wellformedness checks were successful.' in log:
        return 'VERIFIED'
    return 'FAILED_OR_INCOMPLETE'

def main():
    raw = MODEL.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    goals = re.findall(r'^lemma (\w+):\s*\n\s*(all-traces|exists-trace)\s*$', raw.decode(), re.M)
    if len(goals) != 15 or len({n for n,k in goals}) != 15:
        sys.exit('Unexpected model lemma list')
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', choices=[n for n,k in goals])
    ap.add_argument('--seconds', type=int, default=90, choices=range(30,301), metavar='30..300')
    args = ap.parse_args()
    for exe in ('tamarin-prover','maude','systemd-run','timeout'):
        if not shutil.which(exe):
            sys.exit('Missing ' + exe)
    selected = [(n,k) for n,k in goals if args.only is None or n == args.only]
    run = OUT / datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    run.mkdir(parents=True, exist_ok=False)
    (run/'model.spthy').write_bytes(raw)
    (run/'model.sha256').write_text(sha+'  model.spthy\n')
    model = run/'model.spthy'
    print(f'{len(selected)} selected; 4 GiB / CPUQuota 200% / 2 threads / {args.seconds}s per job; swap disabled', flush=True)
    print('Scope: conditional post-Noise ideal data-plane; cryptographic verification only, not replay-gated delivery or Go refinement.', flush=True)
    def job(name, kind):
        log = run / ((name or 'parse-only')+'.log')
        cmd = ['tamarin-prover',str(model),'--quit-on-warning']
        cmd += ['--parse-only'] if name is None else ['--prove='+name,'--derivcheck-timeout=60']
        cmd += ['+RTS','-N2','-RTS']
        guarded = [sys.executable,'-c',GUARD,str(4*1024**3),'timeout','--kill-after=5s',f'{args.seconds}s'] + cmd
        command = ['systemd-run','--user','--scope','--quiet','-p','MemoryMax=4G','-p','MemorySwapMax=0','-p','CPUQuota=200%']+guarded
        print('=== '+(name or 'parse-only')+' ===', flush=True)
        start = time.monotonic()
        with log.open('w') as f:
            rc = subprocess.run(command,stdout=f,stderr=subprocess.STDOUT).returncode
        elapsed = time.monotonic()-start
        # Read only the tail, even if a failed proof search produced a large log.
        with log.open('rb') as f:
            head = f.read(16384)
            f.seek(max(0,log.stat().st_size-262144))
            tail = f.read()
        text = (head+b'\n'+tail).decode(errors='replace')
        state = classify(rc,text,name,kind)
        with (run/'status.tsv').open('a') as f:
            f.write(f'{name or "parse-only"}\t{state}\t{rc}\t{elapsed:.2f}\t{sha}\t{log.name}\n')
            f.flush()
            os.fsync(f.fileno())
        print(f'{name or "parse-only"}: {state} ({elapsed:.2f}s)', flush=True)
        if state not in ('VERIFIED','PARSED'):
            print('Log:',log,flush=True)
            print(text[-2000:],flush=True)
        return state
    (run/'status.tsv').write_text('lemma\tstatus\texit\tseconds\tmodel_sha256\tlog\n')
    print('Evidence:',run/'status.tsv',flush=True)
    if job(None,None) != 'PARSED':
        return 1
    good = True
    for name, kind in selected:
        result = job(name,kind)
        if result != 'VERIFIED':
            good = False
        if result not in ('VERIFIED','TIMEOUT'):
            break
    if good and args.only is None:
        print('DATA_PLANE_CONTRACT: VERIFIED_CONDITIONAL (15 statements)', flush=True)
    return 0 if good else 1

if __name__ == '__main__':
    sys.exit(main())
