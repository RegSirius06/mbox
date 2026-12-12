#!/usr/bin/env python3
"""MBox RC2 lab: automatic authorization proof on the full transition system.
Only one observation-only action is added. No trace restrictions, shadow
messages, extra premises, conclusions, axioms, or hand-written proof steps.
Each reusable lemma is searched and replayed before its successors run.
"""
import argparse
import difflib
import hashlib
import json
from pathlib import Path
import re
import shlex
import shutil
import socket
import subprocess
import sys
import tempfile
import time

EXPECTED = 'a056a77791e9783873087ff1fc76a041f874c4a1a76c47487eb2c9a2cc537429'
TARGET = 'joint_resume_authorization_origin'
REACH = 'joint_honest_resume_reachable'
A = 'joint_aux_authorized_received_mac'
B = 'joint_aux_received_mac_origin'
EVENT = 'JointResumeInput'
ANCHOR = '      ServerResumeHandshakeComplete(c,root,~sid2,xpub,hf2,carrierKey2,upKey2,downKey2) ]->'
OBSERVATION = '      JointResumeInput(c,root,xpub,proof),\n'
MAC = "mac(rk,<'MBOX/MBD3/LOCAL-BINDING/v1-NUL','carrier-resume-v2','NUL',root,ep>)"
OLD_EVENT = 'ResumeAuthorized(c,root,ep,rk)@i'
NEW_EVENT = f'{EVENT}(c,root,ep,{MAC})'
BASE = ('joint_server_root_chain', 'joint_client_root_chain',
        'joint_registered_output_scope', 'joint_registered_key_families_disjoint',
        'joint_matching_bind_has_matching_noise')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parts(text):
    first = re.search(r'(?m)^lemma ', text)
    require(first is not None, 'missing original lemmas')
    prefix = text[:first.start()]
    pat = r'(?ms)^lemma ' + TARGET + r' \[reuse\]:\s*all-traces\s*"([^"]+)"'
    found = list(re.finditer(pat, text))
    require(len(found) == 1, 'missing or duplicated original target')
    formula = found[0][1]
    require(formula.count(OLD_EVENT) == 1 and OLD_EVENT + ' ==>' in formula,
            'unexpected target antecedent')
    return prefix, found[0][0], formula


def lemmas(formula):
    # A: pure state ancestry (PendingResume -> ServerAuthorizeResume).
    # B: identical compromise alternatives, but at the actual MAC reception.
    # mac is a free function in the original theory, not a reducible symbol.
    a = f'''lemma {A} [reuse]:
  all-traces
  "All c root ep rk #i. {OLD_EVENT} ==>
    Ex #h. {NEW_EVENT}@h & #h < #i"'''
    b = f'''lemma {B} [reuse]:
  all-traces
  "{formula.replace(OLD_EVENT, NEW_EVENT + '@i', 1)}"'''
    return a, b


def generate(original):
    prefix, target, formula = parts(original)
    require(EVENT not in original and A not in original and B not in original,
            'auxiliary symbols already exist')
    require(prefix.count(ANCHOR) == 1, 'unexpected server observation anchor')
    require('rule ServerResumeHandshake:' in prefix and 'rule ServerAuthorizeResume:' in prefix,
            'missing expected rules')
    a, b = lemmas(formula)
    return prefix.replace(ANCHOR, OBSERVATION + ANCHOR, 1) + a + '\n\n' + b + '\n\n' + target + '\n\nend\n'


def verify_observation(original, generated):
    prefix, target, formula = parts(original)
    first = re.search(r'(?m)^lemma ', generated)
    require(first is not None, 'missing generated lemmas')
    gp = generated[:first.start()]
    a, b = lemmas(formula)
    require(generated[first.start():] == a + '\n\n' + b + '\n\n' + target + '\n\nend\n',
            'unexpected or modified formulas')
    require(gp.count(OBSERVATION) == 1 and gp.count(EVENT) == 1,
            'not exactly one observation')
    # Check location inside the action list of the expected rule.
    lo = gp.index('rule ServerResumeHandshake:')
    hi = gp.index('rule ServerAuthorizeResume:')
    block = gp[lo:hi]
    require('--[' in block and ']->' in block and OBSERVATION in block,
            'observation outside expected rule')
    pos = block.index(OBSERVATION)
    require(block.index('--[') < pos < block.index(']->'),
            'observation outside action list')
    require(gp.replace(OBSERVATION, '', 1) == prefix,
            'erasing observation does not restore original rules/header byte-for-byte')
    count = len(re.findall(r'(?m)^rule ', prefix))
    require(count == 17, 'not the 17-rule joint model')
    require(not re.search(r'(?m)^\s*(restriction|axiom)\s', gp),
            'unexpected restriction/axiom')
    return dict(status='OBSERVATIONAL_EXTENSION_CHECKED', original_rules=count,
                added_action_facts=1, added_premises=0, added_conclusions=0,
                added_restrictions=0, original_target_unchanged=True,
                scope='all original executions preserved; syntactic action-only extension; not a Lean semantics proof',
                proof_order=[A, B, TARGET], prior_base_lemmas_imported=0)


