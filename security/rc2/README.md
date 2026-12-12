> **Current research checkpoint:** [RESEARCH_NEXT.md](RESEARCH_NEXT.md) records the successful Lean v3.2 RESUME proof and the remaining goals. The text below describes the earlier checkpoint.

# MBox RC2 — minimal formal-research checkpoint (2026-12-12)

Work in progress, not a release or a complete proof of MBox security.
Lab upstream snapshot and branch base: `d560aff996567faafc68569a97faaae097cbe711`. See `SOURCE_REVISIONS.json`.
Original joint model: `mbox-rc2-formal/noise-control-bridge-v1/models/08_joint_noise_bind_resume.spthy`.
SHA-256: `a056a77791e9783873087ff1fc76a041f874c4a1a76c47487eb2c9a2cc537429`.

## What is actually established

`evidence/results.tsv` is the checkpoint status, not a proof checker.
Five original structural lemmas were reported verified in Tamarin 1.12.0 /
Maude 3.5.1; their exported theories are in `proofs/structural/`. Individual
exported theories can contain other unproved goals (`by sorry`); these are
not certifications. Respect the original lemma order and check all reused
premises when reproducing. The six remaining original all-traces goals are open.

`joint_honest_resume_reachable` was automatically found in a restricted model
(20 steps) and reloaded (33 steps, successful wellformedness checks). The source
saturation limit was reached; this warning remains part of the evidence.
The generic MSR trace-erasure theorem and concrete 17-rule target certificate
were kernel-checked in Lean, using standard axioms only. This does not verify
Tamarin, its parser, the Python translation, or implementation refinement.
`joint_aux_authorized_received_mac` was searched and replayed in the action-only
extension; `joint_aux_received_mac_origin` timed out. The auxiliary is not a
seventh original goal. No restricted-model universal security result is claimed.

## Minimal source and evidence layout

The active Noise/control bridge module is kept as source, including open
research goals. Other models in that module are research inputs, not blanket
claims of verification. Original raw logs, caches, upstream copies, historical
experiments, older patches, and failed search outputs remain in the maintainer's
private verified backup. No raw logs are required to read this checkpoint.
`evidence/provenance.tsv` maps selected artifacts to their original paths/hashes;
`SHA256SUMS` verifies this package, not theorems.

## Reproduction (interim)

This is NOT yet the final RC1-style one-command verification suite. Historical
lab runners have absolute paths and dependencies on the private evidence tree;
those scripts are preserved as sources for later porting, not as standalone
public entry points. Do not equate checksum validation with proof verification.
Reproduce in a dedicated resource-limited environment with the recorded tool
versions. Use no more than 32 GiB RAM / 2 CPUs / no swap for Tamarin, 4 GiB for Lean.

- For the structural proof exports, reload the saved theories in the original
  lemma order (without `--prove`), check the exact lemma result, wellformedness,
  and all `[reuse]` dependencies. These extracted files were not reloaded during
  packaging. A fresh complete replay will be part of the final public suite.
- For reachability, reload `proofs/reachability/search.spthy` with
  `--derivcheck-timeout=300 --saturation=5` (without `--prove`); check the exact
  target and wellformedness. The two saved proof representations are retained
  because the search hash is pinned and replay is independently recorded.
- For the authorization auxiliary, reload `proofs/authorization/search.spthy`
  with the same options. The target is only the first auxiliary.
- Lean sources and the generated `Certificate.lean` are in
  `rc2-projection-formal-v1/`. In a writable copy with the recorded toolchain,
  run `python3 test_parser.py`, `lean -o Projection.olean Projection.lean`,
  then `LEAN_PATH="$PWD" lean Certificate.lean` and check its axiom report.
  The certificate generator is `run.py` (`certificate(original, restricted)`);
  the two inputs are the original joint model and `proofs/reachability/restricted.spthy`.
  The original `run.py` main program expects the lab evidence layout.

Final work: complete the six original universal goals; consolidate the older
research layers, prove model-to-code correspondence where required, and test a
portable verification entry point in a fresh environment. No claim of complete
computational cryptographic security or verified Go/Android code is made.
