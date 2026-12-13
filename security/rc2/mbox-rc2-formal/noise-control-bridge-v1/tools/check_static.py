#!/usr/bin/env python3
from pathlib import Path
import json,re

root=Path(__file__).resolve().parents[1]
plan=json.loads((root/"plan.json").read_text())
for group,item in plan.items():
    p=root/"models"/item["model"]
    s=p.read_text()
    rules=re.findall(r"^rule\s+(\w+):",s,re.M)
    lemmas=re.findall(r"^lemma\s+(\w+)",s,re.M)
    assert rules and len(rules)==len(set(rules)), f"{group}: duplicate rule"
    assert lemmas and len(lemmas)==len(set(lemmas)), f"{group}: duplicate lemma"
    missing=set(item["lemmas"])-set(lemmas)
    assert not missing, f"{group}: missing {missing}"
    assert s.rstrip().endswith("end")
    atoms=re.findall(r"'([^']+)'",s)
    low={}
    for x in atoms: low.setdefault(x.lower(),set()).add(x)
    assert not {k:v for k,v in low.items() if len(v)>1}, f"{group}: case collision"
    assert "ClientRootBound(c,root,rootKey,aptcpSID)@" not in s, \
        f"{group}: ClientRootBound action/fact arity collision"
    assert "ServerConfirm:" not in s and "ServerResumeConfirm:" not in s, \
        f"{group}: legacy RC1 confirm rule remains"
    assert "'MBD3_OPEN'" not in s and "'MBD3_RESUME'" not in s, \
        f"{group}: invented wire marker remains"
    assert "MBOX-NOISE-CONTROL-EXPORT-V1-NUL" in s
    assert "MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL" in s
    if group in ("noise","bind","resume","http"):
        assert "!ServerCred(" in s, f"{group}: missing server-side private credential"
        assert "!Cred(c,rs,p,ident)" in s, f"{group}: client must use responder public key"
        assert "!Cred(c,s,p,ident)" not in s, f"{group}: client is given server private key"
    if group in ("bind","resume","http"):
        assert "MBOX/MBD3/LOCAL-BINDING/v1-NUL" in s
    if group in ("resume","http"):
        assert "'carrier-resume-v2'" in s
        assert "ServerResumeHandshakeComplete" in s
    if group=="http":
        assert "MBOX-HTTP-CONTROL-V2-NUL-REQUEST-NUL" in s
        assert "resumed_http_tag_uses_new_carrier_key_not_root_key" in s
    print(f"{group}: {len(rules)} rules, {len(lemmas)} lemmas: STATIC PASS")