def result(text, lemma, kind='all-traces'):
    matches = re.findall(r'^\s*' + re.escape(lemma) + r'\s*\(' + kind +
                         r'\):\s*(verified|falsified|analysis incomplete)\b', text, re.M)
    return matches[-1] if matches else 'missing'


def clean_wellformed(proof_text, log):
    return ('All wellformedness checks were successful.' in proof_text and
            not re.search(r'wellformedness checks? failed|invalid proof step',
                          proof_text + '\n' + log, re.I))


def check_previous(root):
    old = root / 'rc2-joint-noise-v1/20261211T231222.156885Z'
    require(sha(old / 'model.spthy') == EXPECTED, 'base model mismatch')
    rows = (old / 'status.tsv').read_text().splitlines()
    for name in BASE:
        require(any(len(f := line.split('\t')) >= 5 and
                    f[:3] == [name, 'VERIFIED', '0'] and f[4] == EXPECTED
                    for line in rows), 'missing base status: ' + name)
        require(result((old / (name + '.log')).read_text(errors='replace'), name) == 'verified',
                'missing base result: ' + name)
    print('BASE_EVIDENCE_OK: 5/5 (not imported into this proof)', flush=True)
    rd = root / 'rc2-joint-restricted-20261212T102842Z-on_9y62f'
    replay = rd / 'replay-yqimKP'
    require(sha(rd / 'original.spthy') == EXPECTED, 'reachability original model mismatch')
    for directory, manifest in ((rd, 'inputs.sha256'), (replay, 'proof.sha256')):
        subprocess.run(['sha256sum', '-c', manifest], cwd=directory, check=True)
    require(sha(rd / 'SEQDFS-s.proof.spthy') ==
            '18ffe73362f52e624b963de616746d470f2b686a78512aaa14e53fd9dced1a80',
            'reachability initial proof mismatch')
    rlog = (replay / 'replay.log').read_text(errors='replace')
    rpt = (replay / 'rechecked.spthy').read_text(errors='replace')
    require(result(rlog, REACH, 'exists-trace') == 'verified' and clean_wellformed(rpt, rlog),
            'reachability replay not verified with clean wellformedness')
    projection = subprocess.run([sys.executable, str(rd / 'runner.py'), '--check-projection',
                                 str(rd / 'original.spthy'), str(rd / 'restricted.spthy')],
                                check=True, capture_output=True, text=True)
    proj = json.loads(projection.stdout)
    require(proj.get('status') == 'PROJECTION_CHECKED' and proj.get('same_target_formula') is True,
            'reachability projection not confirmed')
    print('REACHABILITY_EVIDENCE_OK: verified via checked submodel projection (not a premise here)', flush=True)
    return dict(base_status=str(old / 'status.tsv'), base_status_sha256=sha(old / 'status.tsv'),
                reachability_scope='exists-trace via checked syntactic projection',
                reachability_replay=str(replay / 'rechecked.spthy'),
                reachability_replay_sha256=sha(replay / 'rechecked.spthy'),
                reachability_log_sha256=sha(replay / 'replay.log'),
                reachability_saturation_limit_reached='Saturation aborted' in rlog)


GUARD = r'''
set -euo pipefail
fail() { echo RESOURCE_GUARD_FAILED >&2; exit 98; }
rel=$(awk -F: '$1=="0"{print $3}' /proc/self/cgroup)
[[ -n "$rel" ]] || fail
cg="/sys/fs/cgroup$rel"
m=$(cat "$cg/memory.max"); s=$(cat "$cg/memory.swap.max")
read -r q p <"$cg/cpu.max"
[[ "$m" =~ ^[0-9]+$ && "$s" == 0 && "$q" =~ ^[0-9]+$ && "$p" =~ ^[0-9]+$ ]] || fail
(( m > 0 && m <= 34359738368 && q > 0 && p > 0 && q <= 2*p )) || fail
echo "RESOURCE_GUARD_OK: $m $s $q $p"
exec timeout --signal=TERM --kill-after=15s 900s "$@"
'''


