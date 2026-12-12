#!/usr/bin/env python3
"""Check fixed-width UDP replay-window projection against the verified set model."""
import argparse
import csv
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
LOGS = Path.home() / 'mbox-rc2-formal/results/logs'
DEPNAME = 'RC2RecordInvariants'
NEWNAME = 'RC2UDPBitmap'
COUNT = 22
spec = importlib.util.spec_from_file_location('mesh_foundation_runner', ROOT/'run-mesh-foundation.py')
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def find_evidence(dep):
    names = prior.names_for(DEPNAME, dep)
    for status in sorted((LOGS/'rc2-mesh-foundation-v1').glob('*/status.tsv'), reverse=True):
        run = status.parent
        try:
            with status.open() as f:
                rows = {r['module']:r for r in csv.DictReader(f, delimiter='\t')}
            row = rows[DEPNAME]
            # Require the successful full foundation run, not the failed earlier run.
            if rows['RC2Mesh']['status'] != 'VERIFIED_ABSTRACT' or rows['RC2Mesh']['exit'] != '0':
                continue
            if (row['status'] == 'VERIFIED_ABSTRACT' and row['exit'] == '0' and
                row['input_sha256'] == digest(dep) == digest(run/(DEPNAME+'.lean')) and
                prior.reports_ok((run/(DEPNAME+'.log')).read_text(), names)):
                return run
        except (OSError, KeyError, ValueError):
            continue
    raise ValueError('No matching complete mesh-foundation evidence for current record module')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()
    dep, new = (ROOT/'lean'/(n+'.lean') for n in (DEPNAME,NEWNAME))
    text = new.read_text()
    goals = re.findall(r'^theorem (\w+)\b', text, re.M)
    names = re.findall(r'^#print axioms ([\w.]+)\s*$', text, re.M)
    require(len(goals) == COUNT and len(set(goals)) == COUNT and
            names == ['MBoxRC2UDPBitmap.'+n for n in goals], 'Unexpected goal list')
    require(not re.search(r'\b(?:sorry|admit|axiom)\b', '\n'.join(l for l in text.splitlines() if not l.startswith('#print'))), 'Forbidden placeholder or axiom')
    evidence = find_evidence(dep)
    print('MESH_FOUNDATION_EVIDENCE_OK:', evidence, flush=True)
    print(f'{COUNT} new goals; existing record module unchanged', flush=True)
    if args.check:
        return 0
    os.environ['PATH'] = str(Path.home()/'.elan/bin') + ':' + os.environ.get('PATH','')
    for exe in ('lean','systemd-run','timeout'):
        require(shutil.which(exe), 'Missing '+exe)
    out = LOGS/'rc2-udp-bitmap-v1'/dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    out.mkdir(parents=True, exist_ok=False)
    for p in (dep,new):
        shutil.copyfile(p,out/p.name)
    (out/'inputs.sha256').write_text(''.join(f'{digest(p)}  {p.name}\n' for p in (out/dep.name,out/new.name)))
    ev_files = [evidence/'status.tsv', evidence/dep.name, evidence/(DEPNAME+'.log')]
    (out/'previous-evidence.sha256').write_text(''.join(f'{digest(p)}  {p}\n' for p in ev_files))
    (out/'lean-version.txt').write_text(subprocess.check_output(['lean','--version'],text=True))
    status = out/'status.tsv'
    status.write_text('module\tstatus\texit\tseconds\tinput_sha256\tlog\n')
    print('Evidence:',status,flush=True)
    base = ['systemd-run','--user','--scope','--quiet','-p','MemoryMax=4G','-p','MemorySwapMax=0','-p','CPUQuota=200%',sys.executable,'-c',prior.GUARD,'timeout','--kill-after=5s','180s']
    env = dict(os.environ,LEAN_PATH=str(out))
    for module, reports in ((DEPNAME,prior.names_for(DEPNAME,dep)),(NEWNAME,names)):
        p = out/(module+'.lean')
        log = out/(module+'.log')
        start = time.monotonic()
        with log.open('w') as f:
            rc = subprocess.run(base+['lean','-o',module+'.olean',p.name],cwd=out,env=env,stdout=f,stderr=subprocess.STDOUT).returncode
        content = log.read_text(errors='replace')
        ok = rc == 0 and 'RESOURCE_GUARD_OK:' in content and prior.reports_ok(content,reports) and (out/(module+'.olean')).is_file()
        state = ('VERIFIED_DEPENDENCY' if module==DEPNAME else 'VERIFIED_BITMAP_PROJECTION') if ok else 'FAILED_OR_INCOMPLETE'
        with status.open('a') as f:
            f.write(f'{module}\t{state}\t{rc}\t{time.monotonic()-start:.2f}\t{digest(p)}\t{log.name}\n')
            f.flush(); os.fsync(f.fileno())
        print(f'{module}: {state}',flush=True)
        if not ok:
            print('Log:',log,flush=True)
            print(content[-12000:],flush=True)
            return 1
    print('UDP_BITMAP_PROJECTION: VERIFIED (22 statements)',flush=True)
    print('Fixed-width mathematical algorithm only; AEAD, concurrency, and Go-to-model refinement remain open.',flush=True)
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.CalledProcessError) as e:
        sys.exit(str(e))
