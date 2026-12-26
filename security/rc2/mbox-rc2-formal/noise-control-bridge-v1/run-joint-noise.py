#!/usr/bin/env python3
"""One joint Noise/Bind/RESUME theory; reuse only a verified prefix of this exact model."""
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
OUT = LOGS/'rc2-joint-noise-v1'
MODEL = ROOT/'models/08_joint_noise_bind_resume.spthy'
SOURCES = {
    'initial': ('06_initial_output_contract.spthy', '1ced6f8351869b77a91601edfd8dff521aed377fbdc9676530b27b71ac68fcd3', 6),
    'resume': ('07_resumed_output_contract.spthy', '95beff5877bf00f7cfc443aa37a3f29251b941753efce8b15244d2260a5c5c00', 9),
}
GOAL_COUNT = 12
# Use the guard and exact selected-lemma summary classifier that already
# succeeded in the lab. Importing the module does not execute its runner.
spec = importlib.util.spec_from_file_location('data_plane_runner', ROOT/'run-data-plane.py')
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def rules(src):
    src = re.sub(r'/\*.*?\*/', '', src, flags=re.S)
    prefix = re.split(r'^lemma\s+', src, maxsplit=1, flags=re.M)[0]
    result = {}
    for m in re.finditer(r'^rule (\w+):.*?(?=^rule |\Z)', prefix, re.M | re.S):
        require(m.group(1) not in result, 'Duplicate rule '+m.group(1))
        result[m.group(1)] = m.group(0).strip()
    return result


def normalized(rule):
    # Strip ONLY added action observations and proof-search annotations.
    rule = rule.replace('[no_precomp]', '')
    rule = re.sub(r',\s*Joint(?:Registered|Completed)\([^)]*\)', '', rule)
    return ' '.join(rule.split())


def goals(src):
    return re.findall(r'^lemma (\w+)(?:\s*\[(reuse)\])?:\s*\n\s*(all-traces|exists-trace)\s*$', src, re.M)


def static_check():
    raw = MODEL.read_bytes()
    src = raw.decode()
    gs = goals(src)
    require(len(gs) == GOAL_COUNT and len({g[0] for g in gs}) == GOAL_COUNT, 'Unexpected goal list')
    require(not re.search(r'^\s*(?:restriction|axiom)\b|\[sources\]|^\s*by\s+sorry\b', src, re.M), 'Unexpected restriction or assumed source/proof')
    require(src.rstrip().endswith('end'), 'Missing end')
    old = {}
    for group,(name,digest,count) in SOURCES.items():
        path = ROOT/'models'/name
        require(sha(path)==digest, 'Source differs from verified '+group+' model: '+str(path))
        for n,body in rules(path.read_text()).items():
            if n == 'ImportBoundRoot':
                continue
            if n in old:
                require(normalized(old[n])==normalized(body), 'Inconsistent shared rule '+n)
            old[n]=body
    # The previously constructed (but not fully verified) exact bridge is
    # used only as a source of the three Bind rules, NOT as proof evidence.
    bridge = rules((ROOT/'models/03_resume_bridge.spthy').read_text())
    for n in ('ClientBindProof','ServerBindProof','ClientBindAccept'):
        old[n]=bridge[n]
    new = rules(src)
    require(len(new)==17 and set(new)==set(old), 'Unexpected joint rule list')
    for n in new:
        require(normalized(new[n])==normalized(old[n]), 'Non-observational rule change: '+n)
    require('ImportBoundRoot' not in new, 'Unexpected root import')
    require(src.count('JointRegistered(') >= 2 and src.count('JointCompleted(') >= 2, 'Missing joint observations')
    # Verify proof annotations are attached to precisely the intended prefix.
    reuse = [n for n,flag,k in gs if flag]
    require(reuse == ['joint_server_root_chain','joint_client_root_chain',
        'joint_registered_output_scope','joint_registered_key_families_disjoint',
        'joint_matching_bind_has_matching_noise','joint_resume_authorization_origin',
        'joint_bind_origin','joint_completed_origin_or_credentials'], 'Unexpected reuse set')
    require(all(k=='all-traces' for _,flag,k in gs if flag), 'Existence goal cannot be reused')
    print('JOINT_RULES_OK: 17 rules; actual verified-source DH expressions + 3 Bind rules; no imported bound root',flush=True)
    print(f'{len(gs)} goals; {len(reuse)} reusable universal lemmas, proved in order',flush=True)
    return raw, gs


