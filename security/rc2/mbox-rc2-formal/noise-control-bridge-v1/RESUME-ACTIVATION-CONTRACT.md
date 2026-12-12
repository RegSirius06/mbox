# RC2 RESUME → first activation, conditional composition contract

Pinned source: d560aff996567faafc68569a97faaae097cbe711.
This adds a model and a runner only. It leaves the old files and evidence intact.

## What is new

All eleven goals use the same fourteen rules, including the five previously
checked Bind rules (the initial import now also authorizes root HTTP tags).
There is no DH or expansion of the Noise key schedule in this theory.
The server authenticates a public resume proof with the OLD bound-root key,
then allocates a fresh SID and ideal carrier control and UP keys. An ideal
private handshake-output fact matches that candidate with one client attempt.
First promotion consumes the candidate only after verifying both the HTTP UP
MAC and a symbolic authenticated UP record carrying a physical OPEN. All tags
can be exposed; no equality with a previously created private tag is required.

Source mapping at pinned commit:
- common/mbd3/adapter.go (51f3f33c14caacf71279b8dfd2b2fe608e676dc4):
  Bind/ResumeProof, old root control key and exact public initiator ephemeral.
- server/mbd3_registry.go (acc5158b846c0fbda4d23e8812453c2e62dd2420):
  findMBD3Resume requires bound/live root, policy identity and MAC; activation
  checks live registered pointer and activeGeneration before promotion.
- server/http_handlers.go (ea0f04b8e0c26bb283adabc24feb7651e52e73a3):
  handleUp checks HTTP control metadata before authenticated record opening
  and frame parsing.
- server/streams.go (7a060ec0154281c4dc03ddd7914ed54b0340f1d9):
  handleFrame's nonzero streamID and empty OPEN payload guard, then
  activateMBD3Carrier; success is not successful pipe/stream admission.
- client/mbd3_recovery.go (dd26496bb1b931f63d175211a4bca35dab79c180):
  actual client recovery and health gate are later than this promotion event.

## Scope and outstanding obligations

This is one symbolic post-handshake composition, conditional on correct
matching key-output interfaces. Fresh ideal key names and private NoiseOffer
facts deliberately abstract key establishment, including authentication of the
first RESUME payload. An explicit disclosure can expose any candidate control
or UP key, including an unmatched candidate. This does not constitute a model
of all concrete malicious Noise handshakes or a proof of key independence in
X25519/HKDF. Prior Noise 8/8 only proved the earlier initial-handshake theory;
connecting both actual initial and resumed Noise outputs to these interfaces
and their exposures is still an open trace/refinement obligation. No prior
Tamarin lemma is silently assumed as [reuse] in this new theory.

The initial Bind is abstracted exactly as the previous Bind micro rules;
real server independently checks its local APTCP SID, and real bound marking
also checks registry liveness. We retain the weaker network-side Bind check.
The stable client/root identity abstracts the full account/device/egress/PSK
hash/upstream check. Root revocation/expiry, policy changes, generation and
registration races are not modeled. A fresh symbolic SID is not a proof of
zero random collisions. The root's physical activation before Bind is NOT a
RESUME promotion and is not included in the activation theorem.

The HTTP tag oracle may sign arbitrary metadata, even outside the real API's
allowed methods. Root and carrier HTTP tags are both present. The first UP
record is a symbolic ideal authenticated record, with its SID, direction,
record identity and physical OPEN. This omits exact nonce/counter, chunk,
AAD/encoding, retry and frame-parser mechanics. The single linear promotion
token encodes first promotion, not every successful helper call. The model
has no complete active-carrier registry, no application data/UDP delivery,
no assertion of standby health, no recovery liveness, no computational proof.
A recorded witness of two registrations is NOT a vulnerability finding and
must not be confused with two successful promotions of one carrier.

Universal goal verification plus both reachability witnesses is the acceptance
criterion for this contract alone. A full RC2 theorem still requires an
explicit refinement/composition of these interfaces, generation/standby and
recovery state machines, records and endpoint trust boundaries. Do not combine
independent model results by adding their counts or declaring them axioms.

## Run (Ubuntu security lab only)

python3 run-resume-activation.py

Per-job hard limit 4 GiB, swap disabled, CPUQuota=200%, 2 RTS capabilities,
90 seconds; one job at a time. `--only NAME` selects one lemma. Parse-only
checks syntax/exit status, not the proof-stage wellformedness message. Status
rows are flushed after each job. Old results are not overwritten. Stop after
model, resource or counterexample failure; continue after a time limit.
