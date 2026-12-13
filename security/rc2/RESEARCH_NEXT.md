# MBox RC2 formal verification — completed research checkpoint v3.3


> **Current publication status:** the v3.3 source verification is complete and merged into `develop/rc.2` by merge commit `ebbb5a9e6e657f11d6271e8b4d1001dcccb7590c`. The human-readable theorem catalogue is [THEOREMS.md](THEOREMS.md) / [THEOREMS.ru.md](THEOREMS.ru.md); the architecture boundary is [ARCHITECTURE.md](ARCHITECTURE.md) / [ARCHITECTURE.ru.md](ARCHITECTURE.ru.md). The twelve v3.3 claims are no longer open proof goals. Further work, if undertaken, must be labelled as new research rather than a condition for closing this pinned claim set.


**Status: COMPLETE for the 12 claims in the pinned RC2 joint source theory.**
All 11 universal claims and the one existential reachability claim have
`LEAN_SOURCE_PASS` in the final Ubuntu security-lab evidence. There is no open
theorem in this fixed 12-claim research scope. This is a result about the
formalized symbolic source semantics described below; it is not a proof of the
security of the complete executable MBox release.

## Pinned inputs and publication

- Repository: `RegSirius06/mbox`
- Research branch: `research/rc2-formal-minimal`
- Previous research checkpoint: `b3d5fa80e23d2f6a20a7de302ad6db994777d168`
- Protocol revision: `d560aff996567faafc68569a97faaae097cbe711`
- Source theory: `noise-control-bridge-v1/models/08_joint_noise_bind_resume.spthy`
- Source-theory SHA-256: `a056a77791e9783873087ff1fc76a041f874c4a1a76c47487eb2c9a2cc537429`
- Verification package: `lean-joint-v3.3/`
- Final lab evidence: `evidence/v3.3/`

Original input archive SHA-256:
`94936afdd84849ee132332fbac751f74baff59c6948cfdd465d619d912dceaf0`

Compact final evidence archive SHA-256:
`c4bcdf4016deb7c22c8b5ca70f0db210433455329024b19127e4ec528b578afe`

## Final Ubuntu security-lab acceptance

The package's `verify.sh` was run from a fresh extraction on
`mbox-sequrity-lab` with Lean 4.19.0. It completed with the exact marker
`MBOX_RC2_LEAN_SOURCE_12_OK`.

- 34 Lean modules compiled from source and replayed by the Lean kernel.
- 2,458 declarations replayed, including 1,294 theorem declarations.
- 77 named axiom-dependency reports audited.
- Only `propext`, `Quot.sound`, and `Classical.choice` occur in those reports.
- No `sorryAx`, `sorry`, `admit`, `native_decide`, or user-declared axioms are
  accepted by the verification script.
- 24 regression tests passed.
- The 17 rule schemas, fixed-point invariant, certificate, authorization
  formula, and all 12 source formulas were regenerated and compared with the
  pinned artifacts.
- The source-theory SHA-256 remained unchanged.

The detailed compact reports are in `evidence/v3.3/`: `status.tsv`,
`claims.tsv`, `axioms.tsv`, `summary.txt`, `lean-version.txt`,
`package-SHA256SUMS`, `package-revisions.json`, and a manifest for this compact
evidence directory. The package's own `SHA256SUMS` covers its complete source
package, including the optional precompiled study artifacts. The verifier
ignores those precompiled artifacts and builds all 34 modules from source.

To reproduce on the designated lab host as an unprivileged user with Lean
4.19.0 installed:

```bash
cd security/rc2/lean-joint-v3.3
bash verify.sh
```

Expected final marker: `MBOX_RC2_LEAN_SOURCE_12_OK`.

## Completed theorem set

All rows below are `LEAN_SOURCE_PASS` in `evidence/v3.3/claims.tsv`.

