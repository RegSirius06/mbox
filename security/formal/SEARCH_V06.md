# MBox RC.1 — v0.6 proof-search experiment

Applies after v0.4 + v0.5. This is a research-only addition. The original
`mbox_v2.spthy`, `verify.sh`, Lean, and production code remain unchanged.
The input hash is pinned to the v0.5 source, not a pretty-printed GUI export.

## Why two approaches

* The witness models retain the original equations, original selected rules
  and exact existential lemma. They remove rules irrelevant to the intended
  witness and restrict selected events to at most one occurrence. They do not
  add an honest channel, reveal a key, or change any cryptographic primitive.
  They remain on the adversarial network. Every trace of such a model is also
  a trace of the original model: the same sequence of ground rule instances
  is available in the original, and the same intruder deductions apply.
  Thus a verified existential lemma transfers to the original model. Failure
  in the subset does not refute the original lemma. Never use these models
  for universal security claims.
* `full_sources.spthy` keeps all twelve original protocol and reveal rules, all twelve
  original lemmas. It adds four action annotations and
  the candidate `received_sid_sources [sources]`. Erasing these added actions
  gives the original transitions; none of the new actions constrain a rule.
  The candidate states that a received SID was previously deducible by the
  intruder, or that the exact ciphertext originated at a server rule. It is
  not a restriction or axiom. It may fail or be insufficient; check it using
  the raw sources before relying on any downstream proofs. KU is used only
  for the internal source lemma, not for the original security claims.
* `full_split.spthy` is the original full model, with six extra lemmas
  separating CONTROL, UP, DOWN secrecy for initial and resumed sessions.
  The conjunction of the three split conclusions for each scope is exactly
  the original conclusion under the identical antecedent. No rule, attacker
  ability or original lemma is removed, and no new assumption is introduced.
  These checks do not depend on the experimental source lemma.
* `full_original.spthy` is a byte-for-byte copy for comparison and for
  `--auto-sources`. Any automatically generated source lemma must also be
  proved before using downstream results. Do not equate fewer partial
  deconstructions with a proof of security.

## Run (Ubuntu guest, not Proxmox)

```sh
export LAB="$HOME/mbox-security-lab"
export PATH="$LAB/tools/maude-3.5.1:$LAB/tools/bin:$PATH"
cd "$LAB/input/mbox-rc1-formal-v04/security/formal"
OUT="$LAB/reports/rc1-search-v06-$(date -u +%Y%m%dT%H%M%SZ)"
python3 search_v06.py "$OUT"
bash run_search_v06.sh "$OUT" witness honest_handshake_reachable
```

Run further witness checks and the simplest universal lemmas individually:

```sh
bash run_search_v06.sh "$OUT" witness honest_resume_reachable
bash run_search_v06.sh "$OUT" witness late_compromise_reachable
bash run_search_v06.sh "$OUT" witness early_open_not_forward_secret
bash run_search_v06.sh "$OUT" full server_accept_unique
bash run_search_v06.sh "$OUT" full resume_activation_unique
bash run_search_v06.sh "$OUT" full matching_honest_control_secrecy
# Analogous full checks: matching_honest_up_secrecy,
# matching_honest_down_secrecy, matching_resume_{control,up,down}_secrecy.
```

Then, independently, compare the precomputation on the full model:

```sh
bash run_search_v06.sh "$OUT" sources-precompute
bash run_search_v06.sh "$OUT" sources-prove
# Optional alternative, only after inspecting previous diagnostics:
bash run_search_v06.sh "$OUT" auto-precompute
```

Defaults: 16 RTS capabilities, 48 GiB hard memory limit, no task swap,
20-minute runtime, 300-second derivation check timeout, 30 proof-depth
bound. These are engineering choices, not assumptions of any lemma.
A complete proof may be found within a finite proof-depth bound; any
remaining branches are incomplete, not evidence of security. Each run
uses a distinct systemd unit and saves its own log. Run sequentially.
No `MemoryHigh` is set: the prior run spent most of its time throttled
near that threshold. Hard memory limit covers the entire service cgroup.
If a proof is incomplete, inspect its exact log before raising limits.

## Important gaps

The model does not yet verify arbitrary byte encodings, actual AES-GCM
bounds, local interfaces, subscription refresh, or the complete APTCP
lifecycle. `honest_resume_reachable` as originally written does not itself
require the matching `ClientResumeComplete` event; the original agreement
lemma is separate and still needs proof. No results of this experiment are
claimed until the local Tamarin runs are checked.
