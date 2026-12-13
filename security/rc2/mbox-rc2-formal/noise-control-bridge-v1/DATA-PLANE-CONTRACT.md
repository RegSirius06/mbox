# MBox RC2 post-Noise data-plane symbolic contract, v1

Source anchor: 38c26743f70ad8b8c118eff1be0603c987f2349e.
This adds three research-only files; no previous model, proof, or log changes.

## Why this layer is necessary

The existing Lean record and bitmap models establish mathematical allocation,
ordering and replay-window properties. They do not prove the provenance or
secrecy of a cryptographically verified record. This Tamarin theory addresses
that separate obligation under an explicit ideal key-output interface.

The initial carrier SID is the root SID. Its control key is the root control
key. Subsequent carriers have new SIDs and fresh control/UP/DOWN key names.
The model does not authorize RESUME, authenticate endpoints, or derive Noise
outputs; that interface and its cross-theory projection are still obligations.
All imported carriers are modeled as honest matched endpoints before explicit
key exposures. A resumed carrier may be imported without a preceding Bind or
Resume proof. This does not claim that adversarially chosen/known Noise key
outputs satisfy the interface. No RC2 implementation correspondence follows
from a standalone proof of this theory.

UDP key dependency follows the actual source:

    directional Noise split key K
      -> HMAC(K, MBOX-NOISE-DATAGRAM-EXPORT-V1\0) = seed
      -> HMAC(seed, MBOX-DATAGRAM-V1\0 + aead/{dir}/epoch/{ep} + \0 + sid)

The model represents HMAC as a public free symbolic constructor and represents
its input encodings with tagged tuples. The attach proof uses the UP seed,
proof/attach purpose, and truncated tag; accept uses the DOWN seed and
proof/accept purpose. A public MAC oracle with arbitrary input is present for
each control key, conservatively including initial root MAC uses. Epochs are
arbitrary public terms, repeated initialization is permitted; allocation and
expiry of epoch state are not proved here. Symbolic input separation assumes
an unambiguous encoding, not concrete HMAC injectivity or collision bounds.

Reliable verification is at a single ideal authenticated chunk. Its metadata
atom stands for the relevant complete header/chunk context. Actual field
encoding, chunk assembly and all error paths need a separate refinement.
UDP verification binds carrier SID, direction, epoch and nonce. Both record
formats use ideal symmetric ciphertexts with public authenticated metadata
repeated inside; not real AES-GCM. Nonces need not be fresh in this theory;
computational GCM safety requires the earlier nonce-allocation contract and
proof of its Go projection. No application plaintext-release event exists;
secrecy is for fresh independent challenge payloads (not arbitrary payloads,
not routing-layer secrecy). Known plaintexts are arbitrary public names.
A compromised endpoint may expose a key, not arbitrary plaintext/state.

## Fifteen obligations

Ten universal properties: split/exporter/epoch-key knowledge origins;
uniqueness of split and UDP key scope; control/split separation; non-injective
reliable and UDP verification origin; fresh payload secrecy until appropriate
key exposure. All exceptions name the exact scope or its derivation ancestor
and must precede the knowledge/verification event in question.

Five existence properties: honest reliable verification; honest UDP
verification; repeated cryptographic verification of one honest UDP record;
exporter exposure permits computing its derived epoch key without direct
split/epoch key exposure; distinct initial/resumed carriers coexist.

The repeated-verification witness is intentional. It is not a replay attack
on actual RC2 delivery. Authentication alone is non-injective; the previously
proved replay-window transition must be composed with it. An epoch key leak
does not imply a split-key leak; an exporter leak can compromise the UDP
keys derived from it; a split-key leak can compromise the corresponding
reliable and UDP lanes. Scope separation is symbolic, not a computational
multi-key bound. Fresh output keys do not prove post-compromise security.

## Source correspondence (read at the pinned commit; manual)

- common/noise/noise.go (8ac60c3a708675a079972dbca23f4d7cad403517):
  CipherState.DatagramSecret, Seal and Open.
- common/dgram/record.go (3da23b596fd95542826253a2e8a5d88b98ca0ca0):
  derive, AttachEpoch, AcceptEpoch, NewRecordEpoch, Seal, Open.
- common/wire/noise_record.go (6e1627fb8ca015453d413212eeea972997bafbfb):
  cryptoAAD and SealNoiseRecord/OpenNoiseRecord.
- client/crypto.go, server/crypto.go: reliable direction state, initial
  and resumed session keys. client/datagram_lane.go, server/datagram_lane.go:
  directional export and attach/accept paths.

## Execution

    python3 run-data-plane.py --only split_knowledge_requires_reveal
    python3 run-data-plane.py

One proof at a time; 4 GiB hard memory cap; swap disabled; CPUQuota=200%;
2 RTS capabilities; default 90 seconds per goal; parse-only first. No
Diffie-Hellman algebra or reuse of unproved lemmas. Every proof is selected
individually and the status is persisted immediately. The runner is based
on the successful resume-activation runner. A timeout is not a theorem
or a counterexample. No previous results are automatically transferred to
this transition system. Future work: compose the Noise output/compromise
interface, verified receive gates, and activation/registry projection on a
common trace; then verify Go ownership/concurrency and full record parsing.
