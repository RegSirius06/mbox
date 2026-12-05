# MBox RC.1 — symbolic verification report and reproducibility

**Status (2026-12-05):** all 13 assertions of the unrestricted symbolic
handshake/resume theory verified in one Tamarin run. The source lemma was
also verified independently. This is a result about the model, not a
computational reduction or a proof of the Go/Android implementation.

Base code: `14a7ced0b762ef271e0ddf9f35b518075bf79b16`. The model concerns
hardening P1–P5 in the v0.4 patch, with v0.5 trust-boundary clarification
and v0.6 action-only instrumentation. See [FORMAL_SECURITY.md](../FORMAL_SECURITY.md)
for the key schedule, assumptions, engineering changes and threat model.

## Model and dependency structure

The readable source is [mbox_verified.spthy](mbox_verified.spthy). Its 12
multiset-rewriting rules and 13 formulas match the frozen replay inputs.
`mbox_v2.spthy` is the historical, uninstrumented v0.5 model; v0.6 search
scripts are retained as research tools, not the acceptance gate.

Write T for the theory (rules, equations and built-in symbolic DH and
adversary deduction), S for `received_sid_sources`, and P_i for the other
12 assertions (universal statements or existential witnesses as specified).
The proof architecture is:

1. Verify T |= S by induction in a theory with S as the **only** lemma,
   annotated `[use_induction]`, without `[sources]`, `[reuse]` or added trace
   restrictions. S states that before a received SID/ciphertext event, the
   adversary knew the SID or a matching ciphertext was emitted by a server.
2. Verify T with S as a `[sources]` lemma, using the refined sources for
   ordinary properties. There are no other source lemmas, no `[reuse]`
   lemmas, and no trace restrictions. Every asserted property is checked in
   the same unrestricted theory. Since T |= S was independently established,
   using S does not remove any feasible trace of T. No ordinary theorem is
   used as a premise of S or of another ordinary theorem.
3. Accept only if the independent and joint runs both succeed, all expected
   statements are verified, wellformedness succeeds, and there is no `sorry`,
   incomplete or falsified proof. A successful process exit alone is insufficient.

