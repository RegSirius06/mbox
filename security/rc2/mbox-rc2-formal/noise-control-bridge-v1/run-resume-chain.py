#!/usr/bin/env python3
"""Four new obligations, then a Lean consequence; no changes to old models."""
import argparse
import csv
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
LAB = Path.home() / 'mbox-rc2-formal'
PREV = LAB / 'results/logs/rc2-resume-activation-v1'
OUT = LAB / 'results/logs/rc2-resume-chain-v1'
BASE = ROOT / 'models/03_resume_activation_contract.spthy'
MODEL = ROOT / 'models/04_resume_chain_final.spthy'
LEAN = ROOT / 'lean/RC2ResumeChain.lean'
BASE_SHA = 'e17346cda42d67773d6e93d5fc11ec88f5a427373e88f5485446f5354c3e991a'
OLD = ('resume_origin_or_root_reveal', 'activation_has_bound_root_and_authorization',
       'activation_frame_origin_or_up_reveal', 'activation_http_origin_or_control_reveal',
       'frame_open_requires_matching_client_completion')
NEW = ('resume_issued_after_matching_bind_or_reveal', 'resume_completion_has_candidate',
       'candidate_sid_agreement', 'activation_emits_authenticated_up')
WITNESSES = ('honest_activation_reachable', 'repeated_resume_registration_reachable')
TOOLS = Path.home() / 'mbox-security-lab/tools'
os.environ['PATH'] = f'{TOOLS}/maude-3.5.1:{TOOLS}/bin:{Path.home()}/.elan/bin:' + os.environ.get('PATH', '')

GUARD = '''
import os, pathlib, sys
rel = next(x.split(':', 2)[2] for x in pathlib.Path('/proc/self/cgroup').read_text().splitlines() if x.startswith('0::'))
p = pathlib.Path('/sys/fs/cgroup') / rel.lstrip('/')
m = (p/'memory.max').read_text().strip()
s = (p/'memory.swap.max').read_text().strip()
quota, period = (p/'cpu.max').read_text().split()
if m == 'max' or int(m) > 4*1024**3 or s != '0' or quota == 'max' or int(quota) > 2*int(period):
    sys.exit('RESOURCE_GUARD_FAILED: '+m+' '+s+' '+quota+' '+period)
print('RESOURCE_GUARD_OK: memory.max='+m+' memory.swap.max='+s+' cpu.max='+quota+' '+period, flush=True)
os.execvp(sys.argv[1], sys.argv[1:])
'''

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def check_rules(base, model):
    if sha(base) != BASE_SHA:
        raise ValueError('Original model is not the previously verified snapshot')
    a = base.split(b'\nlemma resume_origin_or_root_reveal:', 1)[0].rstrip()
    b = model.split(b'\n/* Same transition system as 03_resume_activation_contract.spthy.', 1)[0].rstrip()
    if a != b or a.count(b'\nrule ') != 14:
        raise ValueError('The 14-rule transition system has changed')
    goals = re.findall(rb'^lemma (\w+):', model, re.M)
    if tuple(x.decode() for x in goals) != NEW:
        raise ValueError('Unexpected new lemma list')
    if re.search(rb'^\s*restriction\b|\[(?:reuse|sources)\]', model, re.M):
        raise ValueError('Unexpected trace restriction or lemma reuse')


def tail(path, count=262144):
    with path.open('rb') as f:
        f.seek(max(0, path.stat().st_size-count))
        return f.read().decode(errors='replace')

def summary_verified(log, name, kind='all-traces'):
    if 'summary of summaries:' not in log:
        return False
    summary = log.rsplit('summary of summaries:', 1)[1]
    return bool('All wellformedness checks were successful.' in log and re.search(
        r'^\s*'+re.escape(name)+r' \('+kind+r'\): verified(?:\s|$)', summary, re.M))


def previous_evidence(base):
    needed = {x:'all-traces' for x in OLD}
    needed.update({x:'exists-trace' for x in WITNESSES})
    for status in sorted(PREV.glob('*/status.tsv'), reverse=True):
        run = status.parent
        if not (run/'model.spthy').is_file() or (run/'model.spthy').read_bytes() != base:
            continue
        with status.open() as f:
            rows = {r['lemma']:r for r in csv.DictReader(f, delimiter='\t')}
        ok = True
        for name, kind in needed.items():
            r = rows.get(name, {})
            path = run / (name+'.log')
            if (r.get('status') != 'VERIFIED' or r.get('exit') != '0' or
                r.get('model_sha256') != BASE_SHA or not path.is_file() or
                not summary_verified(tail(path), name, kind)):
                ok = False
                break
        if ok:
            return run
    raise ValueError('No matching earlier run with all required VERIFIED results and witnesses')


