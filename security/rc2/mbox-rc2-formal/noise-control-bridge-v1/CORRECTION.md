# RC2 Noise → ControlKey bridge: scope correction

Frozen implementation revision: `d560aff996567faafc68569a97faaae097cbe711`.

## 1. Key scopes in the actual RC2 design

- `K_root`: the control key derived from the initial Noise handshake. It is used for the one-time logical APTCP `Bind` and for subsequent `ResumeProof` generation/verification.
- `K_carrier_i`: a fresh control key derived from each resumed physical-carrier Noise handshake. It authenticates HTTP control metadata for that carrier.
- The initial carrier's HTTP control key is `K_root`; a resumed carrier's HTTP control key is its new `K_carrier_i`.
- `ResumeProof` is verified with `K_root`, not with the new carrier key.
- The resumed carrier's UP/DOWN record keys are derived from that resumed Noise handshake's split outputs.

The earlier `rc2-shared-root-v1` experiment used one ideal key for Bind, ResumeProof and all HTTP operations. Its 10/10 results remain valid for that abstract single-key contract, but it is not the exact RC2 key-scope model. This bridge corrects that abstraction.

## 2. Noise credential roles

The client receives only the responder static public key `rs = g^s`, plus the PSK. The server retains the private static exponent `s`, plus the same PSK.

The model therefore separates:
- client credential: `Cred(c, rs, p, ident)`;
- server credential: `ServerCred(c, s, p, ident)`.

The client never receives the server's private static exponent in the model.

The aggregate identity term and root/carrier session identifiers are public to the adversary. This deliberately gives the attacker more information than it may obtain at every point in the real deployment.

## 3. What the model contains

1. Noise NKpsk0 symbolic handshake, transcript updates, Split, ControlSecret exporter and `controlmeta.Derive`.
2. Initial root session registration.
3. One-time APTCP Bind with role-separated HMAC proofs.
4. RESUME authorization using the old root key and the new Noise-header ephemeral.
5. Registration of a new carrier with a fresh per-carrier control key.
6. HTTP control MAC generation and verification using the key belonging to that carrier.
7. Origin, agreement, key-secrecy, context-separation and reachability obligations.

The first Noise payload uses the actual `MBD3` marker. The remainder of the route/device/egress identity payload is abstracted by `ident`; RESUME root ID and ResumeProof are represented as separate structured fields. This is not a byte-for-byte Noise payload parser model.

## 4. Conservative abstractions

- The Noise HKDF schedule is represented by free constructors `mix`, `pskhash` and `expand`. DH uses Tamarin's symbolic Diffie–Hellman theory. This is not a computational proof of X25519, HKDF, AES-GCM or HMAC.
- `mac/2` is an ideal symbolic MAC constructor. The Lean `RC2MACEncoding.lean` results establish injective structured-input encodings under their stated length assumptions; they do not prove HMAC collision resistance.
- APTCP Bind proofs are represented as visible network messages, although the real exchange occurs over the protected local APTCP connection. This gives the symbolic attacker additional visibility.
- HTTP query fields and session IDs are public. HTTP base64url decoding/canonicalization and constant-time comparison are not modelled.
- HTTP sequence/ACK replay-window semantics are not modelled here. The layer proves MAC origin/authenticity and per-carrier key scope, not anti-replay.
- The client/server identity and resume policy checks are aggregated into `ident`; exact account/device/egress/upstream matching is a refinement obligation.
- PROBE's no-registration behavior is covered by the separate PROBE micro-model; it is not yet composed into this Noise bridge.
- `frameOpen`, carrier generation, active-carrier replacement, standby, DOWN/DETACH lifecycle and recovery are not yet included in this bridge. They are the next composition layer.
- OS isolation, Unix socket peer credentials, HTTP relay behavior, concurrency, timeout windows, buffers and Mesh are outside this model.

## 5. Interpretation of compromise exceptions

The agreement/origin lemmas include explicit pre-compromise exceptions. They are intentionally conservative and sometimes broader than the exact exploit condition:
- an attacker initiating a client handshake needs PSK compromise;
- an attacker impersonating the responder needs PSK and responder-static compromise;
- root Bind and RESUME properties also exclude cases where the relevant key or credential is already exposed.

Late PSK/static compromise is treated separately in the session-key secrecy lemmas.

A `VERIFIED` result proves only the stated symbolic property under these abstractions. Full Go-code refinement and the complete RC2 security theorem remain open.
