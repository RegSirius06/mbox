#!/usr/bin/env python3
"""Check the pinned PSK/KDF invariant and RESUME origin in Lean 4.
No Tamarin search and no modification to the source theory or the repository.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import socket
import subprocess as sp
import tempfile

ORIGINAL = 'a056a77791e9783873087ff1fc76a041f874c4a1a76c47487eb2c9a2cc537429'
PARSER_GUARD = '7b800db28695c3d23bc268abb2e61ce0d298c1a155a8f45e5d6d75adf1b1c948'
HERE = Path(__file__).resolve().parent
SIG1 = {'h':'hash', 'fst':'fst', 'snd':'snd', 'inv':'inv'}
SIG2 = {n:n for n in ('mix','pskhash','expand','mac','senc','sdec','pair','exp','mult')}
TOKEN = re.compile(r"\s*('[^']*'|~?[A-Za-z][A-Za-z0-9_]*|[<>,()^*]|1)")
ID = r'[A-Za-z][A-Za-z0-9_]*'
LAB = Path.home()/'mbox-rc2-formal'
SOURCE = LAB/'noise-control-bridge-v1/models/08_joint_noise_bind_resume.spthy'
GUARD = Path.home()/'rc2-joint-fresh-sorts.py'
if not SOURCE.exists(): SOURCE = HERE/'inputs/original.spthy'
if not GUARD.exists(): GUARD = HERE/'inputs/guard.py'

MODULES = ('Algebra','Invariant','Message','Trace','Fresh','Origin','Marker',
           'Packet','Base','Rules','Authorization','Linear','Witness','Wire','ExactResume')
AXIOM_REPORTS = ('equations_sound','eval_subst','raw_guard_sound','allRulesSafe',
    'run_invariant','derived_not_known','psk_not_known','mix_not_known',
    'ephemeral_not_known','first_key_not_known','born_slots','authorization_source',
    'Target.all_local','Target.invariant','resume_origin','Linear.simulation',
    'joint_resume_authorization_origin','linear_kdf_origin','honest_authorization_reachable',
    'linear_authorization_reachable','Wire.simulation','Wire.send_requires_knowledge',
    'Wire.resume_indexed','Wire.valid_kdf_origin','Wire.kdf_at_send',
    'Wire.original_resume_authorization')


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load_guard(p):
    need(sha(p)==PARSER_GUARD, 'Use the original pinned rc2-joint-fresh-sorts.py')
    spec=importlib.util.spec_from_file_location('rc2guard',p)
    g=importlib.util.module_from_spec(spec); spec.loader.exec_module(g)
    return g


# Terms are immutable tuples; let expansion is exact and acyclic. Quoted
# constants and fresh/ordinary variables are different lexical tokens.
class Parser:
    def __init__(self,s,aliases):
        self.ts=[]; self.pos=0; self.aliases=aliases
        i=0
        while i<len(s):
            if not s[i:].strip(): break
            m=TOKEN.match(s,i)
            need(m is not None, 'Unsupported term token: '+repr(s[i:i+80]))
            self.ts.append(m[1]); i=m.end()
    def peek(self): return self.ts[self.pos] if self.pos<len(self.ts) else ''
    def take(self,expect=None):
        t=self.peek(); need(t and (expect is None or t==expect), f'Expected {expect}, got {t}')
        self.pos+=1; return t
    def parse(self):
        t=self.expr(0); need(not self.peek(),'Trailing term tokens: '+str(self.ts[self.pos:])); return t
    def expr(self,prec):
        t=self.take()
        if t=='<':
            xs=[self.expr(0)]
            while self.peek()==',': self.take(','); xs.append(self.expr(0))
            self.take('>'); need(len(xs)>=2,'Tuple needs two elements')
            a=xs[-1]
            for x in reversed(xs[:-1]): a=('b','pair',x,a)
        elif t=='(':
            a=self.expr(0); self.take(')')
        elif t.startswith("'"):
            a=('p',t[1:-1])
        elif t=='1': a=('unit',)
        elif t=='DH_neutral': a=('neutral',)
        elif self.peek()=='(':
            self.take('('); xs=[self.expr(0)]
            while self.peek()==',': self.take(','); xs.append(self.expr(0))
            self.take(')')
            if t in SIG1 and len(xs)==1: a=('u',SIG1[t],xs[0])
            elif t in SIG2 and len(xs)==2: a=('b',SIG2[t],*xs)
            else: raise ValueError('Unknown function/arity: '+t)
        else:
            need(re.fullmatch(r'~?'+ID,t) is not None,'Bad variable: '+t)
            a=self.aliases.get(t,('v',t))
        while self.peek() in ('^','*'):
            q=self.peek(); priority=2 if q=='^' else 1
            if priority<prec: break
            self.take(); a=('b','exp' if q=='^' else 'mult',a,self.expr(priority+1))
        return a


def parse_term(s,aliases=None): return Parser(s,aliases or {}).parse()


def let_env(ctx):
    if not ctx: return {}
    need(ctx.startswith('let ') and re.search(r'\bin$',ctx),'Invalid let block')
    src=ctx[4:ctx.rindex('in')]
    ms=list(re.finditer(r'(?m)^\s*('+ID+r')\s*=\s*',src))
    need(ms and not src[:ms[0].start()].strip(),'Invalid let assignments')
    env={}
    for i,m in enumerate(ms):
        need(m[1] not in env,'Duplicate alias '+m[1])
        tail=ms[i+1].start() if i+1<len(ms) else len(src)
        env[m[1]]=parse_term(src[m.end():tail],env)
    # No forward aliases or accidental cycles can survive as variables.
    for n,t in env.items(): need(not (variables(t)&set(env)),'Unexpanded alias '+n)
    return env


def variables(t):
    if t[0]=='v': return {t[1]}
    if t[0]=='u': return variables(t[2])
    if t[0]=='b': return variables(t[2])|variables(t[3])
    return set()


def parse_rules(raw):
    result=[]
    for name,ctx,pre,act,post in raw:
        env=let_env(ctx)
        def facts(fs): return [(n,p,tuple(parse_term(x,env) for x in args)) for n,p,args in fs]
        a,b,c=map(facts,(pre,act,post))
        fresh=[]
        for n,p,ts in a:
            if n=='Fr':
                need(not p and len(ts)==1 and ts[0][0]=='v' and ts[0][1].startswith('~'),'Invalid Fr fact')
                fresh.append(ts[0][1])
        need(len(fresh)==len(set(fresh)),'Duplicate fresh slot')
        # Every fresh-sorted variable in this exact V1 input is allocated by
        # Fr in the same rule (not an inherited fresh annotation).
        used=set().union(*(variables(t) for _,_,ts in a+b+c for t in ts))
        need({v for v in used if v.startswith('~')}==set(fresh),'Unexpected fresh sort in '+name)
        need(not any(n in ('Fr','In') for n,_,_ in c),'Invalid conclusion')
        need(not any(n=='Out' for n,_,_ in a),'Invalid premise')
        result.append(dict(name=name,fresh=fresh,pre=a,actions=b,post=c))
    return result


def net(f):
    n,p,ts=f
    return ('Known' if n in ('In','Out') else n,False,ts)


def premises(r): return [net(f) for f in r['pre'] if f[0]!='Fr']
def conclusions(r): return [net(f) for f in r['post']]


def requirements(t):
    """Exact scalar Good equivalence for V1's protocol constructors only.
    Non-protocol destructor/group cases are checked in Algebra.lean, not
    optimistically approximated in this syntactic fixed-point inference.
    """
    kind=t[0]
    if kind=='v': return {t[1]}
    if kind in ('p','unit','neutral'): return set()
    if kind=='u' and t[1]=='hash': return set()
    if kind=='b':
        op=t[1]
        if op in ('mac','pskhash'): return set()
        if op in ('senc','exp'): return requirements(t[2])
        if op in ('pair','mix','expand'): return requirements(t[2])|requirements(t[3])
    raise ValueError('Unsupported protocol term in Good inference: '+str(t))


def guard_vars(r):
    return set(r['fresh'])-({'~p'} if r['name']=='Provision' else set())


def prevars(r,slots):
    xs=guard_vars(r)
    # In Lean this is DERIVED from the ServerCred disjunction plus the
    # no-selected-client-reveal guard; not an assumption of secrecy.
    if r['name']=='RevealPSK': xs.add('p')
    for n,_,ts in premises(r):
        for i,t in enumerate(ts):
            if (n,i) in slots: xs |= requirements(t)
    return xs


def infer(rules):
    arities={'Known':1}
    for r in rules:
        for n,_,ts in premises(r)+conclusions(r):
            need(n not in arities or arities[n]==len(ts),'Arity conflict '+n)
            arities[n]=len(ts)
    # Exact provenance shape used by the target-owner guard. These checks
    # fail closed if the input changes. Lean checks the same finite data.
    prod=[(r,f) for r in rules for f in r['post'] if f[0]=='ServerCred']
    need(len(prod)==1 and prod[0][0]['name']=='Provision','ServerCred provenance')
    pr,f=prod[0]; need(f[2]==(('v','~c'),('v','s'),('v','~p'),('v','~ident')),'Unexpected PSK owner fields')
    need({'~c','~p','~ident'}<=set(pr['fresh']),'Provision lacks fresh owner/PSK')
    rr=next(r for r in rules if r['name']=='RevealPSK')
    need(rr['pre']==[('ServerCred',True,(('v','c'),('v','s'),('v','p'),('v','ident')))] and
         rr['actions']==[('RevealPSK',False,(('v','c'),))] and rr['post']==[('Out',False,(('v','p'),))], 'Reveal provenance shape')
    slots={(n,i) for n,a in arities.items() for i in range(a)}
    total=len(slots); rounds=0
    while True:
        bad=set()
        for r in rules:
            allowed=prevars(r,slots)
            for n,_,ts in conclusions(r):
                for i,t in enumerate(ts):
                    if (n,i) in slots and not requirements(t)<=allowed: bad.add((n,i))
        if not bad: break
        need(('Known',0) not in bad,'Network invariant does not hold')
        slots-=bad; rounds+=1
    need(('Known',0) in slots and ('ServerCred',2) not in slots and ('Cred',2) not in slots,'Wrong secret/nonsecret distinction')
    cert=[]
    for r in rules:
        av=prevars(r,slots)
        obligations=[]
        for n,_,ts in conclusions(r):
            for i,t in enumerate(ts):
                if (n,i) in slots:
                    req=requirements(t); need(req<=av,'Local obligation failed')
                    obligations.append(dict(fact=n,slot=i+1,variables=sorted(req)))
        cert.append(dict(rule=r['name'],guard_variables=sorted(guard_vars(r)),known_good_variables=sorted(av),obligations=obligations))
    masks={n:[(n,i) in slots for i in range(a)] for n,a in sorted(arities.items())}
    return masks,dict(total_slots=total,good_slots=len(slots),rounds=rounds,rule_checks=cert,
        rule_count=len(rules),freshness_scope='selected PSK allocated only in Provision.~p, same fresh client; no RevealPSK of selected client before observation')


def lstr(s): return json.dumps(s,ensure_ascii=False)
def llist(xs): return '['+', '.join(xs)+']'


def lterm(t):
    k=t[0]
    if k=='v': return '(.name '+lstr(t[1])+')'
    if k=='p': return '(.pub '+lstr(t[1])+')'
    if k in ('unit','neutral'): return '.'+k
    if k=='u': return f'(.unary .{t[1]} {lterm(t[2])})'
    if k=='b': return f'(.binary .{t[1]} {lterm(t[2])} {lterm(t[3])})'
    raise ValueError(t)


def lfact(f):
    n,p,ts=f
    return '⟨'+lstr(n)+', '+str(p).lower()+', '+llist(map(lterm,ts))+'⟩'


def extract_vars(term, proof):
    """Produce Lean derivations of Good variables from one good term."""
    k=term[0]
    if k=='v': return {term[1]:proof}
    if k in ('p','unit','neutral') or k=='u' or term[1] in ('mac','pskhash'): return {}
    if term[1] in ('exp','senc'): return extract_vars(term[2],proof)
    if term[1] in ('pair','mix','expand'):
        a,b=term[2:]
        both=f'((pair_good (eval rho {lterm(a)}) (eval rho {lterm(b)})).mp ({proof}))'
        return {**extract_vars(a,both+'.1'),**extract_vars(b,both+'.2')}
    raise ValueError(term)


def prove_good(term, known):
    k=term[0]
    if k=='v': return known[term[1]]
    if k in ('p','unit','neutral') or k=='u' or term[1] in ('mac','pskhash'): return 'good_zero'
    if term[1] in ('senc','exp'): return prove_good(term[2],known)
    if term[1] in ('pair','mix','expand'):
        a,b=term[2:]
        return f'((pair_good (eval rho {lterm(a)}) (eval rho {lterm(b)})).mpr ⟨{prove_good(a,known)}, {prove_good(b,known)}⟩)'
    raise ValueError(term)


def and_list(proofs):
    result='True.intro'
    for p in reversed(proofs): result=f'⟨{p}, {result}⟩'
    return result


def local_proof(tag,r,masks):
    lines=[f'theorem {tag}_safe : RuleSafe {tag} := by','  intro rho hg hp']
    known={}
    def add(v,proof):
        if v not in known:
            h='g'+str(len(known)); known[v]=h
            lines.append(f'  have {h} : Good (rho {lstr(v)}) := {proof}')
    for v in sorted(guard_vars(r)):
        add(v,f'hg.1 {lstr(v)} (by decide)')
    for i,(n,_,ts) in enumerate(premises(r)):
        hfact='hp'+'.2'*i+'.1'
        selected=[t for use,t in zip(masks[n],ts) if use]
        for j,t in enumerate(selected):
            hs=f'hs{i}_{j}'
            lines.append(f'  have {hs} : Good (eval rho {lterm(t)}) := {hfact}.1'+'.2'*j+'.1')
            for v,proof in sorted(extract_vars(t,hs).items()): add(v,proof)
        if r['name']=='RevealPSK' and n=='ServerCred':
            lines.append('  have noOwner : rho "c" ≠ owner := hg.2.2')
            lines.append(f'  have relation : Good (rho "p") ∨ rho "c" = owner := {hfact}.2')
            h='g'+str(len(known)); known['p']=h
            lines.append(f'''  have {h} : Good (rho "p") := by
    rcases relation with ok | eq
    · exact ok
    · exact False.elim (noOwner eq)''')
    if r['name']=='Provision':
        lines.append('  have ownerLink : Good (rho "~p") ∨ rho "~c" = owner := hg.2.1')
    posts=[]
    for n,_,ts in conclusions(r):
        args=[prove_good(t,known) for use,t in zip(masks[n],ts) if use]
        posts.append(f'⟨{and_list(args)}, '+('ownerLink' if n=='ServerCred' else 'True.intro')+'⟩')
    lines.append('  exact '+and_list(posts))
    return '\n'.join(lines)+'\n'


def generate(rules,masks):
    out=[(HERE/'ModelPrefix.lean').read_text()]
    out.append('def mask (tag : String) : List Bool :=\n  match tag with')
    for n,ms in masks.items(): out.append('  | '+lstr(n)+' => '+llist(str(x).lower() for x in ms))
    out.append('  | _ => []\n')
    out.append((HERE/'ModelMiddle.lean').read_text())
    for i,r in enumerate(rules):
        tag=f'r{i:02d}'
        out.append(f'def {tag} : RuleSchema := {{\n  label := {lstr(r["name"])}\n  fresh := {llist(map(lstr,r["fresh"]))}')
        for field in ('pre','actions','post'):
            out.append('  '+field+' := '+llist(map(lfact,r[field])))
        out.append('}\n')
        # Generate proof terms by recursively projecting the verified invariant.
        # Lean checks them against the actual instantiated premise/conclusion data.
        out.append(local_proof(tag,r,masks))
    names=[f'r{i:02d}' for i in range(len(rules))]
    out.append('def rules : List RuleSchema := '+llist(names))
    out.append('''
-- Finite source/provenance checks, over the actual generated rule data.
theorem exact_schema_count : rules.length = 17 := by decide

theorem server_cred_producer :
    (rules.filter fun r => r.post.any fun f => f.tag == "ServerCred").map (·.label) = ["Provision"] := by decide

theorem target_fresh_slot : r01.fresh = ["~c", "~p", "~ident"] := by decide

theorem allRulesSafe : ∀ r ∈ rules, RuleSafe r := by
  intro r hr
  simp only [rules,List.mem_cons,List.not_mem_nil,or_false] at hr''')
    out.append('  rcases hr with '+' | '.join(['he']*len(names)))
    for n in names: out.append('  · subst r\n    exact '+n+'_safe')
    out.append((HERE/'ModelSuffix.lean').read_text())
    return '\n'.join(out)+'\n'


def write_manifest(d):
    (d/'SHA256SUMS').write_text(''.join(f'{sha(p)}  {p.relative_to(d)}\n' for p in sorted(d.rglob('*')) if p.is_file() and p.name!='SHA256SUMS' and p.suffix!='.olean'))


def audit(log):
    for name in AXIOM_REPORTS:
        lines=re.findall(r"(?m)^'MBoxPSK\."+re.escape(name)+r"' (.*)$",log)
        if len(lines)!=1: return False
        text=lines[0]
        if text=='does not depend on any axioms': continue
        m=re.fullmatch(r'depends on axioms: \[(.*)\]',text)
        if not m or not set(m[1].split(', '))<={'propext','Quot.sound','Classical.choice'}: return False
    return not re.search(r'\bsorryAx\b|\bnative_decide\b|declaration uses .sorry.',log,re.I)


def verify(j,lean,run_job,status):
    logs=[]
    for mod in MODULES:
        phase=mod.lower()
        target=j/(mod+'.olean')
        need(not target.exists(), 'Refusing stale build: '+str(target))
        cmd=['env','LEAN_PATH='+str(j),lean,'-j2','-o',target,j/(mod+'.lean')]
        rc,secs,log=run_job(j,phase,180,cmd)
        logs.append(log)
        ok=(rc==0 and target.is_file() and
            not re.search(r'\bsorryAx\b|\bnative_decide\b|declaration uses .sorry.|\berror:',log,re.I))
        status.append((phase,rc,secs,'COMPILED' if ok else 'REVIEW_REQUIRED'))
        if not ok:
            print(log[-9000:],flush=True)
            print('STOP: Lean verification failed in',mod,flush=True)
            return 1
        print(mod,'OK',secs,'s',flush=True)
    reports='\n'.join(logs)
    (j/'axioms.txt').write_text('\n'.join(line for line in reports.splitlines()
                                          if line.startswith("'MBoxPSK."))+'\n')
    ok=audit(reports)
    status.append(('axioms',0 if ok else 1,0,'PASS' if ok else 'REVIEW_REQUIRED'))
    if not ok:
        print('STOP: incomplete or unexpected axiom report',j/'axioms.txt',flush=True)
        return 1
    print('LEAN_GUARDED_PSK_KDF_INVARIANT_OK', flush=True)
    print('LEAN_LINEAR_KDF_ORIGIN_OK', flush=True)
    print('LEAN_RC2_RESUME_ORIGIN_OK: linear execution and honest witness,',
          len(AXIOM_REPORTS),'axiom reports checked',flush=True)
    print('LEAN_EXPLICIT_MSR_RESUME_FORMULA_OK',flush=True)
    print('SCOPE: Lean explicit wire/MSR semantics, KU/KD merged; parser and correspondence to Tamarin kernel remain trusted. No Go refinement claimed.',flush=True)
    return 0


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--original',type=Path,default=SOURCE)
    p.add_argument('--guard',type=Path,default=GUARD)
    p.add_argument('--output',type=Path)
    p.add_argument('--prepare-only',action='store_true')
    p.add_argument('--lean',default='lean')
    args=p.parse_args()
    need(sha(args.original)==ORIGINAL,'Original model hash mismatch')
    g=load_guard(args.guard)
    _,_,raw,lm=g.split_original(args.original.read_text())
    rules=parse_rules(raw); masks,cert=infer(rules)
    if args.output:
        d=args.output.resolve(); d.mkdir(parents=True,exist_ok=False)
    else:
        logs=LAB/'results/logs'
        logs.mkdir(exist_ok=True,parents=True)
        d=Path(tempfile.mkdtemp(prefix='rc2-lean-wire-bridge-v3.2-',dir=logs))
    print('EVIDENCE:',d,flush=True)
    print('MODEL:',args.original,ORIGINAL,flush=True)
    for file in (['ModelPrefix.lean','ModelMiddle.lean','ModelSuffix.lean','run.py','README.md','test_invariant.py','source_formula.py','test_source_formula.py'] +
                 [name+'.lean' for name in MODULES if name not in ('Invariant','ExactResume')]):
        shutil.copyfile(HERE/file,d/file)
    (d/'inputs').mkdir()
    shutil.copyfile(args.original,d/'inputs/original.spthy')
    shutil.copyfile(args.guard,d/'inputs/guard.py')
    (d/'Invariant.lean').write_text(generate(rules,masks))
    from source_formula import generate as generate_formula
    need(lm['joint_resume_authorization_origin'][0]=='all-traces','Unexpected authorization quantifier')
    (d/'ExactResume.lean').write_text(generate_formula(lm['joint_resume_authorization_origin'][1]))
    cert.update(masks=masks, original_sha256=ORIGINAL, formula_names=list(lm),
                source_goal=lm['joint_resume_authorization_origin'][1],
                scope='Lean symbolic history and linear multiset model; original Tamarin replay and parser correspondence not certified')
    (d/'certificate.json').write_text(json.dumps(cert,indent=2)+'\n')
    print('SCHEMAS_AND_FIXED_POINT:',len(rules),'rules;',cert['good_slots'],'/',cert['total_slots'],'safe slots;',cert['rounds'],'rounds',flush=True)
    print('NETWORK_GOOD_INVARIANT_GENERATED; all public algebra operations retained; no new Tamarin search',flush=True)
    if args.prepare_only:
        write_manifest(d)
        print('PREPARED_ONLY: Lean not run',flush=True)
        return 0
    need(socket.gethostname().split('.')[0]=='mbox-sequrity-lab','WRONG_HOST')
    lean=shutil.which(args.lean)
    if lean is None and args.lean=='lean' and (Path.home()/'.elan/bin/lean').is_file(): lean=str(Path.home()/'.elan/bin/lean')
    need(lean is not None,'LEAN_NOT_FOUND')
    lean=str(Path(lean).absolute())
    tc=next((x for x in (args.original.parent.parent/'lean-toolchain',args.original.parent.parent/'lean/lean-toolchain',args.original.parent.parent.parent/'lean-toolchain',Path.home()/'rc2-projection-formal-v1/lean-toolchain') if x.is_file()),None)
    if tc: shutil.copyfile(tc,d/'lean-toolchain')
    with (d/'lean-version.txt').open('w') as f: sp.run([lean,'--version'],cwd=d,stdout=f,stderr=sp.STDOUT,check=True,timeout=30)
    print((d/'lean-version.txt').read_text().strip(),flush=True)
    # Reuse known, fail-closed cgroup guard. Jobs are strictly sequential.
    g.CPUS=2; g.RAM=4
    j=d/'lean'; j.mkdir()
    if tc: shutil.copyfile(tc,j/'lean-toolchain')
    for mod in MODULES:
        shutil.copyfile(d/(mod+'.lean'), j/(mod+'.lean'))
    status=[]
    try:
        return verify(j,lean,g.run_job,status)
    finally:
        (d/'status.tsv').write_text('phase\texit\tseconds\tstatus\n'+''.join('\t'.join(map(str,row))+'\n' for row in status))
        write_manifest(d); print('EVIDENCE:',d,flush=True)


if __name__=='__main__': raise SystemExit(main())