Thus the inter-lemma dependency graph is acyclic **by construction**:
T → S → P_i (and T → P_i). Induction inside S is not an inter-lemma dependency;
its base case and inductive steps are checked by Tamarin. The independent
file and the full file have identical transition rules and source formula;
`replay.py` checks this against the readable model before running Tamarin.
The Tamarin semantics for source annotations are documented in the manual
([property specification](https://tamarin-prover.com/manual/master/book/007_property-specification.html),
[precomputation](https://tamarin-prover.com/manual/master/book/009_precomputation.html)).

## Recorded results

Tamarin 1.12.0, Maude 3.5.1. Tamarin reports revision
`82780bbaf3328a45f624ddb41e51bf75425f851c` with uncommitted changes (as reported
by the binary; the exact compiler environment and binary hashes were not
captured). The independent proof took 687.68 s, peak memory 31.5 GiB;
the combined proof took 894.71 s, peak memory 29.6 GiB. Both returned success,
no swap, all wellformedness checks successful, no `sorry` or incomplete proofs.
The full run contains a precomputation saturation-limit message; all proof
obligations nevertheless returned verified. These are lab-supplied logs,
not a claim of independent third-party execution.

| Assertion | Quantifier | Steps | Meaning |
|---|---|---:|---|
| `received_sid_sources` | all | 5288 | Proven source invariant |
| `honest_handshake_reachable` | exists | 11 | Matching completion/acceptance trace exists |
| `honest_resume_reachable` | exists | 22 | Matching root and resume authorization/activation trace exists |
| `late_compromise_reachable` | exists | 14 | Both credentials can be revealed after completion |
| `client_agreement_or_compromise` | all | 12 | Client completion implies preceding matching server candidate or modeled prior compromise |
| `server_agreement_or_compromise` | all | 8 | Server acceptance implies preceding matching client completion or prior PSK reveal |
| `server_accept_unique` | all | 8 | At most one acceptance event per credential and SID |
| `matching_honest_session_secrecy` | all | 42 | Matching initial session's control/up/down keys remain unknown to symbolic adversary |
| `matching_root_resume_tag_origin` | all | 77 | Authorization under matching root implies preceding honest issuance for that root/ephemeral |
| `matching_root_resume_activation_agreement` | all | 68 | Activation under matching root implies preceding matching client resume completion |
| `matching_resume_session_secrecy` | all | 45 | Matching resume session's control/up/down keys remain unknown |
| `resume_activation_unique` | all | 8 | At most one activation event per credential/root/SID |
| `early_open_not_forward_secret` | exists | 11 | Expected counterexample: early OPEN exposed after later reveal of both long-term credentials |

Total: 9 universal and 4 existential assertions, 5614 reported steps. The
separate source proof is a duplicate verification of one assertion, not a
14th theorem. The existential counterexample is a limitation, not a positive
security guarantee. The quantified formulas in the source are authoritative.

## Reproduction on a Linux lab machine

Install Python 3, Bash, GNU coreutils, Lean 4.19.0 (via elan and the checked-in
`lean-toolchain`), Tamarin 1.12.0, and Maude 3.5.1. Use the official installation
instructions and release distributions, not an arbitrary current build:
https://tamarin-prover.com/manual/master/book/002_installation.html ;
https://github.com/tamarin-prover/tamarin-prover/releases/tag/1.12.0 ;
https://github.com/maude-lang/Maude/releases ;
https://lean-lang.org/lean4/doc/setup.html . Make all executables available on
PATH. Record versions and binary hashes for your own reproducibility record.
The original lab binary revision metadata above is not a reproducible build
recipe; version-matched binaries may differ and must pass replay themselves.

From the repository root:

```bash
cd security/formal
lean --version
tamarin-prover --version
sha256sum "$(command -v tamarin-prover)" "$(command -v maude)"
OUT="$HOME/mbox-formal-replay-$(date -u +%Y%m%dT%H%M%SZ)"
THREADS=16 TAMARIN_TIMEOUT=2h bash replay.sh "$OUT"
```

This extracts the exact v0.8 inputs and archived logs, validates structure and
hashes, then runs the independent proof and complete proof in that order. It
stops on the first failure. The archive is compressed to avoid storing two
~33 MB proof scripts and two ~33 MB logs as uncompressed Git blobs. For manual
inspection without rerunning the prover:

```bash
python3 replay.py prepare "$HOME/mbox-formal-inspect-$(date -u +%s)"
```

That command only validates and extracts evidence; it does not prove anything.
The two Tamarin commands executed by `replay.sh` are equivalent to:

```bash
tamarin-prover "$OUT/archived/mbox_source_only.spthy" --prove \
  --derivcheck-timeout=300 --quit-on-warning +RTS -N16 -RTS
tamarin-prover "$OUT/archived/mbox_all.spthy" --prove \
  --derivcheck-timeout=300 --quit-on-warning +RTS -N16 -RTS
```

The lab previously used 16 and 64 RTS capabilities respectively, with 48 GiB
and 200 GiB cgroup ceilings; the replay default is a configurable 16. Peak
recorded usage was about 32 GiB; choose a dedicated machine with at least
48 GiB available and preferably more. For resource isolation on systemd Linux,
run the script as an ordinary user via a transient unit with MemoryMax and
MemorySwapMax=0; do not run it on a production VPN host. A timeout/OOM is an
incomplete result, not a counterexample. There is no `--bound` or witness-only
restriction in this final replay.

For the entire symbolic/invariant suite (including Lean and the separate
trust-boundary theory):

```bash
THREADS=16 TAMARIN_TIMEOUT=2h bash verify.sh \
  "$HOME/mbox-formal-suite-$(date -u +%Y%m%dT%H%M%SZ)"
```

For Linux implementation checks, from repository root with Go, Python pytest
and cryptography installed (no real credentials, no deploy):

```bash
FUZZ=1 LONG_TEST=1 bash security/check-linux.sh \
  "$HOME/mbox-linux-check-$(date -u +%Y%m%dT%H%M%SZ)"
```

The lab previously reported 13 Lean axiom reports and 9 verified Tamarin
boundary assertions. Those raw logs are **not** contained in the v0.8 archive;
run the suite above and retain the output separately. The 35 count refers to
13 reported Lean statements, 9 boundary assertions and 13 main-model assertions,
not 35 independent positive security guarantees.

## Remaining mathematical and engineering obligations

- Symbolic DH/KDF/AEAD/MAC are idealized. No computational AKE/key-independence
  proof or explicit multi-user AES-GCM advantage bound is supplied. See
  [COMPUTATIONAL.md](COMPUTATIONAL.md). No claim of computational security or
  a theorem of equivalence between the model and implementation follows.
- Model assumes authenticated initial provisioning of the relevant credentials.
  A trusted subscription URL alone does not establish the authenticity of
  subsequent fetches. The separate boundary model has conditional TLS and
  local read capabilities; see [BOUNDARIES.md](BOUNDARIES.md). It is not a
  composed end-to-end proof. Local IPC, sing-box/egress, runtime secret
  exposure, exact record encoding, concurrent lifecycle and Android trust
  storage require independent checks/refinement.
- Matching-session secrecy includes modeled long-term reveals but excludes
  ephemeral/chaining/session-key compromise. Early OPEN remains non-forward-
  secret under both long-term reveals. Replay allocation, availability, traffic
  analysis, route policy and loss/recovery timing are not proved by the main theory.
- P1/P2 change the wire handshake/control semantics; do not mix old and new
  peers or deploy without explicit coordinated compatibility/rollback tests.

This closes the stated symbolic model's proof obligations only. It does not
close the computational or code-refinement research obligations.
