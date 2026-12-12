#!/usr/bin/env python3
"""Clean Ubuntu lab acceptance. No network, repository checkout or proof search."""
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess as sp
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "lean-joint-v3.2"
sys.path[:0] = [str(ROOT), str(BASE)]
import run as v32
from exact import UNIVERSAL, WITNESS
from run import need

LEAN_GIT = "6caaee842e9495688c1567e78c0e68dbb96942aa"
MODULES = v32.MODULES + tuple("""JointComposition Shared Inject Knowledge Control DH Shapes
 Authentication Structure Scope Bridge Parser Source Exact Reach Results Certificate
 Formula Theory""".split())
ALLOWED = {"propext", "Classical.choice", "Quot.sound"}
REPORT = re.compile(r"(?m)^'([\w.]+)' (?:does not depend on any axioms|depends on axioms: \[([^\]]*)\])\s*$")
REPLAY = re.compile(r"(?m)^REPLAY_OK ([1-9]\d*) (\d+)$")


def check_module(name, source, log):
    need(not re.search(r"error:|warning:|PANIC|sorryAx|native_decide|uncaught exception|stack overflow",
                       log, re.I), "Diagnostics in " + name)
    need(not re.search(r"\b(sorry|sorryAx|admit|native_decide|axiom)\b|debug\.skipKernelTC", source),
         "Forbidden proof shortcut in " + name)
    counts = REPLAY.findall(log)
    need(len(counts) == 1, "Missing or duplicate kernel replay for " + name)
    want = re.findall(r"(?m)^#print axioms ([\w.]+)\s*$", source)
    reports = REPORT.findall(log)
    need(sorted(want) == sorted(n for n, _ in reports), "Axiom reports mismatch for " + name)
    lines = []
    for theorem, axioms in reports:
        names = [a.strip() for a in axioms.split(",")] if axioms else []
        need(set(names) <= ALLOWED, f"Unexpected axioms {names} for {theorem}")
        lines.append(theorem + "\t" + ",".join(sorted(names)))
    return counts[0], lines


def check_all(lines):
    names = [line.split("\t")[0] for line in lines]
    expected = (ROOT / "audit.txt").read_text().splitlines()
    need(len(set(names)) == len(names) and sorted(names) == expected, "Incomplete axiom audit")
    need(all("MBoxPSK." + n in names for n in v32.AXIOM_REPORTS), "v3.2 audit missing")
    for n in (*UNIVERSAL[-5:], WITNESS, "certificate", "simulation", "verified_theory"):
        need("MBoxPSK.Source." + n in names, "Missing source theorem " + n)


def prepare(out):
    sp.run(["sha256sum", "--strict", "--quiet", "-c", "UPSTREAM.sha256"], cwd=ROOT, check=True)
    sp.run(["sha256sum", "--strict", "--quiet", "-c", "SHA256SUMS"], cwd=BASE, check=True)
    original, guard = BASE / "inputs/original.spthy", BASE / "inputs/guard.py"
    need(v32.sha(original) == v32.ORIGINAL, "Original pin")
    py = [sys.executable, "-B", "-E", "-s"]
    # v3.2 tests have optional HOME fallbacks. Select the bundled inputs only.
    testenv = dict(os.environ, HOME=str(out))
    for f, n in [(BASE / "test_invariant.py", 11), (BASE / "test_source_formula.py", 4),
                 (ROOT / "test_exact.py", 5), (ROOT / "test_runner.py", 4)]:
        result = sp.run([*py, f], env=testenv, cwd=f.parent, stdout=sp.PIPE, stderr=sp.STDOUT,
                        text=True, timeout=90)
        (out / (f.stem + ".txt")).write_text(result.stdout)
        need(result.returncode == 0 and f"Ran {n} tests" in result.stdout and
             result.stdout.strip().endswith("OK"), f"Test failure: {f.name}\n{result.stdout[-1500:]}")
    print("TESTS_OK 24", flush=True)
    generated = out / "regenerated"
    sp.run([*py, BASE / "run.py", "--prepare-only", "--original", original,
            "--guard", guard, "--output", generated], env=testenv, cwd=BASE, check=True, timeout=90)
    for f in ("Invariant.lean", "ExactResume.lean", "certificate.json"):
        need((generated / f).read_bytes() == (BASE / "generated" / f).read_bytes(), "Mismatch " + f)
    formulas = sp.check_output([*py, ROOT / "exact.py"], env=testenv, cwd=ROOT, timeout=60)
    need(formulas == (ROOT / "Exact.lean").read_bytes(), "Formula regeneration mismatch")
    print("REGENERATION_OK 17 rules / 12 claims", flush=True)
    build = out / "lean"
    build.mkdir()
    (build / "lean-joint-v3.2/inputs").mkdir(parents=True)
    shutil.copyfile(original, build / "lean-joint-v3.2/inputs/original.spthy")
    for m in MODULES:
        folder = generated if m in v32.MODULES else ROOT / "composition" if m == "JointComposition" else ROOT
        shutil.copyfile(folder / (m + ".lean"), build / (m + ".lean"))
    for f in ("compile.sh", "Recheck.lean", "lean-toolchain"):
        shutil.copyfile(ROOT / f, build / f)
    return build


