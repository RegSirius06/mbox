#!/usr/bin/env python3
"""Validate the frozen v0.8 bundle and compare model rules and formulas.

This is an evidence/structure check, not a proof checker. Tamarin must replay
both extracted theories; never treat this script alone as a verification pass.
"""
import argparse
import hashlib
from pathlib import Path
import re
import tarfile

ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT / 'evidence/rc1-v08.tar.gz'
EXPECTED = {
    'received_sid_sources': 'all-traces',
    'honest_handshake_reachable': 'exists-trace',
    'honest_resume_reachable': 'exists-trace',
    'late_compromise_reachable': 'exists-trace',
    'client_agreement_or_compromise': 'all-traces',
    'server_agreement_or_compromise': 'all-traces',
    'server_accept_unique': 'all-traces',
    'matching_honest_session_secrecy': 'all-traces',
    'matching_root_resume_tag_origin': 'all-traces',
    'matching_root_resume_activation_agreement': 'all-traces',
    'matching_resume_session_secrecy': 'all-traces',
    'resume_activation_unique': 'all-traces',
    'early_open_not_forward_secret': 'exists-trace',
}
FILES = {'mbox_all.spthy', 'mbox_source_only.spthy', 'proof_inventory.json',
         'SHA256SUMS', 'README.txt', 'source-only.log', 'all-proof.log'}


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def model(text):
    # The frozen input files use one quoted formula per lemma. Proof scripts
    # follow the formula. Exclude comments and normalize whitespace only.
    text = re.sub(r'/\*.*?\*/|//[^\n]*', '', text, flags=re.S)
    m = list(re.finditer(r'^lemma\s+(\w+)\s*(\[[^\]\n]+\])?\s*:\s*'
                         r'(?:(all-traces|exists-trace)\s+)?"([^"]*)"', text, re.M))
    require(m and len(m) == len(re.findall(r'^lemma\s+', text, re.M)), 'Unparsed lemma')
    require(len({x[1] for x in m}) == len(m), 'Duplicate lemma')
    require(not re.search(r'^\s*(restriction|axiom)\s+', text, re.M), 'Unexpected restriction or axiom')
    prefix = re.sub(r'\s+', '', text[:m[0].start()])
    require(len(re.findall(r'^rule\s+', text[:m[0].start()], re.M)) == 12, 'Expected 12 rules')
    return prefix, {x[1]: (x[2] or '', x[3] or 'all-traces', re.sub(r'\s+', '', x[4])) for x in m}


def check_log(path, expected, systemd=False):
    text = path.read_text()
    require('All wellformedness checks were successful.' in text, f'{path}: missing wellformedness success')
    require(not re.search(r'\bsorry\b|analysis incomplete|falsified', text, re.I), f'{path}: incomplete or false proof')
    require(text.count('summary of summaries:') == 1, f'{path}: unexpected summary count')
    summary = text.split('summary of summaries:')[1]
    rows = re.findall(r'^\s*(\w+)\s+\((all-traces|exists-trace)\):\s*verified\s*\((\d+) steps?\)', summary, re.M)
    require(len(rows) == len(expected) and {n: k for n, k, _ in rows} == expected,
            f'{path}: wrong verified lemma set')
    if systemd:
        require('Finished with result: success' in text and 'code=exited/status=0' in text, f'{path}: unsuccessful run')
    print(f'{path.name}: {len(rows)} verified; {sum(int(s) for _, _, s in rows)} steps')


def prepare(out):
    out.mkdir(parents=True, exist_ok=False)
    with tarfile.open(ARCHIVE, 'r:gz') as tar:
        entries = [m for m in tar.getmembers() if not m.isdir()]
        require(len(entries) == len(FILES) and {m.name for m in entries} ==
                {'mbox-proof-v08/' + n for n in FILES}, 'Unexpected archive contents')
        for m in entries:
            require(m.isfile(), 'Nonregular archive entry')
            (out / Path(m.name).name).write_bytes(tar.extractfile(m).read())
    checks = {}
    for line in (out / 'SHA256SUMS').read_text().splitlines():
        digest, name = line.split()
        require(name in FILES and sha((out / name).read_bytes()) == digest, f'Hash mismatch: {name}')
        checks[name] = digest
    require(set(checks) == {'mbox_all.spthy', 'mbox_source_only.spthy', 'proof_inventory.json'}, 'Wrong checksum set')
    canonical, formulas = model((ROOT / 'mbox_verified.spthy').read_text())
    all_rules, all_formulas = model((out / 'mbox_all.spthy').read_text())
    independent_rules, independent_formulas = model((out / 'mbox_source_only.spthy').read_text())
    require(canonical == all_rules == independent_rules, 'Rule/signature mismatch')
    require(formulas == all_formulas, 'Canonical and replay formulas differ')
    require({n: k for n, (_, k, _) in formulas.items()} == EXPECTED, 'Unexpected property inventory')
    require({n: a for n, (a, _, _) in formulas.items() if a} == {'received_sid_sources': '[sources]'}, 'Unexpected lemma dependencies')
    require(independent_formulas == {'received_sid_sources': ('[use_induction]', *formulas['received_sid_sources'][1:])}, 'Source lemma not independent or formula changed')
    check_log(out / 'source-only.log', {'received_sid_sources': 'all-traces'}, True)
    check_log(out / 'all-proof.log', EXPECTED, True)
    print('Archived evidence and model correspondence checked; no local proof run yet.')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode', choices=['prepare', 'check-source', 'check-all'])
    p.add_argument('path', type=Path)
    args = p.parse_args()
    if args.mode == 'prepare':
        prepare(args.path)
    else:
        check_log(args.path, EXPECTED if args.mode == 'check-all' else {'received_sid_sources': 'all-traces'})
