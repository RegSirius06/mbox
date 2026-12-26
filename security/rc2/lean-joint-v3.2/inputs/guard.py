#!/usr/bin/env python3
"""RC2: infer fresh sorts from private state facts; independent original goals.
This is a solver experiment. A successful replay is a typed-model result,
not yet a proof of the original universal theorem until the sort-refinement
simulation is audited/formalized. Never modifies the lab source or old evidence.
"""
import argparse
import concurrent.futures as cf
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import socket
import subprocess as sp
import tempfile
import threading
import time

ORIGINAL_SHA = 'a056a77791e9783873087ff1fc76a041f874c4a1a76c47487eb2c9a2cc537429'
TARGETS = (
    'joint_resume_authorization_origin',
    'joint_bind_origin',
    'joint_completed_origin_or_credentials',
    'joint_matched_control_knowledge_requires_reveal',
    'joint_matched_directional_secrecy',
)
CPUS, RAM = 8, 24
SEARCH_SEC, REPLAY_SEC = 300, 240
RTS = ['+RTS', '-N8', '-qn2', '-A32m', '-n4m', '-AL128m', '-s', '-RTS']
COMMON = ['--derivcheck-timeout=120', '--saturation=5', '--open-chains=10']
LOCK = threading.Lock()
STOP = threading.Event()
ACTIVE = {}
ID = r'[A-Za-z][A-Za-z0-9_]*'

def need(ok, msg):
    if not ok:
        raise RuntimeError(msg)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def uncomment(s):
    # Preserve offsets; support nested block comments. Quoted terms/formulae
    # are not comments. Tamarin pretty-printer uses block comments extensively.
    pattern = re.compile(r'/\*|//|[\'\"]')
    chunks = []
    pos = 0
    while (m := pattern.search(s, pos)) is not None:
        chunks.append(s[pos:m.start()])
        start = m.start()
        tok = m.group()
        if tok in ('\"', "'"):
            # In term strings apostrophes delimit public constants. A quote in
            # a comment is handled by the comment branch, not here.
            q = s.find(tok, m.end())
            need(q >= 0, 'Unclosed quote in theory')
            pos = q + 1
            chunks.append(s[start:pos])
        elif tok == '//':
            q = s.find('\n', m.end())
            pos = len(s) if q < 0 else q
            chunks.append(' ' * (pos - start))
        else:
            depth = 1
            pos = m.end()
            while depth:
                mm = re.search(r'/\*|\*/', s[pos:])
                need(mm is not None, 'Unclosed block comment')
                pos += mm.end()
                depth += 1 if mm.group() == '/*' else -1
            chunks.append(re.sub(r'[^\n]', ' ', s[start:pos]))
    chunks.append(s[pos:])
    return ''.join(chunks)



def balanced(s, start, opening, closing):
    need(start < len(s) and s[start] == opening, f'expected {opening}: {s[start:start+50]!r}')
    level = 0
    quoted = False
    for i in range(start, len(s)):
        c = s[i]
        if c == "'":
            quoted = not quoted
        elif not quoted:
            if c == opening:
                level += 1
            elif c == closing:
                level -= 1
                if level == 0:
                    return s[start+1:i], i+1
    raise ValueError('unbalanced brackets/quote')


def split_top(s, sep=','):
    """Fixed grammar: terms with (), tuples <>, and single-quoted atoms.
    Formula conjunctions use () and no angle brackets in this target.
    """
    if not s.strip():
        return []
    stack, quoted, start, parts = [], False, 0, []
    for i, c in enumerate(s):
        if c == "'":
            quoted = not quoted
        elif not quoted:
            if c == '(' or (c == '<' and sep == ','):
                stack.append(c)
            elif c == ')' or (c == '>' and sep == ','):
                need(bool(stack) and stack.pop() == ('(' if c == ')' else '<'), 'unbalanced term/tuple')
            elif c == sep and not stack:
                parts.append(s[start:i].strip())
                start = i+1
    need(not stack and not quoted, 'unbalanced term/quote')
    parts.append(s[start:].strip())
    need(all(parts), 'empty part')
    return parts