def main():
    need(socket.gethostname().split(".")[0] == "mbox-sequrity-lab", "WRONG_HOST")
    need(not os.geteuid() == 0, "Use your unprivileged lab user")
    os.umask(0o077)
    lean = shutil.which("lean") or str(Path.home() / ".elan/bin/lean")
    need(Path(lean).is_file(), "LEAN_NOT_FOUND")
    lean = str(Path(lean).absolute())
    version = sp.check_output([lean, "--version"], cwd=ROOT, text=True, timeout=60).strip()
    print(version, flush=True)
    need("version 4.19.0," in version and
         sp.check_output([lean, "-g"], cwd=ROOT, text=True, timeout=30).strip() == LEAN_GIT,
         "Use Lean 4.19.0 (official release)")
    logs = Path.home() / "mbox-rc2-formal/results/logs"
    logs.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix="rc2-joint-v33-", dir=logs))
    print("EVIDENCE:", out, flush=True)
    (out / "lean-version.txt").write_text(version + "\n" + LEAN_GIT + "\n")
    for name in ("SHA256SUMS", "revisions.json"):
        shutil.copyfile(ROOT / name, out / ("package-" + name))
    build = prepare(out)
    guard = v32.load_guard(BASE / "inputs/guard.py")
    guard.CPUS, guard.RAM = 2, 4
    # Keep the original supervisor and tighten its internal pre-exec checks
    # from the historical 24 GiB / 8 CPU ceiling to exactly the lab ceiling.
    need("25769803776" in guard.GUARD and "8*p" in guard.GUARD, "Guard pin")
    guard.GUARD = guard.GUARD.replace("25769803776", "4294967296").replace("8*p", "2*p")
    lines = []
    with (out / "status.tsv").open("w") as status:
        print("module\texit\tseconds\tdeclarations\ttheorems\tstatus", file=status)
        for m in MODULES:
            target = build / (m + ".olean")
            need(not target.exists(), "Stale build: " + m)
            rc, secs, log = guard.run_job(build, m.lower(), 300,
                                           ["bash", "./compile.sh", lean, m])
            if rc or not target.is_file():
                print(log[-3000:], flush=True)
                raise RuntimeError(f"{m} failed, exit {rc}")
            counts, audit = check_module(m, (build / (m + ".lean")).read_text(), log)
            lines += audit
            print(m, rc, secs, *counts, "PASS", sep="\t", file=status, flush=True)
            print(f"{m} compiled and replayed in {secs}s", flush=True)
    check_all(lines)
    (out / "axioms.tsv").write_text("theorem\tdependencies\n" + "\n".join(sorted(lines)) + "\n")
    (out / "claims.tsv").write_text("claim\tquantifier\tstatus\n" +
        "".join(f"{n}\tall-traces\tLEAN_SOURCE_PASS\n" for n in UNIVERSAL) +
        f"{WITNESS}\texists-trace\tLEAN_SOURCE_PASS\n")
    summary = f"{len(MODULES)} modules replayed, {len(lines)} axiom reports, 11 universal + 1 existential"
    (out / "summary.txt").write_text(summary + "\n" + v32.ORIGINAL + "\n")
    v32.write_manifest(out)
    sp.run(["sha256sum", "--strict", "--quiet", "-c", "SHA256SUMS"], cwd=out, check=True)
    print(summary)
    print("EVIDENCE:", out)
    print("MBOX_RC2_LEAN_SOURCE_12_OK")


if __name__ == "__main__":
    main()
