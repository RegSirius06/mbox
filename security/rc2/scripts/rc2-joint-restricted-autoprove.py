#!/usr/bin/env python3
"""Lab-only automatic exists-trace search; no hand-written witness or proof.

The generated theory is a syntactic trace underapproximation: original rules,
In/Out, equations, original action facts and the target formula are preserved.
Only auxiliary facts/actions, restrictions and search-priority annotations are
added; unrelated lemmas are omitted from this search theory. Erasing the
auxiliary facts/actions yields the original rule text. The generic projection
argument is not a Lean formalization of Tamarin's semantics.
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
TARGET = 'joint_honest_resume_reachable'
TAG = 'MBoxAutoUse'
WIRE = 'F_MBoxAutoWire'
# Allowed honest message sources, NOT a supplied witness, rule schedule or
# assignment of terms. Each shadow fact duplicates an existing network term.
ROUTES = (
    ('ClientOpen', 'ServerOpenHandshake'),
    ('RegisterInitialRoot', 'ClientComplete'),
    ('ClientBindProof', 'ServerBindProof'),
    ('ServerBindProof', 'ClientBindAccept'),
    ('ClientResumeOpen', 'ServerResumeHandshake'),
    ('RegisterResumeCandidate', 'ClientResumeComplete'),
)
REVEALS = ('RevealPSK', 'RevealStatic', 'RevealCarrierControlKey')
BASE_LEMMAS = (
    'joint_server_root_chain', 'joint_client_root_chain',
    'joint_registered_output_scope', 'joint_registered_key_families_disjoint',
    'joint_matching_bind_has_matching_noise',
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def split_rules(prefix):
    matches = list(re.finditer(r'(?m)^rule ([A-Za-z0-9_]+):', prefix))
    require(len(matches) == 17, f'expected 17 original rule blocks, got {len(matches)}')
    rules = {m.group(1): prefix[m.start():matches[i+1].start() if i+1 < len(matches) else len(prefix)]
             for i, m in enumerate(matches)}
    require(len(rules) == 17, 'duplicate rule name')
    return prefix[:matches[0].start()], rules


def target_text(text):
    matches = re.findall(r'(?ms)^lemma ' + TARGET + r':\s*exists-trace\s*"[^"]*"', text)
    require(len(matches) == 1, 'target not found uniquely as an exists-trace lemma')
    return matches[0]


def original_parts(text):
    m = re.search(r'(?m)^lemma ', text)
    require(m is not None, 'no lemmas in input')
    prefix = text[:m.start()]
    require(not re.search(r'(?m)^\s*(restriction|axiom)\s', prefix),
            'unexpected original restriction; generator is for this exact input only')
    require(TAG not in text and WIRE not in text and '[-,no_precomp]' not in text,
            'auxiliary names/annotations already present')
    split_rules(prefix)
    return prefix, target_text(text)


def fact_calls(text, name_pattern):
    """Return (start, end, argument) for matched calls, including nested terms.

    This is deliberately a small scanner for this fixed, SHA-pinned theory,
    not a general parser for the Tamarin language.
    """
    result = []
    for match in re.finditer(r'\b(?:' + name_pattern + r')\(', text):
        start = match.end()
        depth, quoted = 1, False
        for k in range(start, len(text)):
            char = text[k]
            if char == "'":
                quoted = not quoted
            elif not quoted:
                if char == '(':
                    depth += 1
                elif char == ')':
                    depth -= 1
                    if depth == 0:
                        result.append((match.start(), k+1, text[start:k]))
                        break
        else:
            raise ValueError('unbalanced fact: ' + match.group())
    return result


def add_wire(block, n, receiving):
    symbol = 'In' if receiving else 'Out'
    calls = fact_calls(block, symbol)
    if not receiving:
        # The two registration rules also publish the SID separately. Only
        # the tuple is the network message consumed by the receiving rule.
        calls = [call for call in calls if call[2].lstrip().startswith('<')]
    require(len(calls) == 1, f'expected one {symbol} network message in {block.splitlines()[0]}')
    _, end, message = calls[0]
    shadow = f'{WIRE}{n}({message})'
    if receiving:
        ann = '[no_precomp]'
        require(block[end:end+len(ann)] == ann, 'unexpected network premise annotation')
        return (block[:end] + '[-,no_precomp], ' + shadow + '[+,no_precomp]'
                + block[end+len(ann):])
    return block[:end] + ', ' + shadow + block[end:]


def add_tag(name, block):
    tag = f"{TAG}('{name}')"
    if '-->' in block:
        require(name == 'ProvisionOrigin' and block.count('-->') == 1, 'unexpected unlabeled rule')
        return block.replace('-->', f'--[ {tag} ]->', 1)
    require(block.count('--[') == 1 and block.count(']->') == 1, 'unexpected action list')
    end = block.index(']->')
    return block[:end] + ', ' + tag + block[end:]


def generate(original):
    prefix, target = original_parts(original)
    header, rules = split_rules(prefix)
    for n, (sender, receiver) in enumerate(ROUTES, 1):
        rules[sender] = add_wire(rules[sender], n, False)
        rules[receiver] = add_wire(rules[receiver], n, True)
    prefix = header + ''.join(add_tag(name, block) for name, block in rules.items())
    restrictions = (
        'restriction AutoAtMostOnePerRule:\n'
        f'  "All r #i #j. {TAG}(r)@i & {TAG}(r)@j ==> #i = #j"\n\n'
    )
    for name in REVEALS:
        restrictions += (f'restriction AutoNo{name}:\n'
                         f'  "not (Ex #i. {TAG}(\'{name}\')@i)"\n\n')
    return prefix + restrictions + target + '\n\nend\n'


def erase_wires(block):
    for start, end, _ in reversed(fact_calls(block, WIRE + r'[1-6]')):
        require(block[start-2:start] == ', ', 'wire is not an appended fact')
        if block[end:].startswith('[+,no_precomp]'):
            end += len('[+,no_precomp]')
        block = block[:start-2] + block[end:]
    return block


def verify_projection(original, restricted):
    """Check actual generated input, not a claim from the generator."""
    original_prefix, target = original_parts(original)
    m = re.search(r'(?m)^restriction AutoAtMostOnePerRule:', restricted)
    require(m is not None, 'missing restriction boundary')
    header, rules = split_rules(restricted[:m.start()])
    require(len(re.findall(r'(?m)^lemma ', restricted)) == 1, 'unexpected auxiliary lemma')
    require(target_text(restricted) == target, 'target formula changed')
    # No new rules, equations, facts in the base vocabulary, or assumptions.
    require(len(re.findall(r'(?m)^restriction ', restricted)) == 4, 'unexpected restrictions')
    require(not re.search(r'(?m)^\s*axiom\s', restricted), 'unexpected axiom')
    expected_suffix = ('restriction AutoAtMostOnePerRule:\n'
                       f'  "All r #i #j. {TAG}(r)@i & {TAG}(r)@j ==> #i = #j"\n\n')
    for name in REVEALS:
        expected_suffix += (f'restriction AutoNo{name}:\n'
                            f'  "not (Ex #i. {TAG}(\'{name}\')@i)"\n\n')
    require(restricted[m.start():] == expected_suffix + target + '\n\nend\n',
            'unexpected content after original rules')
    # Check every shadow fact occurs exactly twice, copying exactly an
    # original Out and In term in the corresponding rule, with no new term.
    for n, (sender, receiver) in enumerate(ROUTES, 1):
        name = f'{WIRE}{n}'
        total = 0
        for rule_name, block in rules.items():
            occurrences = fact_calls(block, name)
            if rule_name in (sender, receiver):
                require(len(occurrences) == 1, f'{name}: missing/duplicate in {rule_name}')
                start, end, arg = occurrences[0]
                is_in = rule_name == receiver
                original_fact = f'{"In" if is_in else "Out"}({arg})'
                previous = original_fact + ('[-,no_precomp]' if is_in else '') + ', '
                require(block[:start].endswith(previous), f'{name}: changed network message')
                if is_in:
                    require(block[end:].startswith('[+,no_precomp]'), 'wire premise annotation')
            else:
                require(not occurrences, f'{name}: unexpected occurrence in {rule_name}')
            total += len(occurrences)
        require(total == 2, f'{name}: wrong occurrence count')
    projected = [header]
    for name, block in rules.items():
        require(len(fact_calls(block, TAG)) == 1, f'missing/duplicate action tag: {name}')
        tag = f"{TAG}('{name}')"
        if name == 'ProvisionOrigin':
            token = f'--[ {tag} ]->'
            require(block.count(token) == 1, 'unexpected provisioning tag')
            block = block.replace(token, '-->', 1)
        else:
            token = ', ' + tag + ']->'
            require(block.count(token) == 1, 'tag outside end of action list')
            block = block.replace(token, ']->', 1)
        block = erase_wires(block).replace('[-,no_precomp]', '[no_precomp]')
        projected.append(block)
    require(''.join(projected) == original_prefix,
            'projection does not reproduce original header/rules byte for byte')
    return {'status': 'PROJECTION_CHECKED', 'original_rules': 17,
            'shadow_messages': 6, 'same_target_formula': True,
            'all_original_In_Out_preserved': True, 'new_protocol_rules': 0,
            'reused_lemmas_in_search': 0,
            'scope': 'exists-trace only; syntactic projection, not a Lean semantics proof'}


def base_evidence(root):
    old = root / 'rc2-joint-noise-v1/20261211T231222.156885Z'
    require(sha(old / 'model.spthy') == EXPECTED, 'saved base model hash mismatch')
    rows = (old / 'status.tsv').read_text().splitlines()
    for lemma in BASE_LEMMAS:
        require(any(len(f := line.split('\t')) >= 5 and
                    f[:3] == [lemma, 'VERIFIED', '0'] and f[4] == EXPECTED
                    for line in rows), f'base status not confirmed: {lemma}')
        require(re.search(r'^\s*' + re.escape(lemma) + r'\s*\(all-traces\):\s*verified(?:\s|$)',
                          (old / (lemma + '.log')).read_text(errors='replace'), re.M),
                f'base Tamarin summary not confirmed: {lemma}')
    print('BASE_EVIDENCE_OK: 5/5 (not used as assumptions in this search)', flush=True)
    return old


GUARD = r'''
set -euo pipefail
fail() { echo RESOURCE_GUARD_FAILED >&2; exit 98; }
rel=$(awk -F: '$1=="0"{print $3}' /proc/self/cgroup)
[[ -n "$rel" ]] || fail
cg="/sys/fs/cgroup$rel"
[[ -r "$cg/memory.max" && -r "$cg/memory.swap.max" && -r "$cg/cpu.max" ]] || fail
m=$(cat "$cg/memory.max"); s=$(cat "$cg/memory.swap.max")
read -r q p <"$cg/cpu.max"
[[ "$m" =~ ^[0-9]+$ && "$s" == 0 && "$q" =~ ^[0-9]+$ && "$p" =~ ^[0-9]+$ ]] || fail
(( m > 0 && m <= 34359738368 && q <= 2*p )) || fail
echo "RESOURCE_GUARD_OK: $m $s $q $p"
exec timeout --signal=TERM --kill-after=15s 360s "$@"
'''


def run_guarded(directory, tag, args):
    unit = 'mbox-restricted-' + directory.name.split('-')[-1] + '-' + tag
    cmd = ['systemd-run', '--user', '--scope', '--quiet', '--unit=' + unit,
           '-p', 'MemoryMax=32G', '-p', 'MemorySwapMax=0', '-p', 'CPUQuota=200%',
           'bash', '-c', GUARD, '_', *map(str, args)]
    (directory / (tag + '.command')).write_text(shlex.join(cmd) + '\n')
    log = directory / (tag + '.log')
    t0 = time.monotonic()
    try:
        with log.open('wb') as out:
            rc = subprocess.run(cmd, stdout=out, stderr=subprocess.STDOUT,
                                cwd=directory).returncode
    finally:
        subprocess.run(['systemctl', '--user', 'stop', unit + '.scope'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    text = log.read_text(errors='replace')
    require(re.search(r'^RESOURCE_GUARD_OK: ', text, re.M),
            f'RESOURCE_GUARD_NOT_CONFIRMED: {log}')
    return rc, round(time.monotonic()-t0, 2), text


def is_verified(text):
    return bool(re.search(r'^\s*' + TARGET + r'\s*\(exists-trace\):\s*verified(?:\s|$)',
                          text, re.M)) and 'invalid proof step' not in text.lower()


def status(directory, phase, rc, elapsed, result):
    line = f'{phase}\t{rc}\t{elapsed}\t{result}'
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
    old = base_evidence(root)
    tamarin = shutil.which('tamarin-prover')
    require(tamarin is not None, 'TAMARIN_NOT_FOUND')
    tamarin = str(Path(tamarin).resolve())
    stamp = time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())
    directory = Path(tempfile.mkdtemp(prefix=f'rc2-joint-restricted-{stamp}-', dir=root))
    print('EVIDENCE:', directory, flush=True)
    orig_file = directory / 'original.spthy'
    reduced_file = directory / 'restricted.spthy'
    shutil.copyfile(source, orig_file)
    shutil.copyfile(__file__, directory / 'runner.py')
    shutil.copyfile(old / 'status.tsv', directory / 'previous-status.tsv')
    reduced_file.write_text(generate(original), encoding='utf-8')
    reduced = reduced_file.read_bytes().decode('utf-8')
    report = verify_projection(original, reduced)
    report.update(original_sha256=sha(orig_file), restricted_sha256=sha(reduced_file))
    (directory / 'projection.json').write_text(json.dumps(report, indent=2) + '\n')
    (directory / 'restriction.diff').write_text(''.join(difflib.unified_diff(
        original.splitlines(keepends=True), reduced.splitlines(keepends=True),
        fromfile='original.spthy', tofile='restricted.spthy')))
    (directory / 'status.tsv').write_text('phase\texit\tseconds\tstatus\n')
    print('PROJECTION_CHECKED: 17/17 original rules; 6 shadow messages; original target unchanged', flush=True)
    print('SEARCH_SCOPE: one occurrence per rule; honest message delivery; no reveals; no reuse lemmas', flush=True)
    with (directory / 'tool-versions.txt').open('w') as f:
        subprocess.run([tamarin, '--version'], stdout=f, stderr=subprocess.STDOUT, check=True)
        f.write('tamarin_sha256=' + sha(Path(tamarin)) + '\n')
        f.write('python=' + sys.version + '\n')
    original_hash, reduced_hash = sha(orig_file), sha(reduced_file)
    require(original_hash == EXPECTED, 'copied original model changed')
    (directory / 'inputs.sha256').write_text(''.join(f'{sha(directory / name)}  {name}\n' for name in
        ('original.spthy', 'restricted.spthy', 'runner.py', 'projection.json', 'previous-status.tsv')))

    # No proof steps or witness supplied. We do not pass --prove on replay.
    for strategy, heuristic in [('SEQDFS', 's'), ('DFS', 'si')]:
        tag = strategy + '-' + heuristic
        proof = directory / (tag + '.proof.spthy')
        print(f'=== SEARCH: {TARGET} / {strategy} / {heuristic} ===', flush=True)
        rc, elapsed, log = run_guarded(directory, tag, [tamarin, reduced_file,
            '--prove=' + TARGET, '--stop-on-trace=' + strategy, '--heuristic=' + heuristic,
            '--output=' + str(proof), '+RTS', '-N2', '-RTS'])
        require(sha(source) == sha(orig_file) == original_hash and sha(reduced_file) == reduced_hash,
                'INPUT_CHANGED_DURING_SEARCH')
        if rc == 0 and proof.is_file() and proof.stat().st_size and is_verified(log):
            # Never silently accept a model with unreviewed wellformedness warnings.
            if 'wellformedness checks failed' in log.lower() or 'wellformedness check failed' in log.lower():
                status(directory, tag, rc, elapsed, 'VERIFIED_REPORTED_WELLFORMEDNESS_REVIEW_REQUIRED')
                print('Inspect the Tamarin warnings before accepting this result.', flush=True)
                return 3
            status(directory, tag, rc, elapsed, 'SUBMODEL_VERIFIED_BY_TAMARIN')
            proof_hash = sha(proof)
            rr, rt, replay = run_guarded(directory, tag + '-replay',
                [tamarin, proof, '+RTS', '-N2', '-RTS'])
            require(sha(proof) == proof_hash and sha(source) == original_hash and sha(reduced_file) == reduced_hash,
                    'INPUT_OR_PROOF_CHANGED_DURING_REPLAY')
            if rr == 0 and is_verified(replay) and 'wellformedness checks failed' not in replay.lower() and 'wellformedness check failed' not in replay.lower():
                verify_projection(orig_file.read_bytes().decode('utf-8'), reduced_file.read_bytes().decode('utf-8'))
                status(directory, tag + '-replay', rr, rt, 'REPLAY_VERIFIED')
                (directory / 'proof.sha256').write_text(f'{proof_hash}  {proof.name}\n')
                (directory / 'verified-proof.path').write_text(str(proof) + '\n')
                print('VERIFIED_VIA_SUBMODEL: existential target only; syntactic projection checked', flush=True)
                print('PROOF:', proof, flush=True)
                return 0
            status(directory, tag + '-replay', rr, rt, 'REPLAY_NOT_CONFIRMED')
            print('\n'.join(replay.splitlines()[-12:]), flush=True)
            return 3
        result = ('TIMEOUT' if rc == 124 else 'KILLED_OR_FORCED_TIMEOUT' if rc in (137, -9)
                  else 'SUBMODEL_FALSIFIED_REPORTED' if re.search(
                      r'^\s*' + TARGET + r'\s*\(exists-trace\):\s*falsified', log, re.M)
                  else 'NOT_VERIFIED')
        status(directory, tag, rc, elapsed, result)
        print('\n'.join(log.splitlines()[-10:]), flush=True)
        if result == 'SUBMODEL_FALSIFIED_REPORTED':
            print('No implication about falsity in the original theory.', flush=True)
            return 3
        if result == 'NOT_VERIFIED':
            print('Unexpected failure; inspect log before further runs.', flush=True)
            return 3
    print('INCOMPLETE: no machine-generated, replay-verified witness within the budgets', flush=True)
    print('EVIDENCE:', directory, flush=True)
    return 1


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--check-projection', nargs=2, metavar=('ORIGINAL', 'RESTRICTED'),
                   type=Path, help='independently check the two saved input files, no proof search')
    args = p.parse_args()
    try:
        if args.check_projection:
            original, restricted = args.check_projection
            require(sha(original) == EXPECTED, 'ORIGINAL_MODEL_HASH_MISMATCH')
            print(json.dumps(verify_projection(original.read_bytes().decode('utf-8'), restricted.read_bytes().decode('utf-8')), indent=2))
            return 0
        return run()
    except (ValueError, OSError, subprocess.SubprocessError) as e:
        print('STOP:', e, file=sys.stderr, flush=True)
        return 2


if __name__ == '__main__':
    sys.exit(main())
