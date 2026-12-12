#!/usr/bin/env python3
"""Bounded proof of the remaining initial/resumed Noise output contracts."""
import argparse
import datetime as dt
import hashlib
import importlib.util
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
OUT = Path.home() / 'mbox-rc2-formal/results/logs/rc2-noise-outputs-v1'
GROUPS = {
    'initial': ('06_initial_output_contract.spthy', 9, 6),
    'resume': ('07_resumed_output_contract.spthy', 11, 9),
}
# Reuse the already exercised guard and summary classifier. No old proof
# runner is invoked, and none of its inputs or evidence is modified.
spec = importlib.util.spec_from_file_location('data_plane_runner', ROOT/'run-data-plane.py')
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)


def rule_text(src):
    src = re.sub(r'/\*.*?\*/', '', src, flags=re.S)
    prefix = re.split(r'^lemma\s+', src, maxsplit=1, flags=re.M)[0]
    result = {}
    for block in re.split(r'^rule\s+', prefix, flags=re.M)[1:]:
        name, body = block.split(':', 1)
        name = name.strip()
        if name in result:
            raise ValueError('Duplicate rule ' + name)
        result[name] = ' '.join(body.split())
    return result


def prepare(group):
    name, count, goal_count = GROUPS[group]
    raw = (ROOT/'models'/name).read_bytes()
    src = raw.decode()
    goals = re.findall(r'^lemma (\w+):\s*\n\s*(all-traces|exists-trace)\s*$', src, re.M)
    if len(goals) != goal_count or len({n for n,k in goals}) != goal_count:
        raise ValueError(f'{group}: unexpected goal list')
    new_rules = rule_text(src)
    if len(new_rules) != count or not src.rstrip().endswith('end'):
        raise ValueError(f'{group}: unexpected rules or missing end')
    # The initial theory has the same transition rules as the old one.
    # The resume theory preserves its selected rules and replaces the
    # initial handshake/Bind by a *new* explicit bound-root interface.
    old_name = '01_noise_export.spthy' if group == 'initial' else '03_resume_bridge.spthy'
    old = rule_text((ROOT/'models'/old_name).read_text())
    if group == 'initial':
        same = old == new_rules
    else:
        same = ('ImportBoundRoot' in new_rules and
                all(old.get(n) == b for n,b in new_rules.items() if n != 'ImportBoundRoot'))
    if not same:
        raise ValueError(f'{group}: source rules differ from local {old_name}; inspect before proving')
    if re.search(r'^\s*(?:restriction|axiom)\b|^lemma[^\n]*\[(?:reuse|sources)\]', src, re.M):
        raise ValueError(f'{group}: unexpected restriction/assumed source or reuse')
    print(f'{group}: SOURCE_RULES_OK ({count} rules; {goal_count} new goals)', flush=True)
    return raw, goals


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--group', choices=['all', *GROUPS], default='all')
    ap.add_argument('--only', help='Exact lemma name; run just this goal')
    ap.add_argument('--seconds', type=int, default=120, choices=range(30,301), metavar='30..300')
    ap.add_argument('--check', action='store_true', help='Static checks only')
    args = ap.parse_args()
    groups = list(GROUPS) if args.group == 'all' else [args.group]
    prepared = {g:prepare(g) for g in groups}
    selected = {g:[(n,k) for n,k in prepared[g][1] if args.only is None or n == args.only] for g in groups}
    selected = {g:goals for g,goals in selected.items() if goals}
    if not selected:
        raise ValueError('No matching lemma')
    print(f'{sum(map(len,selected.values()))} selected; 4 GiB / CPUQuota 200% / 2 RTS capabilities / {args.seconds}s per job; swap disabled',flush=True)
    print('Scope: actual symbolic DH/KDF; resumed proof conditional on BoundRootInterface. No split-key/ephemeral/final-CK disclosure in these handshake theories.',flush=True)
    if args.check:
        return 0
    for exe in ('tamarin-prover','maude','systemd-run','timeout'):
        if not shutil.which(exe):
            raise ValueError('Missing '+exe)
    run = OUT/dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    run.mkdir(parents=True,exist_ok=False)
    status = run/'status.tsv'
    status.write_text('group\tlemma\tstatus\texit\tseconds\tmodel_sha256\tlog\n')
    print('Evidence:',status,flush=True)
    good = True
    for group,goals in selected.items():
        raw = prepared[group][0]
        model = run/(group+'.spthy')
        model.write_bytes(raw)
        sha = hashlib.sha256(raw).hexdigest()
        (run/(group+'.sha256')).write_text(sha+'  '+model.name+'\n')
        def job(name,kind):
            log=run/(group+'-'+(name or 'parse-only')+'.log')
            cmd=['tamarin-prover',str(model),'--quit-on-warning']
            cmd += ['--parse-only'] if name is None else ['--prove='+name,'--derivcheck-timeout=60']
            cmd += ['+RTS','-N2','-RTS']
            cmd=['systemd-run','--user','--scope','--quiet','-p','MemoryMax=4G','-p','MemorySwapMax=0','-p','CPUQuota=200%',
                 sys.executable,'-c',prior.GUARD,str(4*1024**3),'timeout','--kill-after=5s',f'{args.seconds}s']+cmd
            label=group+'/'+(name or 'parse-only')
            print('=== '+label+' ===',flush=True)
            start=time.monotonic()
            with log.open('w') as f:
                rc=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT).returncode
            elapsed=time.monotonic()-start
            # Bound memory used by the log classifier too.
            with log.open('rb') as f:
                head=f.read(16384)
                f.seek(max(0,log.stat().st_size-262144))
                tail=f.read()
            text=(head+b'\n'+tail).decode(errors='replace')
            state=prior.classify(rc,text,name,kind)
            with status.open('a') as f:
                f.write(f'{group}\t{name or "parse-only"}\t{state}\t{rc}\t{elapsed:.2f}\t{sha}\t{log.name}\n')
                f.flush(); os.fsync(f.fileno())
            print(f'{label}: {state} ({elapsed:.2f}s)',flush=True)
            if state not in ('VERIFIED','PARSED'):
                print('Log:',log,flush=True)
                print(text[-2200:],flush=True)
            return state
        if job(None,None) != 'PARSED':
            return 1
        for name,kind in goals:
            state=job(name,kind)
            if state!='VERIFIED':
                good=False
            if state not in ('VERIFIED','TIMEOUT'):
                # No further heavy job after a model, resource, or proof failure.
                return 1
    if good and args.group=='all' and args.only is None:
        print('NOISE_OUTPUT_CONTRACTS: VERIFIED (6 initial + 9 resumed; resumed conditional on bound root)',flush=True)
    elif good:
        print('SELECTED_NOISE_OUTPUT_GOALS: VERIFIED',flush=True)
    else:
        print('NOISE_OUTPUT_CONTRACTS: INCOMPLETE (see exact status.tsv; do not increase resource caps)',flush=True)
    return 0 if good else 1


if __name__=='__main__':
    try:
        sys.exit(main())
    except (OSError,ValueError) as e:
        sys.exit(str(e))
