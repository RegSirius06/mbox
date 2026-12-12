# MBox RC2: remaining Noise output interface obligations

Research anchor: `38c26743f70ad8b8c118eff1be0603c987f2349e`.
The transport directories and dependencies at that revision were checked
against `d560aff996567faafc68569a97faaae097cbe711` in the previous review.
A subsequent GitHub tree comparison through `ccdb2d84928ae07ec28fefd8dd8a89bb8e48e8a9` also found the transport code and dependency trees unchanged. The additional physical leak audit is a separate Android release obligation, not covered by these theorems.
This package adds files only. It never edits the earlier proofs, production
source, the GitHub repository, or lab evidence.

## Why this is not another isolated fresh-carrier proof

The existing ResumeChain and DataPlane theories imported independent fresh
carrier key names. Those proofs cannot by themselves establish that the
actual symbolic Noise key schedule produces matching, secret, separated
outputs. These are obligations on the DH/key schedule, not on the abstract
counter or registry state machine. The old initial Noise theory has a
conditional late-compromise control-key result, but does not state the full
matched output contract for both directional keys. The old large resumed
Noise/Bind model was not completed.

`06_initial_output_contract.spthy` retains the nine initial transition rules
of the locally corrected `01_noise_export.spthy`. Only goal declarations and
the theory name differ. The new goals are independently proved; old proof
counts are not inflated. They ask for matching *registered* candidates,
matched control secrecy up to direct reveal, matched UP/DOWN secrecy,
server-output scope uniqueness, cross-family separation, and an honest
late-credential-compromise witness.

`07_resumed_output_contract.spthy` retains the actual symbolic resumed
handshake, authorization and registration rules from the locally corrected
`03_resume_bridge.spthy`, and the same provisioning and disclosure rules.
It replaces the initial handshake and Bind state machine by an explicit
`ImportBoundRoot` interface with a shared control key derived from an opaque
root chaining secret and transcript. It does NOT import the new resumed
carrier's UP, DOWN or control keys as independent fresh names: these are
computed by the modeled PSK/DH/transcript/exporter schedule. A reveal of
the old root control key is enabled. The bound-root interface is conditional
and needs its own justification in a common protocol trace. It models live
bound roots only, without expiration, closure or identity-policy races.

The nine resumed goals cover the bound root and proof origin (with explicit
compromise exceptions); origin in the actual resumed handshake and prior
server authorization; client agreement on a registered candidate or prior
credential compromise; matched control and directional secrecy; uniqueness
of a registered key scope from any one same-family output; cross-family
separation; root/new control separation; and a witness of a matching resume
followed by credential and old-root control disclosure. The root/new scope
claim applies to imported roots in this theory; it is NOT a cross-theory
proof about actual initial Noise roots. No lemma is assumed by a restriction
or marked reuse/sources. No claim is made that the new goals are already
verified. Failure, timeout and a missing result remain open obligations.

## Threat and abstraction boundaries

Both theories use ideal Dolev-Yao DH, symmetric encryption, and free symbolic
key-derivation constructors. The modeled key schedule is a structural
abstraction of the audited source, not a byte-level or computational
implementation proof. Root SID disclosure and the existing profile and
credential compromise rules remain. Matched-pair secrecy only applies to
the exact matching honest endpoint output tuple. Unmatched/forged outputs
under credential compromise must not be identified with clean matched keys.
The theories do not reveal ephemeral exponents, the final chaining secret,
or split keys directly. In the later data-plane interface, direct split and
UDP key disclosure are separate modeled cases. To transfer these results to
a common trace, preservation of attacker deductions and the precise reveal
mapping under the additional key uses still have to be justified. Mere
pointwise secrecy does not prove a joint trace simulation. This package
does not claim such a simulation, a full Noise/Go refinement, or PFS after
arbitrary session-state compromise. The absence of concrete AES/HMAC
collisions is not proved by symbolic term injectivity.

## Run in the existing Ubuntu lab

    python3 run-noise-outputs.py --check
    python3 run-noise-outputs.py

Or independently:

    python3 run-noise-outputs.py --group initial
    python3 run-noise-outputs.py --group resume
    python3 run-noise-outputs.py --group resume --only resume_matched_split_secrecy

No old proof is re-run. Every job uses a checked cgroup memory.max <= 4 GiB,
zero swap and CPUQuota <= 200%, with two RTS capabilities. Default time cap
120 seconds per job. On TIMEOUT collect the other independent results. On
model/resource/other proof failure stop; do not increase memory. Logs and
model digests are saved in a new results/logs/rc2-noise-outputs-v1 run folder;
status rows are persisted individually. The runner imports the already used
resource guard and result classifier from run-data-plane.py, but does not
execute that runner. A successful parse is not a proof.

## Explicit remaining release obligations

1. Prove these two output contracts (six plus nine goals). Reuse earlier
   evidence only for exactly the same rules/formulas; no cross-theory [reuse].
2. Establish the initial Noise-to-Bind and RESUME-to-data-plane common-trace
   mapping, preserving key ownership, event order and adversary deduction,
   including unmatched, disclosed and retired states. Either prove a joint
   symbolic model, or a genuine simulation; don't add the wanted result as
   a projection assumption. Check record/epoch owners, full bundle context,
   successful/failed encryption calls, and concurrent replay handling.
3. Reconcile the remaining implementation obligations against the pinned
   Go/Android code. Where only tests/source review exist, label the evidence
   accordingly. Assemble a scoped RC2 theorem and reproducible evidence.
   Do not confuse this with a proof of every program execution, cryptographic
   reduction, or availability under a network adversary who can drop all
   packets. Operational release requires a separate explicit decision.
4. Mesh: preserve the existing checked graph foundation. Dynamic topology,
   authorization/revocation, route replacement, and endpoint-only secrecy
   require a defined future protocol and threat model. Their generic
   mathematical contracts can be prepared independently of RC2 release;
   deployment/refinement cannot be claimed for non-existent code.