def parse_facts(s):
    result = []
    while s.strip():
        s = s.lstrip()
        m = re.match(r'(!?)(' + ID + r')\s*\(', s)
        need(m is not None, f'invalid fact: {s[:100]!r}')
        arg, end = balanced(s, m.end()-1, '(', ')')
        result.append((m[2], bool(m[1]), split_top(arg)))
        s = s[end:].lstrip()
        if s.startswith('['):
            ann, end = balanced(s, 0, '[', ']')
            need(ann in ('no_precomp', '-,no_precomp', '+,no_precomp'), f'unknown annotation {ann!r}')
            s = s[end:].lstrip()
        if s:
            need(s.startswith(','), f'expected fact separator: {s[:60]!r}')
            s = s[1:].lstrip()
            need(bool(s), 'trailing comma')
    return result


def parse_rule(s):
    m = re.match(r'rule ('+ID+r'):\s*', s)
    need(m is not None, 'invalid rule header')
    name = m[1]
    start = s.find('[', m.end())
    need(start >= m.end(), 'missing rule premises')
    ctx = s[m.end():start].strip()
    need(not ctx or (ctx.startswith('let ') and re.search(r'\bin$', ctx)), 'invalid let context')
    pre, i = balanced(s, start, '[', ']')
    rest = s[i:].lstrip()
    if rest.startswith('-->'):
        acts, rest = '', rest[3:].lstrip()
    else:
        need(rest.startswith('--['), 'invalid action arrow')
        acts, j = balanced(rest, 2, '[', ']')
        need(rest[j:].startswith('->'), 'invalid action closing arrow')
        rest = rest[j+2:].lstrip()
    post, j = balanced(rest, 0, '[', ']')
    need(not rest[j:].strip(), f'extra rule content: {rest[j:][:80]!r}')
    return (name, ctx, parse_facts(pre), parse_facts(acts), parse_facts(post))



GUARD = r'''
set -euo pipefail
rel=$(awk -F: '$1=="0"{print $3}' /proc/self/cgroup)
[[ -n "$rel" ]]
cg="/sys/fs/cgroup$rel"
m=$(cat "$cg/memory.max"); s=$(cat "$cg/memory.swap.max")
read -r q p <"$cg/cpu.max"
[[ "$m" =~ ^[0-9]+$ && "$s" == 0 && "$q" =~ ^[0-9]+$ && "$p" =~ ^[0-9]+$ ]]
(( m > 0 && m <= 25769803776 && q > 0 && p > 0 && q <= 8*p ))
echo "RESOURCE_GUARD_OK: $m $s $q $p"
echo "CGROUP_PATH: $cg"
budget=$1; shift
rc=0
timeout --signal=TERM --kill-after=15s "$budget" "$@" || rc=$?
echo '=== CPU STAT ==='; cat "$cg/cpu.stat" || true
echo '=== MEMORY PEAK ==='; cat "$cg/memory.peak" || true
echo '=== MEMORY EVENTS ==='; cat "$cg/memory.events" || true
exit "$rc"
'''


def result(log, name):
    hits = re.findall(r'(?m)^\s*' + re.escape(name) + r'\s*\(all-traces\):\s*(verified|falsified|analysis incomplete)\b', log)
    return hits[-1] if hits else 'missing'


def wellformed(p, log):
    s = p.read_text()
    return ('All wellformedness checks were successful.' in s and
            not re.search(r'wellformedness checks? failed|invalid proof step', s+'\n'+log, re.I))


def stop_unit(unit):
    sp.run(['systemctl', '--user', 'stop', unit+'.scope'], stdout=sp.DEVNULL,
           stderr=sp.DEVNULL, check=False)


