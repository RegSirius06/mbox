#!/usr/bin/env python3
"""Compile frozen RC2 dependencies and new abstract graph/record theorems."""
import argparse
import csv
import datetime as dt
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
LOGS = Path.home() / 'mbox-rc2-formal/results/logs'
DEPS = {
    'RC2Registry': '4bac1bff35e831ab8a8e1885824187dedd9d70050a210f32cc32844581af0553',
    'RC2ResumeChain': '7eb6bb187bfcc6c51377849be42588034df7eb3620a7fb897f448ec690845587',
    'RC2Composition': 'eaf41123691505720613ad4d5718b49cd351ad855f64c5323f847840bc0aaa0e',
}
NEW = {'RC2Trace': 10, 'RC2RecordInvariants': 35, 'RC2Mesh': 30}
AXIOMS = {'propext', 'Quot.sound', 'Classical.choice'}
GUARD = '''import os,pathlib,sys
rel=next(x.split(':',2)[2] for x in pathlib.Path('/proc/self/cgroup').read_text().splitlines() if x.startswith('0::'))
p=pathlib.Path('/sys/fs/cgroup')/rel.lstrip('/')
m=(p/'memory.max').read_text().strip(); s=(p/'memory.swap.max').read_text().strip()
q,t=(p/'cpu.max').read_text().split()
if m=='max' or int(m)>4*1024**3 or s!='0' or q=='max' or int(q)>2*int(t):
    sys.exit('RESOURCE_GUARD_FAILED')
print('RESOURCE_GUARD_OK:',m,s,q,t,flush=True)
os.execvp(sys.argv[1],sys.argv[1:])
'''


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def names_for(module, p):
    names = re.findall(r'^#print axioms ([\w.]+)\s*$', p.read_text(), re.M)
    if module == 'RC2Registry':
        names = ['MBoxRC2Registry.' + n for n in names]
    count = NEW.get(module, {'RC2Registry': 29, 'RC2ResumeChain': 1, 'RC2Composition': 8}.get(module))
    require(len(names) == count and len(set(names)) == count, 'Unexpected axiom report list: ' + module)
    return names


def reports_ok(text, names):
    reports = {}
    for m in re.finditer(r"^'([^']+)' (?:does not depend on any axioms|depends on axioms: \[(.*?)\])\s*$", text, re.M):
        reports[m[1]] = {a.strip() for a in (m[2] or '').split(',') if a.strip()}
    return ('sorryAx' not in text and 'declaration uses' not in text and
            all(n in reports and reports[n] <= AXIOMS for n in names))


def static():
    for m, sha in DEPS.items():
        p = ROOT/'lean'/(m+'.lean')
        require(p.is_file() and digest(p) == sha, 'Frozen dependency differs: '+str(p))
        names_for(m, p)
    for m, count in NEW.items():
        p = ROOT/'lean'/(m+'.lean')
        names = names_for(m, p)
        # Do not silently accept omitted theorem reports, or admitted proofs.
        text = p.read_text()
        require(len(re.findall(r'^theorem\s+\w+', text, re.M)) == count, 'Theorem count mismatch: '+m)
        require(not re.search(r'\b(?:sorry|admit|axiom)\b', '\n'.join(l for l in text.splitlines() if not l.startswith('--') and not l.startswith('#print'))), 'Forbidden placeholder/axiom: '+m)
        print(f'{m}: {len(names)} goals listed')
    print('STATIC_INPUTS_OK: 75 new goals; 3 frozen dependency files', flush=True)


