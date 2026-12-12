#!/usr/bin/env python3
"""Lab-only: independent finite certificate + generic Lean MSR projection proof.
Does not modify the source models or Tamarin proof artifacts; no new search.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex
import shutil
import socket
import subprocess
import tempfile
import time

SOURCE_HASH = 'a056a77791e9783873087ff1fc76a041f874c4a1a76c47487eb2c9a2cc537429'
PROOF_HASH = '18ffe73362f52e624b963de616746d470f2b686a78512aaa14e53fd9dced1a80'
TARGET = 'joint_honest_resume_reachable'
AUX = ['MBoxAutoUse'] + [f'F_MBoxAutoWire{i}' for i in range(1, 7)]
DEFAULT_EVIDENCE = 'rc2-joint-restricted-20261212T102842Z-on_9y62f'
DEFAULT_REPLAY = 'replay-yqimKP'
HERE = Path(__file__).resolve().parent
ID = r'[A-Za-z][A-Za-z0-9_]*'


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def text(p):
    return p.read_bytes().decode('utf-8')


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


def parse_goal(formula):
    m = re.fullmatch(r'\s*Ex\s+([^.]*)\.\s*(.*?)\s*', formula, re.S)
    need(m is not None, 'target not existential')
    binders = m[1].split()
    need(len(binders) == len(set(binders)), 'duplicate binder')
    names = {x for x in binders if not x.startswith('#')}
    times = {x[1:] for x in binders if x.startswith('#')}
    need(all(re.fullmatch(ID, x) for x in names | times), 'bad binder')
    events, order, neq, forbidden, used, event_times = [], [], [], [], set(), []
    for atom in split_top(m[2], '&'):
        p = re.fullmatch(r'('+ID+r')\(([^()]*)\)@(\w+)', atom)
        if p:
            args = split_top(p[2])
            need(set(args) <= names and p[3] in times, 'bad positive event variables')
            used.update(args)
            events.append((p[1], False, args))
            event_times.append(p[3])
            continue
        p = re.fullmatch(r'#(\w+)\s*<\s*#(\w+)', atom)
        if p:
            order.append((p[1], p[2]))
            continue
        p = re.fullmatch(r'not\s*\(\s*(\w+)\s*=\s*(\w+)\s*\)', atom)
        if p:
            need({p[1], p[2]} <= names, 'bad disequality variables')
            neq.append((p[1], p[2]))
            used.update((p[1], p[2]))
            continue
        p = re.fullmatch(r'not\s*\(\s*Ex\s+([^.]*)\.\s*('+ID+r')\(([^()]*)\)@(\w+)\s*\)', atom, re.S)
        need(p is not None, f'unsupported target atom: {atom!r}')
        local_binders = p[1].split()
        local_times = [x[1:] for x in local_binders if x.startswith('#')]
        local_names = [x for x in local_binders if not x.startswith('#')]
        args = split_top(p[3])
        need(len(local_binders) == len(set(local_binders)) and local_times == [p[4]], 'bad negative time binder')
        need(not (set(local_names) & names) and p[4] not in times, 'shadowed binder')
        need(set(args) <= names | set(local_names), 'unknown negative variable')
        need(all(args.count(x) == 1 for x in local_names), 'negative variables must be independent wildcards')
        used.update(x for x in args if x in names)
        forbidden.append((p[2], [None if x in local_names else x for x in args]))
    need(set(event_times) == times and len(event_times) == len(times), 'timepoint must bind a unique positive event')
    need(order == list(zip(event_times, event_times[1:])), 'target must contain exactly the strict event chain')
    need(used == names, 'unused message binder')
    need(len(events) == 8 and len(neq) == 2 and len(forbidden) == 3, 'unexpected target shape')
    need(not ({f[0] for f in events} | {p[0] for p in forbidden}) & set(AUX), 'target uses auxiliary event')
    return (events, neq, forbidden)


def parse_model(s):
    # The independent parser only handles the pinned theories, not arbitrary
    # Tamarin programs. The prior bytewise projection checker runs as well.
    clean = re.sub(r'/\*.*?\*/', '', s, flags=re.S)
    m = re.search(r'(?m)^rule ', clean)
    need(m is not None, 'no rules')
    header = clean[:m.start()].strip()
    need(re.fullmatch(r'theory MBox_RC2_Joint_Noise_Bind_Resume_V1\s+begin\s+builtins: diffie-hellman, symmetric-encryption, hashing\s+functions: mix/2, pskhash/2, expand/2, mac/2', header), 'unexpected theory header')
    end = re.search(r'(?m)^(?:lemma|restriction) ', clean[m.start():])
    need(end is not None, 'missing suffix')
    blocks = re.split(r'(?m)(?=^rule )', clean[m.start():m.start()+end.start()])
    rules = [parse_rule(b) for b in blocks if b.strip()]
    need(len(rules) == 17 and len({r[0] for r in rules}) == 17, 'expected exactly 17 rules')
    m = re.findall(r'(?ms)^lemma '+TARGET+r':\s*exists-trace\s*"([^"]*)"', clean)
    need(len(m) == 1, 'target not unique')
    return header, rules, m[0], parse_goal(m[0])


def string(s):
    need(s.isascii(), 'non-ASCII literal outside pinned grammar')
    return json.dumps(s, ensure_ascii=False)


def llist(items):
    return '[' + ', '.join(items) + ']'


def fact(f):
    n, p, a = f
    return '⟨'+string(n)+', '+str(p).lower()+', '+llist(map(string,a))+'⟩'


def schema(r):
    n, c, pre, act, post = r
    return '⟨'+string(n)+', '+string(c)+',\n    '+',\n    '.join(llist(map(fact, x)) for x in (pre,act,post))+'⟩'


def goal(g):
    ev, neq, forb = g
    pats = ['⟨'+string(n)+', '+llist('none' if x is None else 'some '+string(x) for x in a)+'⟩' for n,a in forb]
    return '⟨'+llist(map(fact,ev))+',\n  '+llist('('+string(a)+', '+string(b)+')' for a,b in neq)+',\n  '+llist(pats)+'⟩'


def certificate(original, restricted):
    a,b = parse_model(original),parse_model(restricted)
    # Lean checks actual rule lists, let bindings, predicate names, persistence,
    # all term strings, original goal and header equality. Never emit a proof
    # of equality after silently substituting the original for the projection.
    chunks = ['import Projection\n\nset_option autoImplicit false\nset_option maxRecDepth 10000\nset_option maxHeartbeats 0\n\nnamespace MBoxProjection\n',
              'def keepRC2 : Keep := fun n => !('+llist(map(string,AUX))+').contains n\n']
    for name, (head, rules, formula, spec) in [('original',a),('restricted',b)]:
        chunks += [f'def {name}Header : String := '+string(head)+'\n',
                   f'def {name}Rules : List Schema := [\n  '+',\n  '.join(map(schema,rules))+'\n]\n',
                   f'def {name}Formula : String := '+string(formula)+'\n',
                   f'def {name}Goal : Goal := '+goal(spec)+'\n']
    chunks.append('''
-- All finite checks use kernel-checked reduction, not native_decide.
theorem rc2_header : originalHeader = restrictedHeader := by rfl
theorem rc2_schema_projection : restrictedRules.map (eraseSchema keepRC2) = originalRules := by decide
theorem rc2_formula : originalFormula = restrictedFormula := by rfl
theorem rc2_goal : originalGoal = restrictedGoal := by rfl
theorem rc2_visible_check : originalGoal.events.all (kept keepRC2) = true := by decide

theorem rc2_visible : Visible keepRC2 originalGoal.events := by
  exact List.all_eq_true.mp rc2_visible_check

-- Concrete theorem: the model-data equality is proved above, not assumed.
-- The semantic boundary consists of the common term interpretation and the
-- shared ambient (DY/Fresh) rules, which cannot use the private auxiliary names.
theorem rc2_reachability_transfer {S T N : Type} [DecidableEq T]
    (ambient : Ground T N → Prop) (ev : Eval S T) (ok : Admissible S)
    (ha : ∀ r, ambient r → Visible keepRC2 r.pre ∧ Visible keepRC2 r.acts ∧ Visible keepRC2 r.post)
    (h : ∃ rs, RunFrom (Allowed restrictedRules ambient ev ok) zeroBag [] rs ∧
      Holds restrictedGoal (compact (labels rs))) :
    ∃ rs, RunFrom (Allowed originalRules ambient ev ok) zeroBag [] rs ∧
      Holds originalGoal (compact (labels rs)) := by
  rw [← rc2_goal] at h
  exact transfer_exists keepRC2 originalRules restrictedRules ambient ev ok originalGoal
    rc2_schema_projection (ambient_fixed_of_visible keepRC2 ambient ha) rc2_visible h

#print axioms MBoxProjection.multiplicity_erase
#print axioms MBoxProjection.run_erase
#print axioms MBoxProjection.instantiate_erase
#print axioms MBoxProjection.observe_compact
#print axioms MBoxProjection.ordered_observe
#print axioms MBoxProjection.absent_observe
#print axioms MBoxProjection.ambient_fixed_of_visible
#print axioms MBoxProjection.transfer_exists
#print axioms MBoxProjection.rc2_header
#print axioms MBoxProjection.rc2_schema_projection
#print axioms MBoxProjection.rc2_formula
#print axioms MBoxProjection.rc2_goal
#print axioms MBoxProjection.rc2_visible
#print axioms MBoxProjection.rc2_reachability_transfer

end MBoxProjection
''')
    return '\n'.join(chunks)


GUARD = r'''
set -euo pipefail
rel=$(awk -F: '$1=="0"{print $3}' /proc/self/cgroup)
[[ -n "$rel" ]]
cg="/sys/fs/cgroup$rel"
m=$(cat "$cg/memory.max"); s=$(cat "$cg/memory.swap.max")
read -r q p <"$cg/cpu.max"
[[ "$m" =~ ^[0-9]+$ && "$s" == 0 && "$q" =~ ^[0-9]+$ && "$p" =~ ^[0-9]+$ ]]
(( m > 0 && m <= 4294967296 && q <= 2*p ))
echo "RESOURCE_GUARD_OK: $m $s $q $p"
exec timeout --kill-after=15s 300s "$@"
'''


def run_guarded(out, label, args):
    unit = 'mbox-projection-'+out.name.rsplit('-',1)[-1]+'-'+label
    cmd = ['systemd-run','--user','--scope','--quiet','--unit='+unit,
           '-p','MemoryMax=4G','-p','MemorySwapMax=0','-p','CPUQuota=200%',
           'bash','-c',GUARD,'_',*map(str,args)]
    (out/(label+'.command')).write_text(shlex.join(cmd)+'\n')
    log = out/(label+'.log')
    try:
        with log.open('wb') as f:
            rc = subprocess.run(cmd,cwd=out,stdout=f,stderr=subprocess.STDOUT).returncode
    finally:
        subprocess.run(['systemctl','--user','stop',unit+'.scope'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    body = text(log)
    print(body,end='',flush=True)
    need(rc == 0 and 'RESOURCE_GUARD_OK:' in body, f'{label} failed, see {log}')
    need(not re.search(r'\b(?:sorryAx|ofReduceBool|ofReduceNat|implementedBy)\b|\bdeclaration uses [\'\"]?sorry|\berror:',body), f'untrusted/incomplete declaration in {log}')
    return body


def check_evidence(evidence,replay,source):
    need(sha(source) == SOURCE_HASH and sha(evidence/'original.spthy') == SOURCE_HASH, 'original model SHA mismatch')
    subprocess.run(['sha256sum','-c','inputs.sha256'],cwd=evidence,check=True)
    need(sha(evidence/'SEQDFS-s.proof.spthy') == PROOF_HASH, 'search proof SHA mismatch')
    subprocess.run(['sha256sum','-c','proof.sha256'],cwd=replay,check=True)
    proof = text(replay/'rechecked.spthy')
    log = text(replay/'replay.log')
    need('All wellformedness checks were successful' in proof, 'wellformedness not confirmed')
    need(re.search(r'^\s*'+TARGET+r' \(exists-trace\): verified \(\d+ steps\)',log,re.M), 'replay result missing')
    need('RESOURCE_GUARD_OK:' in log and not re.search(r'wellformedness checks? failed|invalid proof step', log, re.I), 'replay not clean')
    search_log = text(evidence/'SEQDFS-s.log')
    need(re.search(r'^\s*'+TARGET+r' \(exists-trace\): verified \(\d+ steps\)',search_log,re.M), 'search result missing')
    need(re.search(r'^analyzed: .*[/]restricted\.spthy$', search_log, re.M), 'search input not confirmed')
    need(re.search(r'^\s*output:\s+.*[/]SEQDFS-s\.proof\.spthy$', search_log, re.M), 'search output not confirmed')
    need(re.search(r'^analyzed: .*[/]SEQDFS-s\.proof\.spthy$', log, re.M), 'replay input not confirmed')
    need(re.search(r'^\s*output:\s+.*[/]rechecked\.spthy$', log, re.M), 'replay output not confirmed')
    # This is an evidence linkage, not an independent proof-file checker.
    subprocess.run(['python3',str(evidence/'runner.py'),'--check-projection',str(evidence/'original.spthy'),str(evidence/'restricted.spthy')],check=True)
    print('EXISTING_TAMARIN_EVIDENCE_OK (saved search + replay; saturation warning retained)',flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--evidence',type=Path)
    p.add_argument('--replay',type=Path)
    p.add_argument('--lean',default='lean',help='installed Lean executable (use existing lab toolchain)')
    a=p.parse_args()
    need(socket.gethostname().split('.')[0]=='mbox-sequrity-lab','wrong host')
    lab=Path.home()/'mbox-rc2-formal'
    root=lab/'results/logs'
    work=lab/'noise-control-bridge-v1'
    e=(a.evidence or root/DEFAULT_EVIDENCE).resolve()
    r=(a.replay or e/DEFAULT_REPLAY).resolve()
    src=work/'models/08_joint_noise_bind_resume.spthy'
    check_evidence(e,r,src)
    # Resolve Lean from the existing project/toolchain BEFORE changing cwd.
    lean=shutil.which(a.lean)
    if lean is None and a.lean == 'lean' and (Path.home()/'.elan/bin/lean').is_file():
        lean=str(Path.home()/'.elan/bin/lean')
    need(lean is not None,'Lean not found; use the existing lab Lean executable')
    lean=str(Path(lean).absolute())
    # Elan proxy must use the same local toolchain as previous proof modules.
    toolchain_files=[work/'lean-toolchain',work/'lean/lean-toolchain',lab/'lean-toolchain']
    tc=next((x for x in toolchain_files if x.is_file()),None)
    out=Path(tempfile.mkdtemp(prefix='rc2-projection-formal-'+time.strftime('%Y%m%dT%H%M%SZ',time.gmtime())+'-',dir=root))
    print('EVIDENCE:',out,flush=True)
    if tc:
        shutil.copyfile(tc,out/'lean-toolchain')
    shutil.copyfile(HERE/'Projection.lean',out/'Projection.lean')
    shutil.copyfile(HERE/'run.py',out/'run.py')
    shutil.copyfile(HERE/'README.md',out/'README.md')
    shutil.copyfile(e/'original.spthy',out/'original.spthy')
    shutil.copyfile(e/'restricted.spthy',out/'restricted.spthy')
    shutil.copyfile(e/'projection.json',out/'previous-projection.json')
    for filename in ('SEQDFS-s.proof.spthy','SEQDFS-s.log','SEQDFS-s.command','tool-versions.txt','previous-status.tsv'):
        shutil.copyfile(e/filename,out/filename)
    for filename in ('rechecked.spthy','replay.log'):
        shutil.copyfile(r/filename,out/filename)
    shutil.copyfile(e/'runner.py',out/'restricted-search-runner.py')
    shutil.copyfile(HERE/'test_parser.py',out/'test_parser.py')
    (out/'Certificate.lean').write_text(certificate(text(out/'original.spthy'),text(out/'restricted.spthy')),encoding='utf-8')
    print('CERTIFICATE_GENERATED: 17 rules; exact target (8 events, 7 order relations, 2 disequalities, 3 absence conditions)',flush=True)
    (out/'tamarin-evidence.json').write_text(json.dumps({
        'original_sha256':sha(e/'original.spthy'),'restricted_sha256':sha(e/'restricted.spthy'),
        'search_proof_sha256':sha(e/'SEQDFS-s.proof.spthy'),'replay_proof_sha256':sha(r/'rechecked.spthy'),
        'search_log_sha256':sha(e/'SEQDFS-s.log'),'replay_log_sha256':sha(r/'replay.log'),
        'scope':'saved Tamarin proof replay; derivation checks successful; saturation limit reached',
        'evidence_directory':str(e),'replay_directory':str(r)},indent=2)+'\n')
    (out/'status.json').write_text(json.dumps({'status':'PENDING_LEAN_CHECKS'},indent=2)+'\n')
    (out/'lean-version.txt').write_text(subprocess.check_output([lean,'--version'],cwd=out,text=True,stderr=subprocess.STDOUT))
    # LEAN_PATH is set explicitly for our local module; stdlib still resolved
    # using the installed Lean toolchain. Treat warnings with sorry as failure.
    run_guarded(out,'generic',[lean,'-o','Projection.olean','Projection.lean'])
    print('GENERIC_MSR_PROJECTION_LEAN_OK',flush=True)
    body=run_guarded(out,'concrete',['env','LEAN_PATH='+str(out),lean,'-o','Certificate.olean','Certificate.lean'])
    checked_names=['multiplicity_erase','run_erase','instantiate_erase','observe_compact','ordered_observe',
                   'absent_observe','ambient_fixed_of_visible','transfer_exists','rc2_header','rc2_schema_projection','rc2_formula','rc2_goal','rc2_visible','rc2_reachability_transfer']
    allowed_axioms={'propext','Quot.sound','Classical.choice'}
    for n in checked_names:
        m=re.search(r"'MBoxProjection\."+n+r"' (does not depend on any axioms|depends on axioms: \[([^\]]*)\])",body)
        need(m is not None,'missing axiom report: '+n)
        actual=set(x.strip() for x in (m[2] or '').split(',') if x.strip())
        need(actual <= allowed_axioms, f'unexpected axioms in {n}: {actual-allowed_axioms}')
    print('CONCRETE_SCHEMA_AND_TARGET_LEAN_OK',flush=True)
    print('AXIOM_AUDIT_OK: standard Lean axioms only; no sorry/native_decide',flush=True)
    need(sha(src)==sha(e/'original.spthy')==sha(out/'original.spthy')==SOURCE_HASH and sha(e/'restricted.spthy')==sha(out/'restricted.spthy'), 'model changed during proof')
    (out/'status.json').write_text(json.dumps({'status':'VERIFIED_MSR_PROJECTION_WITH_CONCRETE_CERTIFICATE','original_sha256':SOURCE_HASH,'restricted_sha256':sha(out/'restricted.spthy'),'tamarin_replay_sha256':sha(r/'rechecked.spthy'),'scope':'existential target only; abstract shared Tamarin term evaluation and DY/Fresh interface; Python source parser and Tamarin binary remain trusted'},indent=2)+'\n')
    (out/'SHA256SUMS').write_text(''.join(f'{sha(f)}  {f.name}\n' for f in sorted(out.iterdir()) if f.is_file() and f.name!='SHA256SUMS'))
    print('REACHABILITY_TRANSFER_VERIFIED_IN_LEAN',flush=True)
    print('EVIDENCE:',out,flush=True)


if __name__=='__main__':
    try:
        main()
    except (ValueError,OSError,subprocess.SubprocessError) as exc:
        raise SystemExit('STOP: '+str(exc))
