# MBox RC2: joint initial Noise / Bind / resumed Noise

Research-only. This package never modifies the previous proofs, the running
server, the upstream repository, or lab evidence. Source anchor: d560aff;
transport previously checked identical through ccdb2d84928ae07ec28fefd8dd8a89bb8e48e8a9.

## Why a joint theory is necessary

The 6+9 Noise-output goals were verified in two distinct transition systems.
The resumed system imported a `BoundRootInterface` whose seed was fresh and
whose root was already bound. The earlier post-Noise contracts imported
independent key names. A theorem about either system is not automatically a
theorem about the union of their rules. This package removes the root import
and checks the actual modeled origin of the root in one common trace.

The new model consists of the nine initial rules from the verified
`06_initial_output_contract.spthy`, the five resumed-only rules from the
verified `07_resumed_output_contract.spthy` (excluding `ImportBoundRoot`),
and the three Bind rules from `03_resume_bridge.spthy`. Shared provisioning,
credential disclosures and carrier control disclosure are present only once.
The existing exact DH/KDF expressions are not edited. Bind consumes the real
initial pending endpoint facts and produces the bound facts consumed by
RESUME. Its MAC messages are visible to the symbolic adversary, as in the
old bridge; this deliberately overapproximates their real transport.
`JointRegistered` and `JointCompleted` add only observations of the existing
output tuple, including root and carrier IDs. The runner compares all 17
rules with their source rules modulo these action observations and
`no_precomp` annotations. The latter are search guidance, not restrictions.
See https://tamarin-prover.com/manual/master/book/011_advanced-features.html
(section Fact Annotations). Reducing source precomputation can help with
memory but may also make individual proofs slower. No success is assumed.

## Twelve obligations

Five reusable structural lemmas: real server root provenance, real client
root provenance, joint registered output scope, joint key-family separation,
and matching initial Noise output tuple for a matching pair of Bind events.
A clean, mutually bound, initial-and-resumed reachability witness prevents
vacuous success. Three reusable authentication lemmas address RESUME proof
origin, both Bind directions, and agreement of client completions with
registered outputs (explicit earlier compromise exceptions). Two secrecy
lemmas ask for the matched control and directional output properties in the
joint theory, allowing later credential disclosure and direct control-key
exposure. Finally `joint_clean_resume_registration_chain` asks for the
ordered, exact matching initial/Bind/RESUME chain preceding registration,
without relevant prior credential or root-control compromise.

A `[reuse]` formula is NOT presumed proved because it appeared in an older
file. The runner proves all reusable universal lemmas in order in the exact
joint model and stops on any failed or incomplete job. No `[sources]`,
restrictions, assumed proofs or cross-model reuse. The input hashes and
previous verified summary lines for all 6+9 earlier Noise goals are checked
as provenance evidence, not used as proofs of the new theory. Re-running
with `--continue-from <prior-run-directory>` may reuse ONLY the verified
prefix of the same model with matching tool versions, preserving old logs.

## Boundaries

Ideal free symbolic constructors and DH/symmetric-encryption equations,
not a byte-level or computational proof. The theory permits arbitrary
PSK/static disclosures and registered carrier control-key disclosure;
it excludes direct split-key, ephemeral and final chaining-key disclosure.
The latter exclusion is deliberate, consistent with the earlier handshake
models, and must be revisited before stronger claims. Root and carrier
state are not revoked/expired in this model. Initial server registration
is not equivalent to root Bind or physical activation. A registered RESUME
is not automatically active or current. Matched-pair secrecy does not claim
secrecy of unmatched or forged candidate keys. No HTTP, frame activation,
record transmission, UDP, registry, Android, availability, computational
reduction, or executable Go refinement is proved by this package. The
separate earlier models cover some of those properties under their own
assumptions; their trace correspondence with this joint model remains open.

## Run

    python3 run-joint-noise.py --check
    python3 run-joint-noise.py

Each job is sequential, cgroup memory.max <= 4 GiB, swap disabled, CPUQuota
<= 200%, two RTS capabilities, default 180 seconds. The parse is guarded too.
A TIMEOUT, incomplete proof or OOM means the obligation remains open; no
larger automatic resource limit and no proof of a dependent goal. In the
case of an incomplete run, keep `status.tsv` and the failing lemma log.
A later attempt may reuse the verified prefix with `--continue-from`.

Even all 12 results do not prove full RC2 security. This is the next
specific common-trace obligation. Subsequent work should connect actual
output events to HTTP/activation and authenticated delivery, and establish
the precise projection conditions, rather than add new unrelated goals.
