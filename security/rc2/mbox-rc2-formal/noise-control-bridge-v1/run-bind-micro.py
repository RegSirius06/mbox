#!/usr/bin/env python3
from pathlib import Path
import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
LAB = Path.home() / "mbox-rc2-formal"
OUT = LAB / "results/logs/rc2-bind-micro-v1"
PLAN = json.loads((ROOT / "plan-bind-micro.json").read_text())

EXTRA_PATH = ":".join([
    str(Path.home() / "mbox-security-lab/tools/maude-3.5.1"),
    str(Path.home() / "mbox-security-lab/tools/bin"),
    str(Path.home() / ".elan/bin"),
])
os.environ["PATH"] = EXTRA_PATH + ":" + os.environ.get("PATH", "")

GUARD_CODE = """
import os, pathlib, sys
limit = int(sys.argv[1])
lines = pathlib.Path("/proc/self/cgroup").read_text().splitlines()
rel = next(x.split(":", 2)[2] for x in lines if x.startswith("0::"))
cg = pathlib.Path("/sys/fs/cgroup") / rel.lstrip("/")
mem = (cg / "memory.max").read_text().strip()
swap = (cg / "memory.swap.max").read_text().strip()
assert mem != "max" and int(mem) <= limit and swap == "0", (mem, swap)
print("RESOURCE_GUARD_OK: memory.max=" + mem + " memory.swap.max=" + swap, flush=True)
os.execvp(sys.argv[2], sys.argv[2:])
"""

def run_guarded(memory_gib, threads, seconds, log_path, lemma=None, parse_only=False):
    model = ROOT / PLAN["model"]
    cmd = ["tamarin-prover", str(model), "--quit-on-warning"]
    if parse_only:
        cmd.append("--parse-only")
    else:
        cmd.extend([f"--prove={lemma}", "--derivcheck-timeout=120"])
    cmd.extend(["+RTS", f"-N{threads}", "-RTS"])

    timeout_cmd = ["timeout", "--kill-after=10s", f"{seconds}s"] + cmd
    guarded = [
        "python3", "-c", GUARD_CODE, str(memory_gib * 1024**3)
    ] + timeout_cmd
    scope = [
        "systemd-run", "--user", "--scope", "--quiet",
        "-p", f"MemoryMax={memory_gib}G",
        "-p", "MemorySwapMax=0",
    ] + guarded

    start = time.monotonic()
    with log_path.open("w") as out:
        proc = subprocess.run(scope, stdout=out, stderr=subprocess.STDOUT)
    elapsed = round(time.monotonic() - start, 2)
    return proc.returncode, elapsed, log_path.read_text(errors="replace")

def main():
    ap = argparse.ArgumentParser(description="Sequential APTCP root-Bind micro proofs.")
    ap.add_argument("--only", choices=PLAN["lemmas"])
    ap.add_argument("--memory-gib", type=int, default=8)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--seconds", type=int, default=180)
    a = ap.parse_args()

    if not 1 <= a.memory_gib <= 16:
        raise SystemExit("memory-gib must be between 1 and 16")
    if not 1 <= a.threads <= 8:
        raise SystemExit("threads must be between 1 and 8")
    if not 30 <= a.seconds <= 600:
        raise SystemExit("seconds must be between 30 and 600")

    for name in ("systemd-run", "timeout", "tamarin-prover", "maude"):
        if not shutil.which(name):
            raise SystemExit(f"Missing {name}; source ~/.mbox-formal-env")

    check = subprocess.run(
        [sys.executable, str(ROOT / "tools/check_bind_micro.py")],
        text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT
    )
    print(check.stdout, end="")
    if check.returncode:
        raise SystemExit("Static check failed; no Tamarin process started.")

    model = ROOT / PLAN["model"]
    model_sha = hashlib.sha256(model.read_bytes()).hexdigest()
    OUT.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_dir = OUT / stamp
    run_dir.mkdir()
    status = ["lemma\tstatus\texit\tseconds\tmodel_sha256\tlog"]

    print(f"RESOURCE_GUARD_REQUIRED: memory.max<={a.memory_gib}GiB memory.swap.max=0")
    print(f"10 selected; {a.seconds}s / {a.memory_gib} GiB / {a.threads} threads per job")
    print("Sequential execution: one Tamarin process at a time.")
    print("Scope: APTCP Bind conditional on NoiseRootKeyInterfaceAssumed.")

    parse_log = run_dir / "parse-only.log"
    rc, elapsed, text = run_guarded(
        a.memory_gib, a.threads, a.seconds, parse_log, parse_only=True
    )
    if rc != 0 or "RESOURCE_GUARD_OK" not in text:
        (run_dir / "status.tsv").write_text(
            "lemma\tstatus\texit\tseconds\tmodel_sha256\tlog\n"
            f"MODEL_PARSE\tFAILED\t{rc}\t{elapsed}\t{model_sha}\t{parse_log}\n"
        )
        print(f"MODEL_PARSE FAILED ({elapsed}s); see {parse_log}")
        raise SystemExit(1)
    print(f"MODEL_PARSE: PASS ({elapsed}s)")

    selected = [a.only] if a.only else PLAN["lemmas"]
    for lemma in selected:
        log = run_dir / f"{lemma}.log"
        rc, elapsed, text = run_guarded(
            a.memory_gib, a.threads, a.seconds, log, lemma=lemma
        )
        match = re.search(
            rf"^\s*{re.escape(lemma)} \((?:all-traces|exists-trace)\): verified",
            text, re.M
        )
        if (rc == 0 and "RESOURCE_GUARD_OK" in text
                and "All wellformedness checks were successful." in text
                and match
                and not re.search(
                    r"falsified|wellformedness checks failed|sorryAx", text, re.I
                )):
            state = "VERIFIED"
        elif rc == 124:
            state = "TIMEOUT"
        elif rc in (137, 9):
            state = "KILLED_OR_OOM"
        elif "wellformedness checks failed" in text or "WARNING:" in text:
            state = "MODEL_WARNING"
        elif "RESOURCE_GUARD_OK" not in text:
            state = "CAP_NOT_VERIFIED"
        else:
            state = "FAILED_OR_INCOMPLETE"

        status.append(
            f"{lemma}\t{state}\t{rc}\t{elapsed}\t{model_sha}\t{log}"
        )
        print(f"{lemma}: {state} ({elapsed}s)")
        if state in ("CAP_NOT_VERIFIED", "KILLED_OR_OOM", "MODEL_WARNING"):
            print("Stopping after resource/model failure; inspect the exact log.")
            break

    (run_dir / "status.tsv").write_text("\n".join(status) + "\n")
    print(f"Evidence: {run_dir / 'status.tsv'}")

if __name__ == "__main__":
    main()
