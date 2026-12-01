#!/usr/bin/env python3
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
LIMITS={".go":700,".java":650}
# Bounded beta.5 allowances for the verified Android Lab supervisor and UI.
# This is a line-count guardrail, not a Java correctness or security check.
ANDROID = ROOT / "android/app/src/main/java/io/mbox/android"
EXCEPTIONS = {
    ANDROID / "MBoxVpnService.java": 1250,  # beta.5.2 dual-protocol supervisor; remove legacy after acceptance
    ANDROID / "MainActivity.java": 1350,  # profile management, diagnostics and logging UI
}
roots=[ROOT/"client",ROOT/"server",ROOT/"android"/"app"/"src"/"main"/"java"]
bad=[]
for base in roots:
    if not base.exists(): continue
    for p in base.rglob("*"):
        if p.suffix not in LIMITS or not p.is_file(): continue
        n=sum(1 for _ in p.open(errors="replace"))
        limit=EXCEPTIONS.get(p,LIMITS[p.suffix])
        if n>limit: bad.append((p.relative_to(ROOT),n,limit))
if bad:
    for p,n,limit in bad: print(f"{p}: {n} lines > {limit}", file=sys.stderr)
    raise SystemExit(1)
print("source layout: OK")
