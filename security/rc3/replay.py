"""Portable replay only. Never emits the guarded Ubuntu lab acceptance marker."""
import os
import pathlib
import subprocess
import sys
import tempfile

package = pathlib.Path(__file__).resolve().parents[1] / 'rc2/lean-joint-v3.3'
sys.path.insert(0, str(package))
import verify


def main():
    subprocess.run(['sha256sum','--strict','--quiet','-c','SHA256SUMS'], cwd=package, check=True)
    lean = pathlib.Path(sys.argv[1]).resolve(strict=True)
    os.environ["PATH"] = str(lean.parent) + os.pathsep + os.environ["PATH"]
    version = subprocess.check_output([lean, '--githash'], text=True).strip()
    if version != verify.LEAN_GIT:
        sys.exit('Use Lean 4.19.0 from the pinned revision')
    with tempfile.TemporaryDirectory() as tmp:
        build = verify.prepare(pathlib.Path(tmp))
        lines = []
        for name in verify.MODULES:
            p = subprocess.run(['bash','./compile.sh',lean,name], cwd=build, text=True,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300)
            if p.returncode:
                sys.exit(p.stdout[-3000:])
            counts, audit = verify.check_module(name, (build/(name+'.lean')).read_text(), p.stdout)
            print(name, *counts, flush=True)
            lines.extend(audit)
        verify.check_all(lines)
        print('Portable replay OK', len(verify.MODULES), 'modules,', len(lines), 'axiom reports')


if __name__ == '__main__':
    main()
