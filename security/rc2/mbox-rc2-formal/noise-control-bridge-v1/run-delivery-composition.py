#!/usr/bin/env python3
"""Prove labelled delivery projections, origin composition, and epoch ownership."""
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
DEPS = ('RC2RecordInvariants', 'RC2UDPBitmap')
NEW = 'RC2DeliveryComposition'
MODEL = ROOT / 'models/05_data_plane_contract.spthy'
MODEL_SHA = '8bd4f40d071b9a4334545d3aca1209d26830bb5453fe97ac6048978ddfccbd87'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def rows(path, key):
    with path.open() as f:
        rr = list(csv.DictReader(f, delimiter='\t'))
    result = {r[key]: r for r in rr}
    require(len(rr) == len(result), 'Duplicate evidence row: ' + str(path))
    return result


def read_log(path):
    with path.open('rb') as f:
        head = f.read(16384)
        f.seek(max(0, path.stat().st_size - 262144))
        tail = f.read()
    return (head + b'\n' + tail).decode(errors='replace')


def reports(path):
    return re.findall(r'^#print axioms ([\w.]+)\s*$', path.read_text(), re.M)


def find_bitmap(prior, names):
    for status in sorted((LOGS/'rc2-udp-bitmap-v1').glob('*/status.tsv'), reverse=True):
        run = status.parent
        try:
            rr = rows(status, 'module')
            for module, expected in zip(DEPS, ('VERIFIED_DEPENDENCY', 'VERIFIED_BITMAP_PROJECTION')):
                row = rr[module]
                local = ROOT/'lean'/(module+'.lean')
                saved = run/local.name
                log = run/(module+'.log')
                require(row['status'] == expected and row['exit'] == '0', 'Incomplete bitmap run')
                require(row['input_sha256'] == digest(local) == digest(saved), 'Bitmap source mismatch')
                require(prior.reports_ok(log.read_text(), names[module]), 'Missing bitmap proof reports')
            return run
        except (OSError, KeyError, ValueError):
            continue
    raise ValueError('No matching verified record/bitmap evidence; do not infer a proof from a status label alone.')