def prior():
    # The previously successful runner checks the actual Tamarin summaries,
    # hashes and registry/chain proofs. It does NOT run a prover with --check.
    subprocess.run([sys.executable, str(ROOT/'run-rc2-composition.py'), '--check'], cwd=ROOT, check=True)
    for status in sorted((LOGS/'rc2-composition-v1').glob('*/status.tsv'), reverse=True):
        run = status.parent
        try:
            with status.open() as f:
                rows = {r['job']:r for r in csv.DictReader(f, delimiter='\t')}
            ok = True
            for module, sha in DEPS.items():
                row = rows[module]
                p = run/(module+'.lean')
                log = run/(module+'.log')
                expected = 'DERIVED_LOGIC' if module == 'RC2Composition' else 'VERIFIED_DEPENDENCY'
                ok &= (row['status'] == expected and row['exit']=='0' and row['input_sha256']==sha and
                       digest(p)==sha and reports_ok(log.read_text(), names_for(module,p)))
            if ok:
                print('SCOPED_COMPOSITION_EVIDENCE_OK:',run,flush=True)
                return run
        except (OSError,ValueError,KeyError):
            pass
    raise ValueError('No complete matching RC2Composition evidence.')


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--check',action='store_true',help='check inputs and previous evidence only')
    args=ap.parse_args()
    static()
    previous=prior()
    if args.check:
        return 0
    os.environ['PATH']=str(Path.home()/'.elan/bin')+':'+os.environ.get('PATH','')
    for exe in ('lean','systemd-run','timeout'):
        require(shutil.which(exe), 'Missing '+exe)
    out=LOGS/'rc2-mesh-foundation-v1'/dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    out.mkdir(parents=True,exist_ok=False)
    modules=('RC2Trace','RC2RecordInvariants','RC2Registry','RC2ResumeChain','RC2Composition','RC2Mesh')
    for module in modules:
        shutil.copyfile(ROOT/'lean'/(module+'.lean'),out/(module+'.lean'))
    (out/'inputs.sha256').write_text(''.join(f'{digest(p)}  {p.name}\n' for p in sorted(out.glob('*.lean'))))
    (out/'previous-evidence.sha256').write_text(''.join(f'{digest(p)}  {p}\n' for p in sorted(previous.iterdir()) if p.is_file()))
    (out/'lean-version.txt').write_text(subprocess.check_output(['lean','--version'],text=True))
    status=out/'status.tsv'
    status.write_text('module\tstatus\texit\tseconds\tinput_sha256\tlog\n')
    print('Evidence:',status,flush=True)
    print('4 GiB / CPUQuota 200% / swap disabled / sequential / Lean only',flush=True)
    base=['systemd-run','--user','--scope','--quiet','-p','MemoryMax=4G','-p','MemorySwapMax=0','-p','CPUQuota=200%',sys.executable,'-c',GUARD,'timeout','--kill-after=5s','180s']
    env=dict(os.environ,LEAN_PATH=str(out))
    def run_job(name,cmd,sha,names=None):
        log=out/(name+'.log')
        start=time.monotonic()
        with log.open('w') as f:
            rc=subprocess.run(base+cmd,cwd=out,env=env,stdout=f,stderr=subprocess.STDOUT).returncode
        text=log.read_text(errors='replace')
        ok=rc==0 and 'RESOURCE_GUARD_OK:' in text
        if names is not None:
            ok=ok and reports_ok(text,names) and (out/(name+'.olean')).is_file()
        state=('VERIFIED_DEPENDENCY' if name in DEPS else 'VERIFIED_ABSTRACT') if ok else 'FAILED_OR_INCOMPLETE'
        if names is None and ok:
            state='FINITE_SANITY_PASS'
        with status.open('a') as f:
            f.write(f'{name}\t{state}\t{rc}\t{time.monotonic()-start:.2f}\t{sha}\t{log.name}\n')
            f.flush(); os.fsync(f.fileno())
        print(f'{name}: {state}',flush=True)
        if not ok:
            print('Log:',log,flush=True)
            print(text[-6000:],flush=True)
        return ok
    sanity=ROOT/'check-mesh-foundation.py'
    shutil.copyfile(sanity,out/sanity.name)
    if not run_job('finite-sanity',[sys.executable,sanity.name],digest(sanity)):
        return 1
    for module in modules:
        p=out/(module+'.lean')
        if not run_job(module,['lean','-o',module+'.olean',p.name],digest(p),names_for(module,p)):
            return 1
    print('MESH_FOUNDATION: VERIFIED_ABSTRACT (75 new statements)',flush=True)
    print('Only abstract/conditional theorems; no deployed mesh, Go refinement, or computational reduction.',flush=True)
    return 0


if __name__=='__main__':
    try:
        sys.exit(main())
    except (ValueError,OSError,subprocess.CalledProcessError) as e:
        sys.exit(str(e))
