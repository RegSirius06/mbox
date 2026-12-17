"""Compare Go test observations with the pinned, kernel-replayed Reach.plan."""
import hashlib
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / 'security/rc2/lean-joint-v3.3'


def plan():
    if hashlib.sha256((BASE/'SHA256SUMS').read_bytes()).hexdigest() != (
            'eb22f08c5fbf5d81807b8b71073ada80908929b76f27b4f81407f4beff7e57e5'):
        raise ValueError('unexpected model manifest')
    files = ('Reach.lean','lean-joint-v3.2/generated/Invariant.lean')
    manifest = {n.lstrip('*'):d for d,n in (s.split(maxsplit=1) for s in (BASE/'SHA256SUMS').read_text().splitlines())}
    for path in files:
        if hashlib.sha256((BASE/path).read_bytes()).hexdigest() != manifest[path]:
            raise ValueError('pinned model mismatch')
    schema = dict(re.findall(r'def (r\d\d) : RuleSchema := \{\s+label := "(\w+)"',(BASE/files[1]).read_text()))
    body = (BASE/files[0]).read_text().split('private def plan : List Row := [',1)[1].split('private def ns',1)[0]
    rules = [schema[name] for name in re.findall(r'\(fire (r\d\d) ',body)]
    if len(schema)!=17 or len(rules)!=14 or body.count('(fire ')!=14:
        raise ValueError('unexpected witness')
    return rules


def check(events):
    # This is equality on the ordered rule projection of one witness. There is
    # no attempt to decide membership in all traces with arbitrary data.
    if events != plan():
        raise ValueError('not the honest OPEN/BIND/RESUME witness')


def run():
    output = subprocess.check_output(['go','test','-count=1','-v','-run','^TestRC3Witness$','./server'],
                                     cwd=ROOT,text=True,timeout=120)
    rows = re.findall(r'RC3_RULES ([A-Za-z ]+)$', output, re.M)
    if len(rows)!=1:
        raise ValueError('missing or duplicate witness')
    check(rows[0].split())
    print('RC3_WITNESS_PROJECTION_OK',rows[0])


if __name__ == '__main__':
    run()
