#!/usr/bin/env python3
"""Check frozen inputs and prior logs, then build only Lean proof modules."""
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
LOGS = Path.home() / 'mbox-rc2-formal/results/logs'
BASE_SHA = 'e17346cda42d67773d6e93d5fc11ec88f5a427373e88f5485446f5354c3e991a'
CHAIN_SHA = '513fed34e69e78d46439096e3677520b8b945243723e5c6f5553f63e1a0a6e67'
CHAIN_LEAN_SHA = '7eb6bb187bfcc6c51377849be42588034df7eb3620a7fb897f448ec690845587'
REGISTRY_SHA = '4bac1bff35e831ab8a8e1885824187dedd9d70050a210f32cc32844581af0553'
OLD = ('resume_origin_or_root_reveal', 'activation_has_bound_root_and_authorization',
       'activation_frame_origin_or_up_reveal', 'activation_http_origin_or_control_reveal',
       'frame_open_requires_matching_client_completion', 'first_promotion_unique',
       'root_and_carrier_keys_separated', 'carrier_control_knowledge_requires_own_reveal',
       'carrier_up_knowledge_requires_own_reveal')
WITNESSES = ('honest_activation_reachable', 'repeated_resume_registration_reachable')
NEW = ('resume_issued_after_matching_bind_or_reveal', 'resume_completion_has_candidate',
       'candidate_sid_agreement', 'activation_emits_authenticated_up')
ALLOWED_AXIOMS = {'propext', 'Quot.sound', 'Classical.choice'}
os.environ['PATH'] = str(Path.home()/'.elan/bin') + ':' + os.environ.get('PATH', '')

GUARD = '''import os, pathlib, sys
rel = next(x.split(':',2)[2] for x in pathlib.Path('/proc/self/cgroup').read_text().splitlines() if x.startswith('0::'))
p = pathlib.Path('/sys/fs/cgroup') / rel.lstrip('/')
m = (p/'memory.max').read_text().strip()
s = (p/'memory.swap.max').read_text().strip()
q,t = (p/'cpu.max').read_text().split()
if m == 'max' or int(m) > 4*1024**3 or s != '0' or q == 'max' or int(q) > 2*int(t):
    sys.exit('RESOURCE_GUARD_FAILED')
print('RESOURCE_GUARD_OK:',m,s,q,t,flush=True)
os.execvp(sys.argv[1], sys.argv[1:])
'''


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def need(ok, message):
    if not ok:
        raise ValueError(message)


def matches(path, sha):
    return path.is_file() and digest(path) == sha


def rows(path, key):
    with path.open() as f:
        return {r[key]: r for r in csv.DictReader(f, delimiter='\t')}


def verified(log, name, kind):
    if not log.is_file():
        return False
    text = log.read_text(errors='replace')
    if 'summary of summaries:' not in text or 'All wellformedness checks were successful.' not in text:
        return False
    summary = text.rsplit('summary of summaries:', 1)[1]
    return bool(re.search(r'^\s*' + re.escape(name) + r' \(' + kind +
                          r'\): verified(?:\s|$)', summary, re.M))


def axiom_reports(log):
    reports = {}
    for match in re.finditer(r"^'([^']+)' (?:does not depend on any axioms|depends on axioms: \[(.*?)\])\s*$", log, re.M):
        reports[match[1]] = {x.strip() for x in (match[2] or '').split(',') if x.strip()}
    return reports


def lean_reports_ok(log, names):
    reports = axiom_reports(log)
    return ('sorryAx' not in log and 'declaration uses' not in log and
            all(n in reports and reports[n] <= ALLOWED_AXIOMS for n in names))


def find_run(folder, valid):
    for path in sorted((LOGS/folder).glob('*/status.tsv'), reverse=True):
        try:
            if valid(path.parent):
                return path.parent
        except (OSError, KeyError, ValueError):
            continue
    raise ValueError('No matching complete prior evidence in '+str(LOGS/folder))


