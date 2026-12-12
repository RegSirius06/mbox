# RC2 formal verification — continuation checkpoint (2026-12-12)

**Read this file first.** Continue from Lean v3.2, not from historical attempts
or from a new protocol model. This checkpoint is research in progress, not a
completed security claim or release. Protocol source revision:
`d560aff996567faafc68569a97faaae097cbe711`.
Original theory: `mbox-rc2-formal/noise-control-bridge-v1/models/08_joint_noise_bind_resume.spthy`
(SHA-256 `a056a77791e9783873087ff1fc76a041f874c4a1a76c47487eb2c9a2cc537429`).

## Current results (6 earlier results + 1 in explicit Lean semantics)

| Original goal | Status and scope |
|---|---|
| `joint_server_root_chain` | Tamarin verified reported; saved proof |
| `joint_client_root_chain` | Tamarin verified reported; saved proof |
| `joint_registered_output_scope` | Tamarin verified reported; saved proof |
| `joint_registered_key_families_disjoint` | Tamarin verified reported; saved proof |
| `joint_matching_bind_has_matching_noise` | Tamarin verified reported; saved proof |
| `joint_honest_resume_reachable` | Automatic Tamarin search and replay in a restricted model; verified Lean MSR projection; saturation warning retained |
| `joint_resume_authorization_origin` | Lean v3.2: exact four-alternative formula proved in `MBoxPSK.Wire.original_resume_authorization`, from the stronger two-alternative result `Wire.resume_indexed`; Tamarin correspondence remains a trust boundary |
| `joint_bind_origin` | OPEN — both directions |
| `joint_completed_origin_or_credentials` | OPEN |
| `joint_matched_control_knowledge_requires_reveal` | OPEN |
| `joint_matched_directional_secrecy` | OPEN — both directions/keys |
| `joint_clean_resume_registration_chain` | OPEN as an unconditional property; conditional `final_from_contracts` verified |

Do not label the seven results as seven direct Tamarin verifications. Earlier
exported structural proofs require final independent replay with all reuse
dependencies checked. See the historical README and evidence/results.tsv for
that checkpoint. The v3.2 runner was successfully executed on Ubuntu using
Lean 4.19.0: 15/15 tests, 15/15 modules and 26 audited axiom reports; final marker
`LEAN_EXPLICIT_MSR_RESUME_FORMULA_OK`. See `evidence/lean-v3.2/`.

Additional results: the earlier authorization structural auxiliary is in
`proofs/authorization/`; `joint_aux_initial_observation_pairs` was searched
and replayed in the original theory. `composition/JointComposition.lean` has
an axiom-free conditional proof of the last original goal. Its source is
kept with the matching input and evidence, not the failed wire-ID experiments.

## Start here

1. Read `lean-joint-v3.2/README.md`, `Wire.lean`, `Linear.lean`, `Algebra.lean`,
   `Message.lean`, `Trace.lean`, `Authorization.lean`, `Rules.lean`,
   `generated/Invariant.lean` and `generated/ExactResume.lean` in that directory.
2. Reuse the pinned rules and the proven explicit MSR model. First prove
   `joint_bind_origin` in both directions. Preserve the exact arguments and
   strict event ordering, as well as all four alternatives in each implication.
3. Prove `joint_completed_origin_or_credentials`, then the two secrecy goals.
   Do not assume a server/client completion is honest or matching unless proved.
   Long-term PSK/static reveals can occur at any time in the secrecy goals;
   direct control-key reveals remain allowed. No directional, ephemeral or
   final chaining-key disclosure is modeled by the original theory.
   The guarded PSK invariant alone is insufficient for post-compromise secrecy.
4. Instantiate `final_from_contracts` on a single common trace with verified
   premises. The last goal does not require the two independent secrecy goals
   as premises; those are still mandatory research goals.
5. Close or explicitly delimit the shared semantic bridge: show that actual
   source-theory executions and event/knowledge formulas are represented by
   the Lean semantics, including attacker deduction modulo E, Fr, multiplicity,
   persistence and timing. A parser test or checksum is not this theorem.
   Do not mix Tamarin and Lean premises without justifying their common trace.
   Preserve the distinction from executable Go refinement and computational
   cryptographic security. No claim of those is currently established.

## Method and acceptance

The maintainer requires reproducible, machine-checked formal results. Extend
v3.2 using inductive invariants, generated local obligations and Lean tactics;
use independent proof search if helpful. Do not restart the prolonged series
of Tamarin heuristic/GC/auto-sources experiments (all failed for the difficult
universal goals). No manual witness in place of a proof, no weakened target,
no arbitrary session bound, no removal of attacker operations or compromise
rules, no unproved assumptions imported via reuse, no `sorry`, `admit`,
`native_decide`, or user axioms. A genuinely different abstraction requires a
proved transfer in the appropriate direction. Standard Lean axioms should be
audited. A timeout is not a counterexample and is not a proof.

Keep changes as small patches to the existing framework. Compile every new
module and audit dependencies before claiming success. Use an available Lean
4.19.0/4.26.0 toolchain, preferably 4.19.0 to match the successful lab run;
if not executable in your environment, say so and provide one coherent
fail-closed lab package, not a sequence of speculative syntax fixes. Keep
successful earlier sources and evidence immutable. The existing Ubuntu lab
has 96 logical CPUs, ~235 GiB RAM; Lean uses 4 GiB/2 CPUs per module with no swap.
Production source and main branches are not to be changed during this research.

Final acceptance is a clean, reproducible RC1-style verification suite for the
actual claims and assumptions, with source revision and proof artifacts, no
raw experimental logs or caches. Check model-to-release code changes and do
not advertise complete implementation security without the corresponding
proof. Continue with the four independent cryptographic goals first.
