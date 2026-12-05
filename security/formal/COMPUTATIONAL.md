# Computational security — research obligations (not a completed proof)

Status: OPEN. This file is a specification for the next verification stage,
not a CryptoVerif model, not a proof certificate, and not a numerical security
claim. The Lean model treats crypto as an ideal knowledge algebra. The Tamarin
model treats DH, encryption, hashing and MAC as symbolic primitives. Neither
implies a computational proof of the actual composition.

## Reference models to reuse

CryptoVerif 2.13 was listed on the official project site on 2026-12-04:
https://bblanche.gitlabpages.inria.fr/cryptoverif/ . Inria's published dynamic
key-compromise examples include Noise **NK** under PRFODH and GDH + random
oracle assumptions, and PSK compromise models for WireGuard and TLS:
https://bblanche.gitlabpages.inria.fr/cryptoverif/compromise/ .
The official distribution locates Noise NK in `examples/noiseNK/`.
Download the official source distribution yourself, record its SHA256 and
version, build using its own instructions, then run its supplied example
script(s) from that directory (see the distribution README). These are baseline
reproductions only. Do not copy their success status to MBox.

Extend the Noise NK reference rather than inventing a DH library. Specifically
model the NKpsk0 `MixKeyAndHash` PSK insertion and both public ephemeral
`MixKey` operations as in Noise rev.34. Include the v2 prologue and the exact
HKDF chain, labeled application exporter, directional Split keys, UDP derivation,
HMAC metadata and resume capability. Model root/carrier separation explicitly;
separate games for a confirmed carrier and an allocated unconfirmed candidate.
No real user configuration or PSK belongs in the model.

## Security games (target statements)

Let n be the number of credentials, s the number of handshake sessions, q the
per-key encryption/verification budgets, L the per-message block bound and
sigma the total number of processed blocks. Let A be a probabilistic
polynomial-time active adversary with Send, Execute, RevealPSK, RevealStatic,
RevealSession, and Test oracles. Send allows arbitrary carrier switching,
replays, delay, modification, and chosen inputs. Direct-profile and URL delivery are authenticated and confidential separately.
Subsequent subscription retrieval is over a hostile network; the AKE game is
conditional on authenticated confidential TLS to the trusted issuer and a correct
response. Model compromised response/issuer as a separate credential-provisioning
failure game, not as impossible. See BOUNDARIES.md. The AKE privacy game covers
only Seal-to-Open; local SOCKS/APTCP and Origin-to-sing-box IPC, egress and
endpoint memory are distinct read/write compromise or isolation obligations. Profiles with the same PSK are one
credential identity; the public device ID is not a second factor.

- **AKE key indistinguishability:** choose a fresh, accepted target session;
  Test returns either its application key or an independent uniform key. The
  advantage is |2 Pr[b'=b] - 1|. For the late-compromise game, both long-term
  secrets can be revealed after honest matching completion; the ephemeral,
  final chaining and target application secrets cannot be revealed. Do not
  allow a partner RevealSession to trivially expose Test. Evaluate each
  directional key, the control exporter and the joint vector of keys (with
  domain separation and cross-protocol usage included). The Test interface
  stops at the key-establishment boundary: the challenge key cannot already
  have been used in observable ciphertexts/MACs in this game. Otherwise an
  adversary could distinguish merely by testing those outputs. A separate
  composition game runs the application with the real or replacement vector
  without revealing the challenge keys.
- **Authentication:** event Accept(server,credential,root,carrier,h) after
  fresh transport confirmation implies a matching authorized peer event,
  unless the relevant credentials were compromised before acceptance.
  Evaluate client acceptance separately. Early OPEN receipt is not acceptance.
- **Channel privacy and integrity:** left/right equal-length application data
  games and an INT-CTXT-like game for fresh authenticated record forgery,
  conditioned on nonce uniqueness. Replay of a valid ciphertext is not a new
  forgery; separately prove at-most-once delivery for UP, DOWN and each UDP
  epoch. Include exposed length, timing, endpoint and public routing metadata
  in the leakage function; do not claim traffic-analysis resistance.
- **Control and RESUME:** an accepted new request outside the honest MAC
  oracle's authenticated message set is a forgery; a root resume proof is
  bound to the exact new initiator public ephemeral encoding. Replaying a
  whole historical OPEN may allocate a candidate, but cannot activate a new
  attacker-controlled carrier without confirmation under a fresh split key.
  Root capability reveal is a separate compromise case. Fresh session
  activation, correct scope and credential policy must all be represented.
- **Explicit negative test:** after later disclosure of the PSK and Origin's
  static private key, the first OPEN payload is recoverable. No full early
  metadata forward-secrecy claim. Moving sensitive metadata after Split
  requires a separate protocol redesign; not silently implemented here.

## Reduction outline — obligations, not an established bound

A complete proof must relate each attack game to the actual assumptions and
obtain a bound B(n,s,q,L,sigma) with explicit factors and primitive advantages.
Prove the handshake/exporter pseudorandomness and independence first using
appropriate DH/PRFODH (or GDH+RO) and HKDF/HMAC assumptions, including public
MixKey inputs, adversarial X25519 encodings, PSK disclosure, and matching
conditions. Plain CDH alone is not asserted to imply all of these properties.
Then replace the derived joint key vector by independent random keys and
apply multi-key HMAC and nonce-respecting AES-GCM bounds to the exact message
formats and counts. Use the Lean invariants to justify the nonce/lifecycle
side conditions. Account for key collisions, SID collisions, transcript hash
collisions, query numbers across all users/carriers/epochs, and the total
verification attempts, including failed attempts. A sum of guessed primitive
advantages is not a proven inequality. Fixed X25519/AES-256 parameters do not
provide a scalable mathematical security parameter by themselves; state
concrete bounds under the selected assumptions and deployment limits.

## Acceptance

1. Record the exact upstream CryptoVerif version, example sources and outputs.
2. Produce an MBox-specific `.cv` or `.ocv` model; verify successful honest
   executions and actual late-corruption paths, avoid vacuous correspondence.
3. Obtain proved queries, exact assumptions, reductions/bounds and any manual
   proof steps. Investigate every failed or incomplete query. Explicitly list
   any discrepancy between model and on-wire protocol.
4. Review the model and proof independently. Only then make an appropriately
   scoped computational claim in public documentation.

No computational gate may be marked PASS solely on the basis of the upstream
Noise NK example, `check_model.py`, Lean, Tamarin, Go tests or static analysis.
