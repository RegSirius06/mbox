#!/usr/bin/env python3
"""Generate bounded-scope reachability experiments and an instrumented full model.

The input is deliberately pinned to the original v0.5 model (not a GUI export).
No production code or original model is edited. Universal claims must be checked
in the full model; a witness-only model can establish only existence.
"""
import argparse
import hashlib
import re
from pathlib import Path

PIN = "41b3d67d31f2a291e2de3210a2533dcc91f0aa7fe46df07ed2bbb3904316e7dc"
BASE = Path(__file__).with_name("mbox_v2.spthy")
OPEN = {"ProvisionOrigin", "Provision", "ClientOpen", "ServerReply", "ClientComplete", "ServerConfirm"}
REVEAL = {"RevealPSK", "RevealStatic"}
RESUME = {"ClientResumeOpen", "ServerResumeReply", "ClientResumeComplete", "ServerResumeConfirm"}


def blocks(text, kind):
    matches = list(re.finditer(rf"(?m)^{kind} (\w+):", text))
    return {m[1]: text[m.start():matches[i + 1].start() if i + 1 < len(matches) else len(text)].strip()
            for i, m in enumerate(matches)}


def single(event, arity):
    a = [f"a{i}" for i in range(arity)]
    b = [f"b{i}" for i in range(arity)]
    return (f'restriction WitnessSingle{event}:\n'
            f'  "All {" ".join(a + b)} #i #j.\n'
            f'    {event}({",".join(a)})@i & {event}({",".join(b)})@j ==> #i = #j"\n')


def generate(out):
    raw = BASE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PIN:
        raise SystemExit("Original v0.5 model hash mismatch; refusing to generate")
    original = raw.decode()
    rule_start = original.index("rule ProvisionOrigin:")
    lemma_start = original.index("lemma honest_handshake_reachable:")
    header = original[:rule_start]
    rules = blocks(original[rule_start:lemma_start], "rule")
    lemmas = blocks(original[lemma_start:original.rindex("\nend")], "lemma")
    assert set(rules) == OPEN | REVEAL | RESUME
    assert len(lemmas) == 12
    single_open = [("Profile", 2), ("EarlyOpen", 2), ("ServerCandidate", 7)]
    jobs = {
        "honest_handshake_reachable": (OPEN, single_open),
        "honest_resume_reachable": (OPEN | RESUME, single_open + [("ResumeIssued", 3), ("ResumeCandidate", 8)]),
        "late_compromise_reachable": (OPEN | REVEAL, single_open),
        "early_open_not_forward_secret": ({"ProvisionOrigin", "Provision", "ClientOpen"} | REVEAL,
                                          [("Profile", 2), ("EarlyOpen", 2)]),
    }
    out.mkdir(parents=True, exist_ok=True)
    files = {}
    for name, (enabled, restrictions) in jobs.items():
        lemma = lemmas[name]
        assert re.search(r"(?m)^\s*exists-trace\s*$", lemma)
        witness_header = header.replace("MBox_RC1_Control_Resume_V2", "MBox_Witness_" + name)
        body = "\n\n".join(block for name_, block in rules.items() if name_ in enabled)
        witness = (witness_header + body + "\n\n/* WITNESS ONLY: restrictions remove traces, never add them. */\n"
                   + "\n".join(single(*r) for r in restrictions) + "\n" + lemma + "\n\nend\n")
        files[name + ".spthy"] = witness
    # Add only action facts: do not touch any premise or conclusion of a rule.
    full = original.replace("MBox_RC1_Control_Resume_V2", "MBox_RC1_Full_Sources_V06", 1)
    edits = {
        "ServerCandidate(c,~sid,xpub,ypub,kc,ku,kd) ]->":
            "ServerCandidate(c,~sid,xpub,ypub,kc,ku,kd), SentSessionId(~sid,ct2) ]->",
        "ResumeCandidate(c,root,~sid,xpub,ypub,kc,ku,kd) ]->":
            "ResumeCandidate(c,root,~sid,xpub,ypub,kc,ku,kd), SentSessionId(~sid,ct2) ]->",
        "ClientComplete(c,sid,xpub,ypub,kc,ku,kd) ]->":
            "ClientComplete(c,sid,xpub,ypub,kc,ku,kd), RecvSessionId(sid,ct2) ]->",
        "ClientResumeComplete(c,root,sid,xpub,ypub,kc,ku,kd) ]->":
            "ClientResumeComplete(c,root,sid,xpub,ypub,kc,ku,kd), RecvSessionId(sid,ct2) ]->",
    }
    for old, new in edits.items():
        assert full.count(old) == 1, old
        full = full.replace(old, new, 1)
    source = '''/* CONJECTURE, not an axiom. Prove with raw sources first.
   The KU alternative deliberately allows attacker-chosen session identifiers.
   Never count a downstream proof as complete unless this lemma is verified. */
lemma received_sid_sources [sources]:
  "All sid ct #i. RecvSessionId(sid,ct)@i ==>
     (Ex #j. KU(sid)@j & #j < #i)
     | (Ex #j. SentSessionId(sid,ct)@j & #j < #i)"

'''
    full = full.replace("lemma honest_handshake_reachable:", source + "lemma honest_handshake_reachable:", 1)
    files["full_sources.spthy"] = full
    files["full_original.spthy"] = original
    # Split the conjunction of three secrecy goals without restricting any trace.
    # Keep every original lemma verbatim for comparison.
    split = []
    for scope in ("honest", "resume"):
        name = f"matching_{scope}_session_secrecy"
        head, sep, tail = lemmas[name].partition("==>")
        expected = " (not (Ex #k. K(kc)@k) & not (Ex #l. K(ku)@l) & not (Ex #m. K(kd)@m))\""
        assert sep and tail.strip().startswith(expected.strip()), name
        for label, key in (("control", "kc"), ("up", "ku"), ("down", "kd")):
            split.append(head.replace(f"lemma {name}:", f"lemma matching_{scope}_{label}_secrecy:", 1)
                         + f'==> not (Ex #t. K({key})@t)"')
    split_text = original[:original.rindex("\nend")] + "\n\n" + "\n\n".join(split) + "\n\nend\n"
    files["full_split.spthy"] = split_text.replace("MBox_RC1_Control_Resume_V2", "MBox_RC1_Full_Split_V06", 1)
    # Round-trip verify that instrumentation did not change original rules/lemmas.
    stripped = full.replace("MBox_RC1_Full_Sources_V06", "MBox_RC1_Control_Resume_V2", 1).replace(source, "", 1)
    for old, new in edits.items():
        stripped = stripped.replace(new, old, 1)
    assert stripped == original
    for name, model in files.items():
        path = out / name
        if path.exists() and path.read_text() != model:
            raise SystemExit(f"Refusing to overwrite modified model: {path}")
        path.write_text(model)
    (out / "SHA256SUMS").write_text("".join(f"{hashlib.sha256(model.encode()).hexdigest()}  {name}\n"
                                             for name, model in sorted(files.items())))
    print(f"Generated {len(files)} models in {out}")
    print("Structural checks PASS; no Tamarin proof has been executed by this generator.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    generate(parser.parse_args().output)