def run_job(d, phase, seconds, args):
    if STOP.is_set():
        raise RuntimeError('Cancelled')
    unit = 'mbox-typing-' + d.parent.name.split('-')[-1] + '-' + d.name + '-' + phase
    log = d / (phase + '.log')
    cmd = ['systemd-run', '--user', '--scope', '--quiet', '--unit='+unit,
           '-p', f'MemoryMax={RAM}G', '-p', 'MemorySwapMax=0', '-p', f'CPUQuota={100*CPUS}%',
           'bash', '-c', GUARD, '_', str(seconds)+'s', *map(str,args)]
    (d / (phase+'.command')).write_text(shlex.join(cmd)+'\n')
    start = time.monotonic()
    with log.open('wb') as f:
        proc = sp.Popen(cmd, cwd=d, stdout=f, stderr=sp.STDOUT)
        with LOCK:
            ACTIVE[d.name] = (unit, phase, start, log)
            print(f'{d.name} {phase} START | {log}', flush=True)
        try:
            while proc.poll() is None:
                if STOP.wait(1):
                    stop_unit(unit)
                    if proc.poll() is None:
                        proc.terminate()
                    break
            rc = proc.wait(timeout=30)
        finally:
            stop_unit(unit)
            if proc.poll() is None:
                proc.kill(); proc.wait()
            with LOCK:
                ACTIVE.pop(d.name, None)
    elapsed = time.monotonic()-start
    txt = log.read_text(errors='replace')
    need('RESOURCE_GUARD_OK:' in txt, f'Unconfirmed cgroup guard: {log}')
    return rc, round(elapsed,2), txt


def record(d, phase, rc, secs, state):
    line = f'{d.name}\t{phase}\t{rc}\t{secs}\t{state}'
    with (d/'status.tsv').open('a') as f:
        f.write(line+'\n')
    with LOCK:
        print(line, flush=True)
    return state



def heartbeat():
    with LOCK:
        for name, (_, phase, start, log) in sorted(ACTIVE.items()):
            elapsed = time.monotonic()-start
            # Initial lines contain the cgroup location; report actual resources
            # rather than inventing a percentage of proof completion.
            with log.open('rb') as f:
                head = f.read(4096).decode(errors='replace')
                f.seek(max(0, log.stat().st_size-4096)); tail=f.read().decode(errors='replace')
            m = re.search(r'(?m)^CGROUP_PATH: (.+)$',head)
            stats = ''
            if m:
                try:
                    cg=Path(m[1]); mem=int((cg/'memory.current').read_text())/2**30
                    u=int(re.search(r'(?m)^usage_usec (\d+)',(cg/'cpu.stat').read_text())[1])
                    stats=f' | RAM {mem:.2f} GiB | mean CPU {u/1e6/max(elapsed,1):.1f} logical CPUs'
                except (OSError,ValueError,TypeError):
                    pass
            last = next((line.strip() for line in reversed(tail.splitlines()) if line.strip()),'starting')
            print(f'LIVE {name} {phase} {elapsed:.0f}s{stats} | {last[:150]}',flush=True)



# Tamarin's ordinary protocol state predicates are not available to the
# Dolev-Yao rules. Fr/In/Out must never be treated as ordinary state facts.
STATE = {
    'Origin', 'Cred', 'ServerCred', 'IState', 'PendingInitialRoot',
    'ServerRootPending', 'ServerCarrierKey', 'ClientRootPending',
    'ClientCarrierKey', 'ClientBindSent', 'ServerRootBound',
    'ClientRootBound', 'IResume', 'PendingResume', 'AuthorizedResume',
}


def slot(f, i):
    return (f[0], f[1], len(f[2]), i)


def aliases(ctx):
    return set(re.findall(r'(?m)^\s*(?:let\s+)?('+ID+r')\s*=',ctx))


def bare(t, als):
    return t if re.fullmatch(ID, t) and t not in als else None


def fresh_var(t):
    return re.fullmatch('~'+ID, t) is not None


def premises_fresh(rule, slots):
    _, ctx, pre, _, _ = rule
    als=aliases(ctx)
    found={}
    for f in pre:
        name, _, args = f
        if name == 'Fr':
            need(len(args)==1 and fresh_var(args[0]), 'Unexpected Fr term')
            found.setdefault(args[0][1:], []).append('Fr')
        elif name in STATE:
            for i,t in enumerate(args):
                b=bare(t, als)
                if b is not None and slot(f,i) in slots:
                    found.setdefault(b,[]).append(f'{name}[{i+1}]')
    return found