def evidence():
    sources = {
        ROOT/'models/03_resume_activation_contract.spthy': BASE_SHA,
        ROOT/'models/04_resume_chain_final.spthy': CHAIN_SHA,
        ROOT/'lean/RC2ResumeChain.lean': CHAIN_LEAN_SHA,
        ROOT/'lean/RC2Registry.lean': REGISTRY_SHA,
    }
    for path, sha in sources.items():
        need(matches(path, sha), 'Frozen input differs: '+str(path))

    def old_ok(run):
        if not matches(run/'model.spthy', BASE_SHA):
            return False
        rs = rows(run/'status.tsv','lemma')
        for name in OLD+WITNESSES:
            r = rs.get(name,{})
            if (r.get('status')!='VERIFIED' or r.get('exit')!='0' or
                r.get('model_sha256')!=BASE_SHA or not verified(run/(name+'.log'),name,
                    'exists-trace' if name in WITNESSES else 'all-traces')):
                return False
        return True

    def chain_ok(run):
        if not matches(run/'model.spthy', CHAIN_SHA) or not matches(run/'RC2ResumeChain.lean',CHAIN_LEAN_SHA):
            return False
        rs = rows(run/'status.tsv','lemma')
        for name in NEW:
            r = rs.get(name,{})
            if (r.get('status')!='VERIFIED' or r.get('exit')!='0' or
                r.get('input_sha256')!=CHAIN_SHA or not verified(run/(name+'.log'),name,'all-traces')):
                return False
        r = rs.get('lean-composition',{})
        return (r.get('status')=='DERIVED_LOGIC' and r.get('exit')=='0' and
                r.get('input_sha256')==CHAIN_LEAN_SHA and
                lean_reports_ok((run/'lean-composition.log').read_text(),
                    ['MBoxRC2ResumeChain.honest_activation_exact_chain']))

    def registry_ok(run):
        if not matches(run/'RC2Registry.lean',REGISTRY_SHA):
            return False
        r = rows(run/'status.tsv','scope').get('LOCAL_REGISTRY',{})
        names = ['MBoxRC2Registry.'+n for n in re.findall(r'^#print axioms (\w+)\s*$',(run/'RC2Registry.lean').read_text(),re.M)]
        return (r.get('status')=='VERIFIED_LOCAL_REGISTRY' and r.get('exit')=='0' and
                r.get('checked')=='29' and r.get('total')=='29' and len(names)==29 and
                lean_reports_ok((run/'lean.log').read_text(),names))

    return (find_run('rc2-resume-activation-v1', old_ok),
            find_run('rc2-resume-chain-v1', chain_ok),
            find_run('rc2-registry-v1', registry_ok))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--check',action='store_true',help='check previous evidence only')
    args = ap.parse_args()
    old, chain, registry = evidence()
    print('PREVIOUS_EVIDENCE_OK:', old, chain, registry, sep='\n',flush=True)
    if args.check:
        return 0
    for exe in ('lean','systemd-run','timeout'):
        need(shutil.which(exe), 'Missing '+exe)
    out = LOGS/'rc2-composition-v1'/datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    out.mkdir(parents=True,exist_ok=False)
    print('Evidence:',out/'status.tsv',flush=True)
    print('4 GiB / CPUQuota 200% / no swap / sequential; Lean only.',flush=True)
    for name in ('RC2Registry','RC2ResumeChain','RC2Composition'):
        shutil.copyfile(ROOT/'lean'/(name+'.lean'), out/(name+'.lean'))
    recorded = ([old/'model.spthy',old/'status.tsv']+[old/(n+'.log') for n in OLD+WITNESSES]+
                [chain/'model.spthy',chain/'RC2ResumeChain.lean',chain/'status.tsv',chain/'lean-composition.log']+
                [chain/(n+'.log') for n in NEW]+[registry/'RC2Registry.lean',registry/'status.tsv',registry/'lean.log'])
    (out/'previous-evidence.sha256').write_text(''.join(f'{digest(p)}  {p}\n' for p in recorded))
    (out/'inputs.sha256').write_text(''.join(f'{digest(p)}  {p.name}\n' for p in sorted(out.glob('*.lean'))))
    (out/'lean-version.txt').write_text(subprocess.check_output(['lean','--version'],text=True))
    status = out/'status.tsv'
    status.write_text('job\tstatus\texit\tseconds\tinput_sha256\tlog\n')
    env = dict(os.environ, LEAN_PATH=str(out))
    for module, prefix, count in (('RC2Registry','MBoxRC2Registry.',29),
                                  ('RC2ResumeChain','',1),('RC2Composition','',8)):
        print('=== '+module+' ===',flush=True)
        source = out/(module+'.lean')
        names = [prefix+n for n in re.findall(r'^#print axioms ([\w.]+)\s*$',source.read_text(),re.M)]
        need(len(names)==count and len(set(names))==count,'Unexpected axiom report list: '+module)
        log = out/(module+'.log')
        cmd = ['systemd-run','--user','--scope','--quiet','-p','MemoryMax=4G',
               '-p','MemorySwapMax=0','-p','CPUQuota=200%',sys.executable,'-c',GUARD,
               'timeout','--kill-after=5s','180s','lean','-o',module+'.olean',module+'.lean']
        begin = time.monotonic()
        with log.open('w') as f:
            rc = subprocess.run(cmd,cwd=out,env=env,stdout=f,stderr=subprocess.STDOUT).returncode
        text = log.read_text(errors='replace')
        ok = rc==0 and 'RESOURCE_GUARD_OK:' in text and lean_reports_ok(text,names) and (out/(module+'.olean')).is_file()
        state = ('DERIVED_LOGIC' if module=='RC2Composition' else 'VERIFIED_DEPENDENCY') if ok else 'FAILED_OR_INCOMPLETE'
        elapsed = time.monotonic()-begin
        with status.open('a') as f:
            f.write(f'{module}\t{state}\t{rc}\t{elapsed:.2f}\t{digest(source)}\t{log.name}\n')
            f.flush()
            os.fsync(f.fileno())
        print(f'{module}: {state} ({elapsed:.2f}s)',flush=True)
        if not ok:
            print('Log:',log,flush=True)
            print(text[-6000:],flush=True)
            return 1
    print('RC2_SCOPED_COMPOSITION: DERIVED_LOGIC',flush=True)
    print('Explicit projection assumptions remain; no Go refinement or computational reduction.',flush=True)
    return 0


if __name__=='__main__':
    try:
        sys.exit(main())
    except (ValueError,OSError,subprocess.CalledProcessError) as e:
        sys.exit(str(e))
