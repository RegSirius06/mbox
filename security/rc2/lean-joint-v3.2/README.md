# MBox RC2 — Lean explicit MSR v3.2

This is the verified working source package for the RESUME origin result.
All Lean sources, Python generators, tests and pinned inputs are byte-identical
to the maintainer's successful v3.2 archive. Historical v2 reports have not been
copied. `generated/` is the deterministic, inspectable output of the generator,
not an independent handwritten model. The lab evidence in ../evidence/lean-v3.2
records the clean build on Lean 4.19.0.

## Verification

On the existing Ubuntu security lab, using Lean 4.19.0, Python 3 and user systemd:

```sh
sha256sum -c SHA256SUMS
python3 test_invariant.py
python3 test_source_formula.py
python3 run.py --original inputs/original.spthy --guard inputs/guard.py
```

The original runner is intentionally preserved, including its lab hostname
check and bounded cgroup execution. It rebuilds all 15 modules from source
and audits all 26 named axiom reports. No Tamarin search is launched. The final
marker is `LEAN_EXPLICIT_MSR_RESUME_FORMULA_OK`. The public one-command portable
suite remains release work; do not silently disable the resource guard.
For source-only regeneration on another host:

```sh
python3 run.py --prepare-only --original inputs/original.spthy \
    --guard inputs/guard.py --output /tmp/mbox-rc2-lean-generated
```

Choose a new output directory. Compare Invariant.lean, ExactResume.lean and
certificate.json with generated/.

## Proof and scope

Algebra.lean proves soundness of the symbolic valuation for Eqv; Message.lean
uses the quotient of terms by Eqv. The generated Invariant.lean contains the
17 parsed source rules, the 75/99 safe-slot fixed point and checked local
obligations. Trace/Fresh/Origin/Marker/Packet/Base/Rules/Authorization prove
origin in the monotone history model. Linear.lean preserves multiset resource
consumption and maps linear executions to that model. Wire.lean gives explicit
Fr allocation and consumption, linear In/Out, network receive/send and indexed
K observations, and proves simulation to the earlier semantics. ExactResume.lean
is generated directly from the original four-alternative RESUME formula.

The stronger theorem in this explicit symbolic model is that every
ResumeAuthorized(c,root,ep,rk) is preceded by ResumeProofIssued(c,root,ep,rk)
or RevealPSK(c). Neither static-key nor carrier-control-key reveal is prohibited.
All sessions are unbounded. Witness.lean is a constructive non-vacuity check
up to authorization; the full automatic Tamarin witness is preserved separately
in ../proofs/reachability, with the earlier projection proof.

The Lean result is **not** a Tamarin VERIFIED result. The bridge between actual
Tamarin execution semantics and this explicit model remains a trusted/reviewable
translation (parser/let expansion, Eqv, freshness, intruder rules including
merged KU/KD, persistence and event indexing). It is not a machine proof of the
Tamarin kernel, a computational reduction or a proof of Go implementation
refinement. The exact original 17-rule model is pinned by SHA-256
`a056a77791e9783873087ff1fc76a041f874c4a1a76c47487eb2c9a2cc537429`.