def infer(rules):
    # Greatest inductive invariant of this specific form. Every reachable
    # state starts empty; even an unseeded cycle must preserve the invariant.
    produced={}
    for rule in rules:
        name, ctx, pre, acts, post=rule
        need(all(f[0] in STATE | {'Fr','In'} for f in pre), 'Unknown premise predicate: '+name)
        need(all(f[0] in STATE | {'Out'} for f in post), 'Unknown conclusion predicate: '+name)
        for f in post:
            if f[0] in STATE:
                for i,t in enumerate(f[2]):
                    produced.setdefault(slot(f,i),[]).append((rule,t))
    for _,_,pre,_,_ in rules:
        for f in pre:
            if f[0] in STATE:
                need(all(slot(f,i) in produced for i in range(len(f[2]))),'State has no producer: '+f[0])
    slots=set(produced)
    while True:
        keep=set()
        for pos, items in produced.items():
            if all(fresh_var(t) or (bare(t,aliases(r[1])) in premises_fresh(r,slots)) for r,t in items):
                keep.add(pos)
        keep &= slots
        if keep==slots:
            break
        slots=keep
    changes={r[0]: {k:v for k,v in premises_fresh(r,slots).items()
                     if any(bare(t,aliases(r[1]))==k for f in r[2] if f[0] in STATE for t in f[2])}
             for r in rules}
    # Fresh slot certificate: enumerate EVERY producer and how its argument
    # is known to have the fresh sort. No secrecy assumption is used.
    certificate=[]
    for pos in sorted(slots):
        proofs=[]
        for r,t in produced[pos]:
            proofs.append({'rule':r[0], 'term':t,
                           'reason': ['declared fresh variable'] if fresh_var(t) else premises_fresh(r,slots)[t]})
        certificate.append({'fact':pos[0],'persistent':pos[1], 'arity':pos[2], 'argument':pos[3]+1, 'producers':proofs})
    return slots,changes,certificate


def change_rule(s, names):
    # Whole lexical tokens only, never strings. Rules have no global variable
    # scope, and we do not change the quantified formulae.
    tok=re.compile(r"'[^']*'|~"+ID+'|'+ID)
    seen=set()
    def sub(m):
        t=m.group()
        if t in names:
            seen.add(t)
            return '~'+t
        return t
    out=tok.sub(sub,s)
    need(seen==set(names),'Missing variable replacement')
    # Inverse textual check, plus a separate parsing of the result.
    restored=tok.sub(lambda m: m.group()[1:] if m.group().startswith('~') and m.group()[1:] in names else m.group(),out)
    need(restored==s,'Non-invertible change (existing sort collision)')
    return out


def split_original(s):
    clean=uncomment(s)
    rstarts=list(re.finditer(r'(?m)^rule\s+('+ID+r'):\s*',clean))
    lstarts=list(re.finditer(r'(?m)^lemma\s+('+ID+r')\b',clean))
    need(len(rstarts)==17 and len(lstarts)==12,'Unexpected source shape')
    need(rstarts[-1].start()<lstarts[0].start(),'Unexpected lemma placement')
    need(not re.search(r'(?m)^\s*(restriction|axiom|equations|heuristic|tactic|configuration)\b',clean),'Unexpected global declaration')
    header=s[:rstarts[0].start()]
    need('builtins: diffie-hellman, symmetric-encryption, hashing' in header and 'functions: mix/2, pskhash/2, expand/2, mac/2' in header,'Unexpected signature')
    ends=[m.start() for m in rstarts[1:]]+[lstarts[0].start()]
    chunks=[clean[m.start():j].strip() for m,j in zip(rstarts,ends)]
    rules=[parse_rule(c) for c in chunks]
    lm={}
    for m in lstarts:
        q=re.match(r'lemma\s+('+ID+r')\s*(?:\[[^\]]+\])?\s*:\s*(all-traces|exists-trace)\s*"([^"]+)"',clean[m.start():])
        need(q is not None,'Could not parse lemma: '+m[1])
        lm[q[1]]=(q[2],q[3])
    need(all(lm[t][0]=='all-traces' for t in TARGETS),'Unexpected target')
    return header,chunks,rules,lm