def guarded(directory, tag, args):
    unit = 'mbox-auth-' + directory.name.split('-')[-1] + '-' + tag
    cmd = ['systemd-run', '--user', '--scope', '--quiet', '--unit=' + unit,
           '-p', 'MemoryMax=32G', '-p', 'MemorySwapMax=0', '-p', 'CPUQuota=200%',
           'bash', '-c', GUARD, '_', *map(str, args)]
    (directory / (tag + '.command')).write_text(shlex.join(cmd) + '\n')
    t0 = time.monotonic()
    log = directory / (tag + '.log')
    try:
        with log.open('wb') as out:
            rc = subprocess.run(cmd, stdout=out, stderr=subprocess.STDOUT, cwd=directory).returncode
    finally:
        subprocess.run(['systemctl', '--user', 'stop', unit + '.scope'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    txt = log.read_text(errors='replace')
    require(re.search(r'^RESOURCE_GUARD_OK: ', txt, re.M), 'resource guard not confirmed: ' + str(log))
    return rc, round(time.monotonic() - t0, 2), txt


def status(directory, name, phase, rc, elapsed, state):
    line = f'{name}\t{phase}\t{rc}\t{elapsed}\t{state}'
    with (directory / 'status.tsv').open('a') as f:
        f.write(line + '\n')
    print(line, flush=True)


def run():
    require(socket.gethostname().split('.')[0] == 'mbox-sequrity-lab', 'WRONG_HOST')
    lab = Path.home() / 'mbox-rc2-formal'
    source = lab / 'noise-control-bridge-v1/models/08_joint_noise_bind_resume.spthy'
    require(sha(source) == EXPECTED, 'ORIGINAL_MODEL_HASH_MISMATCH')
    original = source.read_bytes().decode('utf-8')
    root = lab / 'results/logs'
    checkpoint = check_previous(root)
    tamarin = shutil.which('tamarin-prover')
    require(tamarin is not None, 'TAMARIN_NOT_FOUND')
    tamarin = str(Path(tamarin).resolve())
    stamp = time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())
    directory = Path(tempfile.mkdtemp(prefix='rc2-joint-authorization-' + stamp + '-', dir=root))
    print('EVIDENCE:', directory, flush=True)
    orig = directory / 'original.spthy'
    model = directory / 'observed.spthy'
    shutil.copyfile(source, orig)
    shutil.copyfile(__file__, directory / 'runner.py')
    model.write_text(generate(original), encoding='utf-8')
    report = verify_observation(original, model.read_bytes().decode('utf-8'))
    report.update(original_sha256=sha(orig), observed_sha256=sha(model))
    (directory / 'observation.json').write_text(json.dumps(report, indent=2) + '\n')
    (directory / 'previous-evidence.json').write_text(json.dumps(checkpoint, indent=2) + '\n')
    (directory / 'observation.diff').write_text(''.join(difflib.unified_diff(
        original.splitlines(keepends=True), model.read_text().splitlines(keepends=True),
        fromfile='original.spthy', tofile='observed.spthy')))
    with (directory / 'tool-versions.txt').open('w') as f:
        subprocess.run([tamarin, '--version'], stdout=f, stderr=subprocess.STDOUT, check=True)
        f.write('tamarin_sha256=' + sha(Path(tamarin)) + '\npython=' + sys.version + '\n')
    (directory / 'inputs.sha256').write_text(''.join(f'{sha(directory / n)}  {n}\n' for n in
        ('original.spthy', 'observed.spthy', 'runner.py', 'observation.json', 'previous-evidence.json')))
    (directory / 'status.tsv').write_text('lemma\tphase\texit\tseconds\tstatus\n')
    print('OBSERVATIONAL_EXTENSION_CHECKED: 17/17 rules; one action only; no trace restriction', flush=True)
    print('PROOF_SCOPE: full unbounded model; previous lemmas not imported; target unchanged', flush=True)
    common = ['--derivcheck-timeout=300', '--saturation=5']
    rts = ['+RTS', '-N2', '-RTS']
    verified = []
    current = model
    observed_hash = sha(model)
    hashes = []
    for index, name in enumerate((A, B, TARGET), 1):
        tag = f'{index:02d}'
        proof = directory / (tag + '.proof.spthy')
        checked = directory / (tag + '.rechecked.spthy')
        ih = sha(current)
        print(f'=== AUTO SEARCH: {name} ===', flush=True)
        rc, elapsed, log = guarded(directory, tag + '-search',
            [tamarin, current, '--prove=' + name, '--stop-on-trace=SEQDFS', '--heuristic=s',
             *common, '--output=' + str(proof), *rts])
        require(sha(current) == ih and sha(source) == sha(orig) == EXPECTED and sha(model) == observed_hash,
                'input changed during search')
        if rc != 0 or not proof.is_file() or result(log, name) != 'verified':
            state = ('TIMEOUT' if rc == 124 else 'KILLED_OR_FORCED_TIMEOUT' if rc in (137, -9)
                     else 'FALSIFIED_REPORTED' if result(log, name) == 'falsified' else 'NOT_VERIFIED')
            status(directory, name, 'search', rc, elapsed, state)
            print('\n'.join(log.splitlines()[-18:]), flush=True)
            print('STOP: later lemmas will NOT use this unverified result. EVIDENCE:', directory, flush=True)
            return 1
        status(directory, name, 'search', rc, elapsed, 'VERIFIED_REPORTED')
        ph = sha(proof)
        print(f'=== REPLAY: {name} (without --prove) ===', flush=True)
        rr, rt, rlog = guarded(directory, tag + '-replay',
            [tamarin, proof, *common, '--output=' + str(checked), *rts])
        require(sha(proof) == ph and sha(current) == ih and sha(source) == EXPECTED and sha(model) == observed_hash,
                'input or proof changed during replay')
        all_needed = verified + [name]
        if (rr != 0 or not checked.is_file() or
            not all(result(rlog, n) == 'verified' for n in all_needed) or
            not clean_wellformed(checked.read_text(errors='replace'), rlog)):
            status(directory, name, 'replay', rr, rt, 'REPLAY_INCOMPLETE_OR_REVIEW_REQUIRED')
            print('\n'.join(rlog.splitlines()[-18:]), flush=True)
            print('STOP: no unverified lemma will be reused. EVIDENCE:', directory, flush=True)
            return 1
        status(directory, name, 'replay', rr, rt, 'REPLAY_VERIFIED')
        if 'Saturation aborted' in rlog:
            print('NOTE: saturation limit reached; recorded in replay log', flush=True)
        verified.append(name)
        hashes.extend((proof, checked, directory / (tag + '-search.log'), directory / (tag + '-replay.log')))
        (directory / 'proofs.sha256').write_text(''.join(f'{sha(p)}  {p.name}\n' for p in hashes))
        current = checked
    verify_observation(original, model.read_bytes().decode('utf-8'))
    print('AUTHORIZATION_VERIFIED_VIA_OBSERVATIONAL_EXTENSION: 3/3 including exact original target', flush=True)
    print('FINAL_PROOF:', current, flush=True)
    print('EVIDENCE:', directory, flush=True)
    return 0


def self_test():
    # Test the transform/negative guards on a small fixture; not a Tamarin test.
    prefix = 'theory Fixture\nbegin\nfunctions: mac/2\n' + ''.join(
        f'rule R{i}:\n  [ ] --> [ ]\n\n' for i in range(15))
    prefix += ('rule ServerResumeHandshake:\n  [ In(proof) ]\n  --[ Other(),\n' + ANCHOR +
               '\n  [ PendingResume(proof) ]\n\nrule ServerAuthorizeResume:\n'
               '  [ PendingResume(proof) ] --> [ ]\n\n')
    original = prefix + f'''lemma {TARGET} [reuse]:
  all-traces
  "All c root ep rk #i. {OLD_EVENT} ==>
      (Ex #j. ResumeProofIssued(c,root,ep,rk)@j & #j < #i)"

end
'''
    observed = generate(original)
    verify_observation(original, observed)
    for bad in (observed.replace('In(proof)', 'In(other)', 1),
                observed.replace('Other()', 'Other(), Extra()', 1),
                observed.replace('JointResumeInput(c,root,xpub,proof)', 'JointResumeInput(c,root,xpub,other)', 1),
                observed.replace('lemma ' + A, 'restriction ' + A, 1),
                observed.replace('ResumeProofIssued(c,root,ep,rk)@j', 'ResumeProofIssued(c,root,ep,rk)@i', 1)):
        try:
            verify_observation(original, bad)
        except ValueError:
            pass
        else:
            raise AssertionError('mutation accepted')
    assert result(f'  {TARGET} (all-traces): verified (3 steps)', TARGET) == 'verified'
    assert result(f'  {TARGET} (all-traces): analysis incomplete (1 steps)', TARGET) != 'verified'
    assert not clean_wellformed('All wellformedness checks were successful.', 'WARNING: 1 wellformedness check failed!')
    subprocess.run(['bash', '-n', '-c', GUARD], check=True)
    print('STATIC_SELF_TEST_OK: fixture projection, five negative mutations, status parsing, guard syntax')
    return 0


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--self-test', action='store_true')
    parser.add_argument('--check-observation', nargs=2, type=Path, metavar=('ORIGINAL', 'OBSERVED'))
    args = parser.parse_args()
    try:
        if args.self_test:
            sys.exit(self_test())
        if args.check_observation:
            a, b = args.check_observation
            require(sha(a) == EXPECTED, 'ORIGINAL_MODEL_HASH_MISMATCH')
            print(json.dumps(verify_observation(a.read_bytes().decode(), b.read_bytes().decode()), indent=2))
            sys.exit(0)
        sys.exit(run())
    except (ValueError, OSError, subprocess.SubprocessError) as e:
        print('STOP:', e, file=sys.stderr, flush=True)
        sys.exit(2)