def find_crypto(data):
    require(digest(MODEL) == MODEL_SHA, 'Data-plane theory differs from verified SHA256')
    goals = re.findall(r'^lemma (\w+):\s*\n\s*(all-traces|exists-trace)\s*$', MODEL.read_text(), re.M)
    require(len(goals) == 15 and len(set(n for n, _ in goals)) == 15, 'Unexpected data-plane lemma list')
    for status in sorted((LOGS/'rc2-data-plane-v1').glob('*/status.tsv'), reverse=True):
        run = status.parent
        try:
            rr = rows(status, 'lemma')
            require(digest(run/'model.spthy') == MODEL_SHA, 'Data-plane evidence model mismatch')
            for name, kind in [(None,None)] + goals:
                stem = name or 'parse-only'
                row = rr[stem]
                want = 'PARSED' if name is None else 'VERIFIED'
                require(row['status'] == want and row['exit'] == '0' and row['model_sha256'] == MODEL_SHA,
                        'Incomplete or mismatched crypto evidence: ' + stem)
                require(data.classify(0, read_log(run/(stem+'.log')), name, kind) == want,
                        'Crypto prover summary mismatch: ' + stem)
            return run, [n for n, _ in goals]
        except (OSError, KeyError, ValueError):
            continue
    raise ValueError('No matching complete data-plane evidence')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--check', action='store_true', help='Check inputs and previous evidence only')
    args = ap.parse_args()
    bitmap = load('bitmap_runner', ROOT/'run-udp-bitmap.py')
    data = load('data_runner', ROOT/'run-data-plane.py')
    prior = bitmap.prior
    paths = {m:ROOT/'lean'/(m+'.lean') for m in DEPS+(NEW,)}
    names = {m:reports(p) for m,p in paths.items()}
    for module, count in zip(DEPS+(NEW,), (35,22,29)):
        require(len(names[module]) == count and len(set(names[module])) == count, 'Proof count mismatch: '+module)
    text = paths[NEW].read_text()
    namespace = None
    goals = []
    for line in text.splitlines():
        if line.startswith('namespace '): namespace = line.split()[1]
        if line.startswith('theorem '): goals.append(namespace+'.'+line.split()[1])
    require(goals == names[NEW], 'Missing/misordered theorem report')
    require(not re.search(r'\b(?:sorry|admit|axiom)\b', '\n'.join(l for l in text.splitlines() if not l.startswith('#print'))), 'Forbidden placeholder or axiom')
    bitmap_run = find_bitmap(prior,names)
    crypto_run, crypto_goals = find_crypto(data)
    print('BITMAP_EVIDENCE_OK:',bitmap_run,flush=True)
    print('DATA_PLANE_EVIDENCE_OK:',crypto_run,flush=True)
    print('29 new goals. Conditional symbolic origin plus receiver projection; no automatic Tamarin-to-Lean trace conversion.',flush=True)
    if args.check:
        return 0
    os.environ['PATH'] = str(Path.home()/'.elan/bin')+':'+os.environ.get('PATH','')
    for exe in ('lean','systemd-run','timeout'):
        require(shutil.which(exe), 'Missing '+exe)
    out = LOGS/'rc2-delivery-composition-v1'/dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    out.mkdir(parents=True,exist_ok=False)
    for p in paths.values():
        shutil.copyfile(p,out/p.name)
    (out/'inputs.sha256').write_text(''.join(f'{digest(out/p.name)}  {p.name}\n' for p in paths.values()))
    prev = [bitmap_run/'status.tsv']
    for m in DEPS:
        prev.extend([bitmap_run/(m+'.lean'),bitmap_run/(m+'.log')])
    prev.extend([crypto_run/'status.tsv',crypto_run/'model.spthy',crypto_run/'parse-only.log'])
    prev.extend(crypto_run/(n+'.log') for n in crypto_goals)
    (out/'previous-evidence.sha256').write_text(''.join(f'{digest(p)}  {p}\n' for p in prev))
    (out/'lean-version.txt').write_text(subprocess.check_output(['lean','--version'],text=True))
    status = out/'status.tsv'
    status.write_text('module\tstatus\texit\tseconds\tinput_sha256\tlog\n')
    print('Evidence:',status,flush=True)
    base = ['systemd-run','--user','--scope','--quiet','-p','MemoryMax=4G','-p','MemorySwapMax=0','-p','CPUQuota=200%',sys.executable,'-c',prior.GUARD,'timeout','--kill-after=5s','180s']
    env = dict(os.environ,LEAN_PATH=str(out))
    for module in DEPS+(NEW,):
        p = out/(module+'.lean')
        log = out/(module+'.log')
        start = time.monotonic()
        with log.open('w') as f:
            rc = subprocess.run(base+['lean','-o',module+'.olean',p.name],cwd=out,env=env,stdout=f,stderr=subprocess.STDOUT).returncode
        content = log.read_text(errors='replace')
        ok = rc == 0 and 'RESOURCE_GUARD_OK:' in content and prior.reports_ok(content,names[module]) and (out/(module+'.olean')).is_file()
        state = ('VERIFIED_DEPENDENCY' if module in DEPS else 'VERIFIED_CONDITIONAL') if ok else 'FAILED_OR_INCOMPLETE'
        with status.open('a') as f:
            f.write(f'{module}\t{state}\t{rc}\t{time.monotonic()-start:.2f}\t{digest(p)}\t{log.name}\n')
            f.flush(); os.fsync(f.fileno())
        print(f'{module}: {state}',flush=True)
        if not ok:
            print('Log:',log,flush=True)
            print(content[-16000:],flush=True)
            return 1
    print('DELIVERY_COMPOSITION: VERIFIED_CONDITIONAL (29 statements)',flush=True)
    print('Crypto events, complete bundle assembly, and usable epoch ownership still require concrete trace correspondence. No Noise/Go/computational refinement claim.',flush=True)
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.CalledProcessError) as e:
        sys.exit(str(e))