def build(s):
    header,chunks,rules,lm=split_original(s)
    slots,changes,cert=infer(rules)
    for name,var in [('Provision','s'),('ServerOpenHandshake','s'),('ServerResumeHandshake','s'),('ClientComplete','x'),('ClientResumeComplete','rx')]:
        need(var in changes[name], f'Important exponent not inferred: {name}:{var}')
    out=[]
    for c,r in zip(chunks,rules):
        changed=change_rule(c,set(changes[r[0]]))
        typed=parse_rule(changed)
        need(typed[0]==r[0] and len(typed[2])==len(r[2]) and len(typed[3])==len(r[3]) and len(typed[4])==len(r[4]),'Rule structure changed')
        # Original no_precomp retained. No new facts, restrictions, or axioms.
        out.append(changed)
    prefix=header+'\n\n'.join(out)+'\n\n'
    models={n:prefix+f'lemma {n}:\n  all-traces\n  "{lm[n][1]}"\n\nend\n' for n in TARGETS}
    return prefix, models, lm, changes, cert


def exported_formula(text,name):
    text=uncomment(text)
    all_names=re.findall(r'(?m)^\s*lemma\s+('+ID+r')\b',text)
    need(all_names==[name],f'Unexpected exported lemmas: {all_names}')
    m=re.search(r'(?m)^\s*lemma\s+'+re.escape(name)+r'\s*(?:\[[^\]]+\])?\s*:\s*all-traces\s*"([^"]+)"',text)
    need(m is not None,'Missing exported target formula')
    need(not re.search(r'(?m)^\s*(restriction|axiom)\b',text),'Unexpected assumption in export')
    return re.sub(r'\s+','',m[1])


