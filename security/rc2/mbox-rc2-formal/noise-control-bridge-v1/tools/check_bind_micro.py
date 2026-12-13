#!/usr/bin/env python3
from pathlib import Path
import json
import re

root = Path(__file__).resolve().parents[1]
plan = json.loads((root / "plan-bind-micro.json").read_text())
model = root / plan["model"]
text = model.read_text()

rules = re.findall(r"^rule\s+(\w+):", text, re.M)
lemmas = re.findall(r"^lemma\s+(\w+):", text, re.M)

assert len(rules) == 5 and len(rules) == len(set(rules)), rules
assert len(lemmas) == 10 and len(lemmas) == len(set(lemmas)), lemmas
assert set(lemmas) == set(plan["lemmas"]), (lemmas, plan["lemmas"])
assert text.rstrip().endswith("end")
assert "NoiseRootKeyInterfaceAssumed" in text
assert "functions: mac/2" in text
assert "RevealRootKey" in text
assert "ClientRootPending" in text and "ServerRootPending" in text
assert "ClientBindSent" in text
assert "'client'" in text and "'server'" in text
assert "sorry" not in text.lower()
assert "admit" not in text.lower()
assert text.count("rule ImportNoiseRootKeyInterface:") == 1
assert "mix(" not in text and "pskhash(" not in text and "expand(" not in text

print("BIND MICRO STATIC CHECK: PASS")
print(f"Rules: {len(rules)}")
print(f"Lemmas: {len(lemmas)}")
print("Scope: conditional root-key interface; not a Noise or full-RC2 proof.")