def classify(rc, log, name):
    if 'RESOURCE_GUARD_OK:' not in log:
        return 'CAP_NOT_VERIFIED'
    if rc == 124:
        return 'TIMEOUT'
    if rc in (9, 137, -9):
        return 'KILLED_OR_OOM'
    if 'wellformedness checks failed' in log.lower() or 'quit-on-warning mode selected - aborting' in log:
        return 'MODEL_WARNING'
    if name == 'parse-only':
        return 'PARSED' if rc == 0 else 'PARSE_FAILED'
    if name == 'lean-composition':
        pattern = r"^'MBoxRC2ResumeChain\.honest_activation_exact_chain' (?:does not depend on any axioms|depends on axioms: \[(.*?)\])\s*$"
        match = re.search(pattern, log, re.M)
        allowed = {'propext','Quot.sound','Classical.choice'}
        axioms = set(x.strip() for x in (match.group(1) or '').split(',') if x.strip()) if match else set()
        if rc == 0 and match and axioms <= allowed and 'sorryAx' not in log and 'declaration uses' not in log:
            return 'DERIVED_LOGIC'
        return 'LEAN_FAILED'
    summary = log.rsplit('summary of summaries:',1)[-1] if 'summary of summaries:' in log else ''
    if re.search(r'^\s*'+re.escape(name)+r' \(all-traces\): falsified', summary, re.M):
        return 'FALSIFIED'
    if rc == 0 and summary_verified(log, name):
        return 'VERIFIED'
    return 'FAILED_OR_INCOMPLETE'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true', help='check files and prior evidence only')
    ap.add_argument('--seconds', type=int, default=90, choices=range(30,301), metavar='30..300')
    args = ap.parse_args()
    base, model, lean = BASE.read_bytes(), MODEL.read_bytes(), LEAN.read_bytes()
    check_rules(base, model)
    previous = previous_evidence(base)
    print('SAME_RULES_OK: 14 rules, 4 new goals', flush=True)
    print('PREVIOUS_EVIDENCE_OK:', previous, flush=True)
    print('Previous model SHA256:', BASE_SHA, flush=True)
    if args.check:
        return 0
    for exe in ('systemd-run','timeout','tamarin-prover','maude','lean'):
        if not shutil.which(exe):
            sys.exit('Missing '+exe)
    run = OUT / datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    run.mkdir(parents=True, exist_ok=False)
    (run/'model.spthy').write_bytes(model)
    (run/'RC2ResumeChain.lean').write_bytes(lean)
    (run/'previous-evidence.txt').write_text(str(previous)+'\n')
    (run/'model.sha256').write_text(sha(model)+'  model.spthy\n')
    (run/'lean.sha256').write_text(sha(lean)+'  RC2ResumeChain.lean\n')
    # Record hashes of previously checked evidence, not just status labels.
    (run/'previous-evidence.sha256').write_text(''.join(
        sha(p.read_bytes())+'  '+str(p)+'\n' for p in
        [previous/'model.spthy', previous/'status.tsv'] + [previous/(n+'.log') for n in OLD+WITNESSES]))
    with (run/'status.tsv').open('w') as f:
        f.write('lemma\tstatus\texit\tseconds\tinput_sha256\tlog\n')
    print('Evidence:', run/'status.tsv', flush=True)
    print('4 GiB / CPUQuota 200% / 2 RTS capabilities / swap disabled; sequential', flush=True)
    print('Scope: SAME symbolic post-handshake model, conditional key interface.', flush=True)
    def job(name, cmd, input_sha, seconds):
        print('=== '+name+' ===', flush=True)
        log = run/(name+'.log')
        guarded = [sys.executable,'-c',GUARD,'timeout','--kill-after=5s',f'{seconds}s'] + cmd
        command = ['systemd-run','--user','--scope','--quiet','-p','MemoryMax=4G',
                   '-p','MemorySwapMax=0','-p','CPUQuota=200%'] + guarded
        start = time.monotonic()
        with log.open('w') as f:
            rc = subprocess.run(command,stdout=f,stderr=subprocess.STDOUT).returncode
        with log.open('rb') as f:
            head = f.read(16384).decode(errors='replace')
        text = head+'\n'+tail(log)
        state = classify(rc, text, name)
        elapsed = time.monotonic()-start
        with (run/'status.tsv').open('a') as f:
            f.write(f'{name}\t{state}\t{rc}\t{elapsed:.2f}\t{input_sha}\t{log.name}\n')
            f.flush()
            os.fsync(f.fileno())
        print(f'{name}: {state} ({elapsed:.2f}s)', flush=True)
        if state not in ('VERIFIED','PARSED','DERIVED_LOGIC'):
            print('Log:',log,flush=True)
            print(text[-2000:],flush=True)
        return state
    cmd = ['tamarin-prover',str(run/'model.spthy'),'--quit-on-warning']
    rts = ['+RTS','-N2','-RTS']
    if job('parse-only',cmd+['--parse-only']+rts,sha(model),args.seconds) != 'PARSED':
        return 1
    for name in NEW:
        if job(name,cmd+['--prove='+name,'--derivcheck-timeout=60']+rts,sha(model),args.seconds) != 'VERIFIED':
            print('COMPOSITION BLOCKED: an additional premise is not verified.',flush=True)
            return 1
    if job('lean-composition',['lean',str(run/'RC2ResumeChain.lean')],sha(lean),90) != 'DERIVED_LOGIC':
        return 1
    print('CONDITIONAL_EXACT_RESUME_CHAIN: DERIVED_LOGIC',flush=True)
    print('No executable RC2 refinement theorem or computational reduction is claimed.',flush=True)
    return 0

if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError) as exc:
        sys.exit(str(exc))