def read_log(path):
    with path.open('rb') as f:
        head=f.read(16384)
        f.seek(max(0,path.stat().st_size-262144))
        tail=f.read()
    return (head+b'\n'+tail).decode(errors='replace')


def previous_noise_evidence():
    # Match the exact previously checked models and proof summaries, rather
    # than accepting an arbitrary VERIFIED string or a different model.
    for status in sorted((LOGS/'rc2-noise-outputs-v1').glob('*/status.tsv'),reverse=True):
        try:
            with status.open() as f:
                rows={(r['group'],r['lemma']):r for r in csv.DictReader(f,delimiter='\t')}
            run=status.parent
            for group,(name,digest,count) in SOURCES.items():
                model=run/(group+'.spthy')
                require(sha(model)==digest,'Old model digest differs')
                gs=goals(model.read_text())
                require(len(gs)==count,'Old goal count differs')
                for n,_,kind in gs:
                    r=rows[group,n]
                    require(r['status']=='VERIFIED' and r['exit']=='0' and r['model_sha256']==digest,'Old goal incomplete: '+n)
                    require(prior.classify(0,read_log(run/r['log']),n,kind)=='VERIFIED','Old proof summary not verified: '+n)
            print('NOISE_OUTPUT_EVIDENCE_OK:',run,flush=True)
            return run
        except (OSError,ValueError,KeyError):
            continue
    raise ValueError('No matching complete 6+9 Noise-output evidence; do not assume old proofs')


