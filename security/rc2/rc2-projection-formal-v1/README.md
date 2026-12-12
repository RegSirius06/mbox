# MBox RC2 — existential trace projection, v1

This package formalizes the transfer of `joint_honest_resume_reachable`
from the restricted theory into the original theory. It supplies **no concrete
execution witness** and does not change the original protocol, run a new Tamarin
search, or add an axiom of reachability.

## Run in the existing security lab

```sh
python3 test_parser.py
python3 run.py
```

The runner is intentionally pinned to the original model SHA-256
`a056a77791e9783873087ff1fc76a041f874c4a1a76c47487eb2c9a2cc537429`,
the saved Tamarin search proof SHA-256
`18ffe73362f52e624b963de616746d470f2b686a78512aaa14e53fd9dced1a80`,
and the recorded lab evidence. It requires the already installed Lean 4
and systemd user cgroups. Use `--lean /path/to/lean` if needed. No network
access is required. Each Lean compilation runs under a 4 GiB memory cap,
zero swap, 200% CPU quota, and 300 s wall-time limit.

Expected final marker (only after successful kernel checks and axiom audit):

```
REACHABILITY_TRANSFER_VERIFIED_IN_LEAN
```

A failure is not a proof. `PENDING_LEAN_CHECKS` is not a successful status.

## What the proof checks

`Projection.lean` defines multiset rewriting over an arbitrary term domain,
with linear and persistent facts, shared ambient (intruder/freshness) rules,
and labelled traces. It proves preservation of enabledness, multiplicity,
freshness and complete finite executions under erasing private auxiliary facts.
It also proves preservation of ordered observable events, disequalities and
negative-event conditions after removing auxiliary-only labels. The reduced
execution need not be a particular hand-constructed sequence. There is no
bound on the number of steps in the generic theorem.

`run.py` reads both actual `.spthy` inputs independently, repeats the original
bytewise projection check, and generates `Certificate.lean`. Lean checks
that all 17 schemas match after erasing the seven private predicates, that
both headers and the target formula match, and that the concrete target has
only original positive event names. The formula parser is specialized to the
pinned input: eight existential events in strict order, two disequalities and
three negative existential events. The generated concrete theorem
`rc2_reachability_transfer` instantiates the generic proof. All finite equality
checks use kernel-checked reduction, not `native_decide`.

The original has no trace restrictions; the restricted theory may impose
additional restrictions. Forgetting these additional restrictions is sound
in the existential direction only. No universal safety theorem is inferred
from this restricted model.

## Reproduction and evidence

The output directory under `~/mbox-rc2-formal/results/logs/` contains the exact
inputs, generated certificate, Lean sources and compiled modules, axiom audit,
commands, tool version, prior Tamarin search/replay artifacts and hashes.
After a successful run, in that directory:

```sh
sha256sum -c SHA256SUMS
```

The saved `generic.command` and `concrete.command` record the exact resource-
guarded invocations used for compilation; they are local to the lab and use
its installed Lean toolchain. `test_parser.py` contains regression tests for
the specialized parser on a synthetic fixture, not a proof of the parser.

## Trust boundary and limitations

This is a Lean proof of an MSR projection theorem plus a concrete finite
certificate, NOT a verified parser or full mechanization of Tamarin's own
implementation. The term semantics/equational theory and admissibility of
ground substitutions are parameters shared by both models. The common
intruder/freshness rules must be fixed by erasure (they do not mention the
seven private names); this is explicit in the concrete theorem. The Python
translation of the pinned theory and formula, and the connection between
Tamarin's verified result and the MSR semantics, remain trusted interfaces.
The saved Tamarin proof is checked by the existing Tamarin replay evidence,
not by a Tamarin proof checker implemented in Lean. The Tamarin binary and
its dependencies remain trusted. The existing saturation-limit warning is
retained in the evidence. No claim is made about Go/Android code refinement,
computational cryptographic security, or the remaining universal goals.

The Python tests were run in the preparation environment. Lean and Tamarin
are not installed there. The kernel checks must be run in the lab before
reporting this package's theorem as verified.