def prove(d,name,tamarin):
    inp=d/'input.spthy'; proof=d/'proof.spthy'; replay=d/'rechecked.spthy'
    ih=sha(inp)
    try:
        rc,secs,log=run_job(d,'search',SEARCH_SEC,[tamarin,inp,'--prove='+name,
            '--stop-on-trace=SEQDFS','--heuristic=s',*COMMON,'--output='+str(proof),*RTS])
        need(sha(inp)==ih,'Input changed')
        r=result(log,name)
        if rc or r!='verified' or not proof.is_file():
            return record(d,'search',rc,secs,'TIMEOUT' if rc==124 else 'FALSIFIED_REPORTED_REVIEW' if r=='falsified' else 'INCOMPLETE_'+r.upper())
        if not wellformed(proof,log):
            return record(d,'search',rc,secs,'WELLFORMEDNESS_REVIEW_REQUIRED')
        formula=exported_formula(proof.read_text(),name)
        record(d,'search',rc,secs,'VERIFIED_REPORTED_TYPED')
        ph=sha(proof)
        rc,secs,log=run_job(d,'replay',REPLAY_SEC,[tamarin,proof,*COMMON,'--output='+str(replay),*RTS])
        need(sha(inp)==ih and sha(proof)==ph,'Input or proof changed')
        if rc or not replay.is_file() or result(log,name)!='verified' or not wellformed(replay,log):
            return record(d,'replay',rc,secs,'REPLAY_TIMEOUT' if rc==124 else 'REVIEW_REQUIRED')
        need(exported_formula(replay.read_text(),name)==formula,'Replay formula changed')
        return record(d,'replay',rc,secs,'REPLAY_VERIFIED_TYPED_MODEL')
    except Exception as e:
        (d/'error.txt').write_text(str(e)+'\n')
        return record(d,'error',1,0,'REVIEW_REQUIRED')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--inspect',action='store_true',help='Generate and check sorts only')
    args=p.parse_args()
    need(socket.gethostname().split('.')[0]=='mbox-sequrity-lab','WRONG_HOST')
    lab=Path.home()/'mbox-rc2-formal'
    orig=lab/'noise-control-bridge-v1/models/08_joint_noise_bind_resume.spthy'
    need(sha(orig)==ORIGINAL_SHA,'ORIGINAL_HASH_MISMATCH')
    prefix,models,lm,changes,cert=build(orig.read_text())
    d=Path(tempfile.mkdtemp(prefix='rc2-joint-fresh-sorts-',dir=lab/'results/logs'))
    shutil.copyfile(orig,d/'original.spthy'); shutil.copyfile(__file__,d/'runner.py')
    (d/'typed-base.spthy').write_text(prefix+'end\n')
    (d/'sort-certificate.json').write_text(json.dumps({'source_sha256':ORIGINAL_SHA,'fresh_slots':cert,'rule_variable_sources':changes,'scope':'static reachable-state inductive certificate; semantic transfer not yet Lean-certified'},indent=2)+'\n')
    print('EVIDENCE:',d,flush=True)
    print('FRESH_SORT_CERTIFICATE_CHECKED:',len(cert),'state slots;',sum(len(x) for x in changes.values()),'rule variables; 17 rules',flush=True)
    for name,vs in changes.items():
        if vs: print(name+': '+', '.join('~'+v+' ('+'/'.join(src)+')' for v,src in sorted(vs.items())),flush=True)
    for i,n in enumerate(TARGETS,1):
        q=d/f'goal-{i}'; q.mkdir(); (q/'input.spthy').write_text(models[n]); (q/'status.tsv').write_text('job\tphase\texit\tseconds\tstatus\n')
    print('TARGETS:',', '.join(TARGETS),flush=True)
    print('NO_RESTRICTIONS_NO_REUSE_NO_AUTO_SOURCES; original formulae unchanged',flush=True)
    if args.inspect: return 0
    tamarin=shutil.which('tamarin-prover'); need(tamarin is not None,'TAMARIN_NOT_FOUND')
    for proc in ('tamarin-prover','maude'):
        ret=sp.run(['pgrep','-x',proc],stdout=sp.PIPE,text=True)
        need(ret.returncode==1,f'Stop prior computation first: {proc}: {ret.stdout.strip()}')
    avail=int(re.search(r'(?m)^MemAvailable:\s+(\d+)',Path('/proc/meminfo').read_text())[1])*1024
    need(avail >= (len(TARGETS)*RAM+24)*2**30,'INSUFFICIENT_AVAILABLE_MEMORY')
    need(len(os.sched_getaffinity(0)) >= len(TARGETS)*CPUS,'INSUFFICIENT_VISIBLE_CPUS')
    (d/'tool-versions.txt').write_text(sp.run([tamarin,'--version'],stdout=sp.PIPE,stderr=sp.STDOUT,text=True,timeout=30).stdout+'\ntamarin_sha256='+sha(tamarin)+'\n')
    # A single precomputation on the compact model before expensive searches.
    q=d/'diagnostic'; q.mkdir()
    rc,secs,log=run_job(q,'precompute',180,[tamarin,d/'goal-1'/'input.spthy','--precompute-only',*COMMON,*RTS])
    print(log[-6000:],flush=True)
    print('PRECOMPUTATION:',rc,secs,flush=True)
    if rc!=0 or 'Refined sources:' not in log or re.search(r'wellformedness checks? failed',log,re.I):
        print('STOP: precomputation incomplete; no proof search started.',flush=True)
        return 2
    print(f'PARALLEL: {len(TARGETS)} goals; {CPUS} vCPU / {RAM} GiB each; {SEARCH_SEC}s search, {REPLAY_SEC}s replay',flush=True)
    ex=cf.ThreadPoolExecutor(max_workers=len(TARGETS))
    jobs={ex.submit(prove,d/f'goal-{i}',n,tamarin):n for i,n in enumerate(TARGETS,1)}
    final={}
    try:
        pending=set(jobs)
        while pending:
            done,pending=cf.wait(pending,timeout=15,return_when=cf.FIRST_COMPLETED)
            for f in done: final[jobs[f]]=f.result()
            if pending: heartbeat()
    except KeyboardInterrupt:
        STOP.set()
    finally:
        ex.shutdown(wait=True,cancel_futures=True)
        for f,n in jobs.items():
            if f.done() and not f.cancelled():
                try: final[n]=f.result()
                except Exception: final[n]='REVIEW_REQUIRED'
        (d/'final.tsv').write_text('lemma\tstatus\n'+''.join(f'{n}\t{final.get(n,"CANCELLED")}\n' for n in TARGETS))
        (d/'SHA256SUMS').write_text(''.join(f'{sha(p)}  {p.relative_to(d)}\n' for p in sorted(d.rglob('*')) if p.is_file() and p!=d/'SHA256SUMS'))
        print('=== FINAL SUMMARY ===\n'+(d/'final.tsv').read_text(),end='',flush=True)
        print('EVIDENCE:',d,flush=True)
    print('TYPED_MODEL_ONLY: no new original theorem credited until semantic transfer is verified.',flush=True)
    return 0 if all(final.get(n)=='REPLAY_VERIFIED_TYPED_MODEL' for n in TARGETS) else 2


if __name__=='__main__':
    raise SystemExit(main())