def previous_prefix(path, raw, gs, version):
    if path is None:
        return []
    path=path.expanduser().resolve()
    require(path.parent==OUT.resolve(),'--continue-from must name a prior joint run directory')
    require((path/'model.spthy').read_bytes()==raw,'Previous joint model differs')
    require((path/'tool-versions.txt').read_text()==version,'Previous tool versions differ')
    with (path/'status.tsv').open() as f:
        rows=list(csv.DictReader(f,delimiter='\t'))
    expected=[('parse-only',None)]+[(n,k) for n,_,k in gs]
    result=[]
    for (name,kind),r in zip(expected,rows):
        if r['lemma']!=name or r['exit']!='0' or r['model_sha256']!=hashlib.sha256(raw).hexdigest():
            break
        want='PARSED' if kind is None else 'VERIFIED'
        if r['status']!=want:
            break
        log=path/r['log']
        if prior.classify(0,read_log(log),None if kind is None else name,kind)!=want:
            break
        result.append((name,r,log))
    print('VERIFIED_PREFIX_REUSED:',len(result),'jobs',flush=True)
    return result


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--check',action='store_true',help='Static source comparison only')
    ap.add_argument('--seconds',type=int,default=180,choices=range(30,3601),metavar='30..3600')
    ap.add_argument('--continue-from',type=Path,help='Reuse a verified prefix of the identical model and tool versions')
    args=ap.parse_args()
    raw,gs=static_check()
    if args.check:
        return 0
    witness = [(n,k) for n,_,k in gs if k == 'exists-trace']
    require(witness == [('joint_honest_resume_reachable','exists-trace')], 'Unexpected reachability goals')
    gs = [g for g in gs if g[2] == 'all-traces']
    require(len(gs) == 11, 'Expected 11 universal goals')
    evidence=previous_noise_evidence()
    for exe in ('systemd-run','timeout','tamarin-prover','maude'):
        require(shutil.which(exe),'Missing '+exe)
    # All actual proof/parse jobs are guarded. Version commands do not load a model.
    version='tamarin-prover:\n'+subprocess.check_output(['tamarin-prover','--version'],stderr=subprocess.STDOUT,text=True,timeout=10)+'\nmaude:\n'+subprocess.check_output(['maude','--version'],stderr=subprocess.STDOUT,text=True,timeout=10)
    prefix=previous_prefix(args.continue_from,raw,gs,version)
    run=OUT/dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    run.mkdir(parents=True,exist_ok=False)
    model=run/'model.spthy'
    model.write_bytes(raw)
    digest=sha(model)
    (run/'model.sha256').write_text(digest+'  model.spthy\n')
    (run/'tool-versions.txt').write_text(version)
    (run/'previous-evidence.sha256').write_text(''.join(f'{sha(p)}  {p}\n' for p in (evidence/'status.tsv',evidence/'initial.spthy',evidence/'resume.spthy')))
    status=run/'status.tsv'
    status.write_text('lemma\tstatus\texit\tseconds\tmodel_sha256\tlog\treused_from\n')
    print('Evidence:',status,flush=True)
    print(f'32 GiB / CPUQuota 800% / 8 RTS capabilities / {args.seconds}s per job / no swap',flush=True)
    print('11 universal goals; joint_honest_resume_reachable: DEFERRED (not verified)',flush=True)
    print('No imported root, but no HTTP/activation/data/replay/Go claims in this joint theory.',flush=True)
    def save(n,state,rc,elapsed,log,source=''):
        with status.open('a') as f:
            f.write(f'{n}\t{state}\t{rc}\t{elapsed}\t{digest}\t{log.name}\t{source}\n')
            f.flush(); os.fsync(f.fileno())
    for n,r,source in prefix:
        log=run/(n+'.log')
        shutil.copyfile(source,log)
        save(n,r['status'],0,r['seconds'],log,str(source))
        print(n+': '+r['status']+' (reused verified log)',flush=True)
    require(prior.GUARD.count('int(q) > 2*int(t)') == 1, 'Unexpected resource guard')
    guard = prior.GUARD.replace('int(q) > 2*int(t)', 'int(q) > 8*int(t)')
    def job(n,kind):
        log=run/(n+'.log')
        cmd=['tamarin-prover',str(model),'--quit-on-warning']
        cmd+=['--parse-only'] if kind is None else ['--prove='+n,'--derivcheck-timeout=60']
        cmd+=['+RTS','-N8','-RTS']
        cmd=['systemd-run','--user','--scope','--quiet','-p','MemoryMax=32G','-p','MemorySwapMax=0','-p','CPUQuota=800%',
             sys.executable,'-c',guard,str(32*1024**3),'timeout','--kill-after=5s',f'{args.seconds}s']+cmd
        print('=== '+n+' ===',flush=True)
        start=time.monotonic()
        with log.open('w') as f:
            rc=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT).returncode
        elapsed=time.monotonic()-start
        text=read_log(log)
        result=prior.classify(rc,text,None if kind is None else n,kind)
        save(n,result,rc,f'{elapsed:.2f}',log)
        print(f'{n}: {result} ({elapsed:.2f}s)',flush=True)
        if result not in ('VERIFIED','PARSED'):
            print('Log:',log,flush=True)
            print(text[-3500:],flush=True)
        return result
    # Earlier reusable universal goals must all be independently verified
    # before any later proof is attempted. Stop at the first failure/time cap.
    schedule=[('parse-only',None)]+[(n,k) for n,_,k in gs]
    for n,kind in schedule[len(prefix):]:
        if job(n,kind)!=('PARSED' if kind is None else 'VERIFIED'):
            print('JOINT_NOISE_BIND_RESUME: INCOMPLETE; do not raise RAM or count dependent proofs',flush=True)
            return 1
    print('JOINT_UNIVERSAL_GOALS: VERIFIED (11/11; same theory)',flush=True)
    print('JOINT_NOISE_BIND_RESUME: INCOMPLETE (honest reachability witness deferred)',flush=True)
    print('Ideal symbolic model only. HTTP activation, data-plane composition, split-key exposure and Go refinement remain open.',flush=True)
    return 0


if __name__=='__main__':
    try:
        sys.exit(main())
    except (OSError,ValueError,subprocess.SubprocessError) as e:
        sys.exit(str(e))