| Original claim | Quantifier | Result |
|---|---|---|
| `joint_server_root_chain` | all traces | Proved |
| `joint_client_root_chain` | all traces | Proved |
| `joint_registered_output_scope` | all traces | Proved |
| `joint_registered_key_families_disjoint` | all traces | Proved |
| `joint_matching_bind_has_matching_noise` | all traces | Proved |
| `joint_resume_authorization_origin` | all traces | Proved |
| `joint_bind_origin` | all traces | Proved, both directions |
| `joint_completed_origin_or_credentials` | all traces | Proved |
| `joint_matched_control_knowledge_requires_reveal` | all traces | Proved |
| `joint_matched_directional_secrecy` | all traces | Proved for both directional keys |
| `joint_clean_resume_registration_chain` | all traces | Proved |
| `joint_honest_resume_reachable` | exists trace | Proved with a concrete 37-step source-semantics witness |

The top-level theorem is `MBoxPSK.Source.verified_theory` in `Theory.lean`.
`Source.safety` establishes the conjunction of the 11 universal claims for
arbitrary executions of `Source.Exec`. `Source.joint_honest_resume_reachable`
provides the existential witness directly in `Source.Exec`. The 37-step
witness is only for reachability; no universal theorem is bounded by that
length or by a session count.

The earlier Tamarin experiments and saved Tamarin results are historical
supporting material. The v3.3 status is deliberately named
`LEAN_SOURCE_PASS`, not `Tamarin VERIFIED`: the final proof suite is checked
by Lean against the formalized source semantics and does not claim that
Tamarin's optimized search or proof replay was verified.

## What the semantic bridge establishes

The pinned `.spthy` input is read by the Lean parser in `Parser.lean`. The
kernel checks exact reconstruction of this input, all 17 rule schemas, and
all 12 trace formulas. The formal source semantics models fresh-name
allocation, linear multiset consumption, persistent premises, protocol
rules, attacker input/output, message deduction modulo the specified
pairing, symmetric-decryption, and Diffie–Hellman equations, event labels,
and trace indices.

`Source.simulation` embeds each source execution into the ground semantics;
`Ground.simulation` then constructs a wire execution preserving observations
for every event and index. This is a forward simulation for universal claims.
The existential reachability result is separately witnessed in the source
semantics itself. The attacker model includes arbitrary public recipes and
the specified disclosure rules; the proofs do not impose a session bound or
remove the modeled attacker operations.

## Explicit trust boundary and non-goals

The correspondence between the formalized source semantics and the intended
Tamarin language remains a review obligation. In particular, this project
does not verify Tamarin's Haskell parser, Maude, variant generation, optimized
deduction search, or Tamarin proof replay. The small Lean reader is checked
for this pinned input and grammar fragment; it is not a verified compiler for
arbitrary `.spthy` files. The bridge and its built-in signature should be
independently reviewed against the Tamarin language specification if a
stronger assurance claim is desired.

The 12 theorems do **not** establish:

- a refinement proof from this symbolic model to the executable Go or Android
  implementation;
- computational cryptographic security or a reduction to concrete
  cryptographic assumptions;
- security of activation, HTTP/data-plane handling, real network traffic,
  availability, network changes, or the complete VPN deployment;
- any property of the planned mesh extension.

The recorded source-to-`develop/rc.2` comparison found changes in Android,
installer, documentation, tests, and helper tooling, with no Go file in that
file-name diff. That observation is not an implementation-refinement proof.

## What happens next

**No additional proof-search or mathematical experiment is required to close
the 12 claims above for the pinned source theory and the declared Lean
semantics.** Do not restart the old Tamarin heuristic/GC/auto-sources search
campaign for these already closed goals.

The v3.3 source package and final lab evidence have been merged into
`develop/rc.2` by PR #68. The human-readable theorem catalogue and architecture
boundary are published alongside the immutable package. The current
documentation pass describes the completed results without changing the
source model, Lean package, evidence manifests or executable implementation.

If the project later chooses to strengthen the assurance boundary, that is a
new, explicitly scoped research task: (1) formalize or independently review
the correspondence to the Tamarin language semantics; (2) prove a refinement
from the pinned source model to the actual Go/Android implementation; or (3)
develop a computational-security argument. None of these is silently
claimed by this completed 12-theorem checkpoint.

## Canonical status file

This repository-level `security/rc2/RESEARCH_NEXT.md` is the current status.
The `RESEARCH_NEXT.md` copied inside the original v3.3 archive is a historical
v3.2 continuation snapshot and is superseded by this file. The v3.3 package's
source and evidence manifests remain immutable; explanatory material belongs
beside the package.
