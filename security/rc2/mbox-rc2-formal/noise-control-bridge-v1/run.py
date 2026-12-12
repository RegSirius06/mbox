#!/usr/bin/env python3
from pathlib import Path
import argparse, datetime, hashlib, json, os, re, shlex, shutil, subprocess, time

ROOT=Path(__file__).resolve().parent
LAB=Path.home()/"mbox-rc2-formal"
OUT=LAB/"results/logs/rc2-noise-control-bridge-v1"
PLAN=json.loads((ROOT/"plan.json").read_text())
TOOLPATH=f"{Path.home()}/mbox-security-lab/tools/maude-3.5.1:{Path.home()}/mbox-security-lab/tools/bin:{Path.home()}/.elan/bin:"
os.environ["PATH"]=TOOLPATH+os.environ.get("PATH","")

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--group",choices=["noise","bind","resume","http","all"],default="all")
    ap.add_argument("--seconds",type=int,default=90)
    ap.add_argument("--memory-gib",type=int,default=4)
    ap.add_argument("--threads",type=int,default=2)
    a=ap.parse_args()
    for cmd in ("systemd-run","timeout","tamarin-prover","maude"):
        if not shutil.which(cmd):
            raise SystemExit(f"Missing {cmd}; check ~/.mbox-formal-env")
    static=subprocess.run(["python3",str(ROOT/"tools/check_static.py")],
                          text=True,capture_output=True)
    if static.returncode:
        print(static.stdout,static.stderr)
        raise SystemExit("Static model check failed; no prover started")
    groups=list(PLAN) if a.group=="all" else [a.group]
    selected=sum(len(PLAN[g]["lemmas"]) for g in groups)
    OUT.mkdir(parents=True,exist_ok=True)
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_dir=OUT/stamp
    run_dir.mkdir()
    status=["group\tlemma\tstatus\texit\tseconds\tmodel_sha256\tlog"]
    (run_dir/"static-check.log").write_text(static.stdout)
    versions=[]
    for cmd in ("tamarin-prover","maude"):
        p=subprocess.run([cmd,"--version"],text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        versions.append(f"=== {cmd} ===\n{p.stdout}")
    (run_dir/"toolchain.txt").write_text("\n".join(versions))
    print("STATIC MODEL CHECK: PASS")
    print(f"RESOURCE_GUARD_REQUIRED: memory.max<={a.memory_gib}GiB memory.swap.max=0")
    print(f"{selected} selected; {a.seconds}s / {a.memory_gib} GiB / {a.threads} threads per job")
    print("Scope: exact symbolic Noise exporter/key scopes plus root Bind/ResumeProof/per-carrier HTTP MAC; not full RC2 refinement.")
    stop=False
    for g in groups:
        model=ROOT/"models"/PLAN[g]["model"]
        model_sha=hashlib.sha256(model.read_bytes()).hexdigest()
        for lemma in PLAN[g]["lemmas"]:
            log=run_dir/f"{g}-{lemma}.log"
            start=time.monotonic()
            shell=(
                "set -euo pipefail; "
                f"export PATH={shlex.quote(TOOLPATH)}\"$PATH\"; "
                "python3 -c 'import pathlib; p=pathlib.Path(\"/sys/fs/cgroup\"); "
                "lines=pathlib.Path(\"/proc/self/cgroup\").read_text().splitlines(); "
                "rel=next(x.split(\":\",2)[2] for x in lines if x.startswith(\"0::\")); "
                "q=p/rel.lstrip(\"/\"); m=(q/\"memory.max\").read_text().strip(); "
                "s=(q/\"memory.swap.max\").read_text().strip(); "
                f"assert m!=\"max\" and int(m)<={a.memory_gib}*1024**3 and s==\"0\", (m,s); "
                "print(\"RESOURCE_GUARD_OK\",m,s,flush=True)' ; "
                f"echo MODEL_SHA256={model_sha}; "
                f"timeout --kill-after=10s {a.seconds}s "
                f"tamarin-prover {shlex.quote(str(model))} "
                f"--prove={shlex.quote(lemma)} --quit-on-warning "
                f"--derivcheck-timeout=60 +RTS -N{a.threads} -RTS"
            )
            cmd=["systemd-run","--user","--scope","--quiet",
                 "-p",f"MemoryMax={a.memory_gib}G","-p","MemorySwapMax=0",
                 "bash","-lc",shell]
            with log.open("w") as f:
                p=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT)
            elapsed=round(time.monotonic()-start,2)
            text=log.read_text(errors="replace")
            expected=re.search(rf"^\s*{re.escape(lemma)} \((?:all-traces|exists-trace)\): verified",text,re.M)
            if p.returncode==0 and "RESOURCE_GUARD_OK" in text and "All wellformedness checks were successful." in text and expected and not re.search(r"falsified|sorryAx|wellformedness checks failed",text,re.I):
                state="VERIFIED"
            elif p.returncode==124:
                state="TIMEOUT"
            elif p.returncode in (137,9):
                state="KILLED_OR_OOM"
            elif "wellformedness checks failed" in text or "WARNING:" in text:
                state="MODEL_WARNING"
            elif "RESOURCE_GUARD_OK" not in text:
                state="CAP_NOT_VERIFIED"
            else:
                state="FAILED_OR_INCOMPLETE"
            status.append(f"{g}\t{lemma}\t{state}\t{p.returncode}\t{elapsed}\t{model_sha}\t{log}")
            print(f"{g}/{lemma}: {state} ({elapsed}s)")
            if state=="CAP_NOT_VERIFIED":
                stop=True
                break
        if stop:
            break
    (run_dir/"status.tsv").write_text("\n".join(status)+"\n")
    print("Evidence:",run_dir/"status.tsv")

if __name__=="__main__":
    main()
