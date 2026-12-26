# MBox RC2: theorem statements and proof sketches

**Research result:** Lean source verification v3.3, pinned to the joint RC2 protocol theory.
**Scope:** 12 claims — 11 universal trace properties and one existential reachability property.

[Русская версия](THEOREMS.ru.md) · [RC2 security overview](README.md) · [Architecture and implementation boundary](ARCHITECTURE.md) · [Machine evidence](evidence/v3.3/)

## 1. Scope and notation

The verified input is the 17-rule joint Noise/BIND/RESUME theory:

- source model: `mbox-rc2-formal/noise-control-bridge-v1/models/08_joint_noise_bind_resume.spthy`;
- SHA-256: `a056a77791e9783873087ff1fc76a041f874c4a1a76c47487eb2c9a2cc537429`;
- model revision recorded by the research package: `d560aff996567faafc68569a97faaae097cbe711`;
- final verification package: `lean-joint-v3.3/`;
- final lab evidence: `evidence/v3.3/`.

A *trace* is any finite execution admitted by the formal source semantics, starting from the empty initial multiset. The model does not impose a fixed number of sessions or a search-depth bound on the eleven universal claims. An event `E(...) @ i` means that the event occurs at trace index \(i\). We write \(j<i\) for strict temporal precedence.

The principal symbols are:

- \(c\): client identity;
- `root`: logical root established by the initial authenticated session;
- `sid`: identifier of a registered physical carrier/session;
- `aptcpSID`: local APTCP binding identifier;
- `rk`: root control key used by BIND and RESUME proofs;
- `ck`: carrier control key;
- `uk`, `dk`: directional upload and download keys;
- `hf`: authenticated handshake/transcript hash;
- `K(m)`: the adversary knows message \(m\);
- `RevealPSK`, `RevealStatic`, `CarrierControlKeyRevealed`: explicit disclosure events in the model.

“Matching” always means equality of the complete event tuple specified by the original formula, not merely equality of a client name or session identifier.

The status `LEAN_SOURCE_PASS` means that Lean 4.19.0 checked the claims against the pinned, formalized source semantics. It does **not** mean that Tamarin reported all twelve claims as `Tamarin VERIFIED`.

## 2. The twelve results

The proof narratives below are textbook-style informal explanations of the checked Lean developments. The exact formal statements and their machine-checked proof terms remain authoritative.

### Theorem 1 — Server-side root chain

**Formal claim:** `joint_server_root_chain` · universal (`all-traces`).

**Statement.** In every admitted trace, whenever the server registers a RESUME candidate for a logical root, there already exists a server-side initial candidate for that same client and root, a successful BIND acceptance for that root, the corresponding RESUME handshake, and an authorization event. The events occur in the strict order required by the source formula: initial candidate, BIND acceptance, authorization and candidate registration; the RESUME handshake also precedes authorization.

**Informal proof.** Consider the transition that registers the RESUME candidate. It can fire only if the corresponding `AuthorizedResume` fact is already present. The only rule that produces this fact is server-side RESUME authorization; that rule requires both a pending RESUME handshake and the previously established `ServerRootBound` state. The latter is produced by the server's BIND-proof transition, which itself is connected to the initial authenticated session. Thus every registration has the required earlier authorization, BIND and initial-session events. Since each fact must be produced before it can be consumed, their event indices have the strict order stated in the theorem.

### Theorem 2 — Client-side root chain

**Formal claim:** `joint_client_root_chain` · universal (`all-traces`).

**Statement.** Every client RESUME proof for a given client, root, ephemeral public value and root control key has a strictly earlier client Noise-completion event for that root and a strictly earlier successful client-side BIND acceptance for the same root and key.

**Informal proof.** Initially the client has no `ClientRootBound` fact. The only transition that can create it is successful client-side BIND acceptance. That transition is enabled only after the client has completed the initial Noise handshake and obtained the state needed to verify the server's BIND response. The RESUME-proof transition requires `ClientRootBound` as an input. Consequently, if a RESUME proof is issued, both the Noise completion and BIND acceptance must already have occurred, in that order.

### Theorem 3 — Scope and uniqueness of registered outputs

**Formal claim:** `joint_registered_output_scope` · universal (`all-traces`).

**Statement.** Consider any two registration events. If they share even one key from the registered family — the carrier control key, upload key or download key — then they are in fact the same registration: client, root, session identifier, transcript hash, all three keys and event index are equal.

**Informal proof.** Take two registration events and suppose that one of their registered keys is equal. Each key is a deterministic term derived from the same kind of handshake inputs: client, logical root, session identifier, transcript and ephemeral material. The constructors used for the derivation are injective in the symbolic algebra, so equality of the shared output lets us recover equality of its inputs. Applying the same argument to the registration tuple gives equality of the remaining keys and identifiers. Finally, freshness and the registration-state discipline exclude a second distinct event with the same complete tuple. Hence the two registrations are one and the same registration in the sense of the formula.

### Theorem 4 — Separation of key families

**Formal claim:** `joint_registered_key_families_disjoint` · universal (`all-traces`).

**Statement.** A carrier control key cannot equal an upload or download key, and an upload key cannot equal a download key, even when the keys are taken from two different registration events.

**Informal proof.** The carrier-control, upload and download keys are not obtained by applying one undifferentiated derivation. They use distinct labels in the formal KDF construction. In the free symbolic message algebra, two terms with different outer constructors or different labels cannot be equal. Assuming that a key from one family equals a key from another therefore reduces to equality of two distinct labelled derivation forms, which is impossible. The argument applies to arbitrary pairs of registration events, not just keys from one session. This is a symbolic separation result; it is not a claim that finite-bit concrete keys can never collide.

### Theorem 5 — Matching BIND endpoints imply a matching Noise handshake

**Formal claim:** `joint_matching_bind_has_matching_noise` · universal (`all-traces`).

**Statement.** If the server accepts a BIND and the client accepts the corresponding server proof with the same client, root, APTCP binding identifier and root control key, then both endpoints have a strictly earlier Noise-completion event for the same handshake transcript and the same carrier control, upload and download keys.

**Informal proof.** A BIND acceptance is not inserted into the model as an assumption: it is reached by verifying the appropriate MAC. The client and server use role-specific BIND messages, so a client-side acceptance cannot be confused with a server-side proof. If the two endpoint events agree on client, root, APTCP binding identifier and root control key, the MAC-key origin argument identifies the same bound root at both endpoints. The uniqueness result for the registered key tuple then forces the same Noise transcript and the same carrier-control, upload and download keys. Therefore the matching BIND events refer to one initial handshake.

### Theorem 6 — Origin of RESUME authorization

**Formal claim:** `joint_resume_authorization_origin` · universal (`all-traces`).

**Statement.** Every server-side RESUME authorization has, strictly earlier in the same trace, at least one of these causes:

1. a client RESUME proof with exactly the same client, root, ephemeral public value and root control key;
2. explicit disclosure of that carrier control key for the same client and root;
3. disclosure of the client's PSK; or
4. disclosure of the static key belonging to the corresponding client profile.

The alternatives are those of the original formula; the result does not silently remove compromise cases.

**Informal proof.** The authorization rule can fire only after the server has a pending RESUME and verifies its MAC with the control key belonging to the already-bound root. If the matching client proof was not sent, the adversary must nevertheless have obtained enough information to construct that MAC. The formal knowledge analysis traces this possibility back to one of the model's explicit disclosure events: disclosure of that carrier-control key, the client's PSK, or the corresponding profile's static key. These are exactly the alternatives in the original formula. Each source of knowledge must occur in the prefix of the trace before the authorization transition, which gives the required strict precedence.

### Theorem 7 — Origin of both BIND acceptance events

**Formal claim:** `joint_bind_origin` · universal (`all-traces`).

**Statement.** The theorem has two directions:

- Every server BIND acceptance is preceded by a matching client BIND-proof issuance, or by disclosure of the matching carrier control key, the client's PSK, or the corresponding profile's static key.
- Every client BIND acceptance is preceded by a matching server BIND acceptance, or by one of the same explicitly modelled disclosure alternatives.

“Matching” includes all four original arguments: client, root, APTCP binding identifier and root control key.

**Informal proof.** First consider a server BIND acceptance. The rule verifies a client-originated MAC under the expected role-specific key. If the corresponding client proof event is absent, the adversary must know that key; the key-origin argument reduces this to one of the explicit carrier-key or credential disclosures in the formula. Now consider a client BIND acceptance. It verifies the server's role-specific MAC, so either the matching server acceptance already occurred or the same key-disclosure alternatives explain how the adversary could have supplied it. The role labels prevent the two MAC directions from being interchanged, and the state transitions force the relevant event to lie strictly in the past.

### Theorem 8 — Origin of completed OPEN or RESUME

**Formal claim:** `joint_completed_origin_or_credentials` · universal (`all-traces`).

**Statement.** Every client completion event for a registered handshake tuple is preceded by an earlier registration of exactly the same client, root, session identifier, transcript hash and three derived keys, unless the PSK or the static key of the corresponding profile was disclosed earlier.

**Informal proof.** Examine the second encrypted handshake message at the client-completion transition. The client accepts it only under the key and transcript expected for that handshake. If the adversary constructed an acceptable second-flight ciphertext without the matching registered session, the derivation of its encryption key must still be explained. The symbolic KDF analysis shows that this requires an earlier disclosure of the relevant PSK or profile static key. Otherwise, injectivity of the encryption and transcript constructors forces the ciphertext to come from the matching registered handshake, including its complete tuple of identifiers, transcript and derived keys. Considering the trace prefix ending immediately before completion establishes that the registration or disclosure event is strictly earlier.

### Theorem 9 — Knowledge of a matched carrier control key requires its disclosure

**Formal claim:** `joint_matched_control_knowledge_requires_reveal` · universal (`all-traces`).

**Statement.** Suppose a registration event and a completion event match on the complete tuple. If the adversary knows the corresponding carrier control key at any point in the trace, then an explicit disclosure event for that exact key, client and session identifier occurred strictly earlier than the knowledge event.

The theorem does not require the knowledge event to occur after both matching endpoints; the formula deliberately leaves their relative ordering unrestricted.

**Informal proof.** The matching registration and completion events identify one exact handshake and therefore one exact carrier-control key. The key-origin analysis shows that public handshake messages and the adversary's permitted algebraic operations do not suffice to derive that final key. Thus, if the adversary knows it, the model must contain the explicit `CarrierControlKeyRevealed` event for the same client and session. Knowledge can only be used after its source has become available, so that disclosure event strictly precedes the knowledge event. The formula intentionally leaves the relative order of the two honest endpoint events unrestricted.

### Theorem 10 — Secrecy of matched directional keys

**Formal claim:** `joint_matched_directional_secrecy` · universal (`all-traces`).

**Statement.** For any exactly matching registration and completion events, the adversary never knows either directional key — neither the upload key nor the download key — at any time in the trace.

The formal claim permits the model's long-term PSK, static-key and carrier-control-key disclosure events. It is restricted to the exact matched pair specified by the formula; it is not a blanket secrecy statement for arbitrary unmatched sessions.

**Informal proof.** Fix a registration and completion pair that agree on the entire handshake tuple. The two directional keys are derived from the shared ephemeral Diffie–Hellman result using different direction labels. The Lean development defines an algebraic interpretation that distinguishes the honest ephemeral shares from their joint result; it then proves an invariant showing that no term derivable by the adversary can equal either final directional key. The invariant is preserved by every protocol transition and by each permitted attacker deduction, including the model's explicit disclosure events. The matching endpoint events identify exactly which upload and download keys the invariant protects. Hence neither directional key is adversary-known at any trace position covered by the formula.

### Theorem 11 — Clean RESUME registration chain

**Formal claim:** `joint_clean_resume_registration_chain` · universal (`all-traces`).

**Statement.** For every RESUME candidate for which there was no earlier PSK disclosure, no earlier disclosure of the corresponding profile's static key, and no earlier disclosure of the root control key, the same trace contains a complete prior chain:

- the initial server candidate and client Noise completion;
- server BIND acceptance and client BIND acceptance;
- client RESUME-proof issuance;
- server RESUME authorization.

All events have the same client and logical root and satisfy the strict ordering relations in the original formula. In particular, both BIND endpoints precede RESUME-proof issuance, authorization precedes candidate registration, and the server/client initial events precede the BIND completion.

**Informal proof.** Assume the three specified disclosure events do not occur before the candidate registration. The RESUME-authorization origin theorem therefore forces an honest matching client proof. The client-root and server-root chain theorems supply the initial Noise and both BIND predecessors; the matching-BIND and registration-scope theorems identify their complete client/root/session/key tuple. Because all premises are statements about one trace and linear facts cannot be consumed twice, the argument cannot assemble a chain from unrelated sessions or executions. Combining these facts yields the full ordered chain required by the conclusion. The result is conditional on the no-prior-disclosure hypotheses; it is not an unconditional thirteenth protocol claim.

### Theorem 12 — Reachability of an honest RESUME

**Formal claim:** `joint_honest_resume_reachable` · existential (`exists-trace`).

**Statement.** There exists an admitted trace in which an initial Noise handshake completes, BIND succeeds at both endpoints, the client issues a RESUME proof, the server authorizes it, the server registers the resumed carrier, and the client completes RESUME — all in the required chronological order. In this witness, the resumed session identifier differs from the original root, the carrier control key differs from the root control key, and there is no PSK disclosure, static-key disclosure or carrier-control-key disclosure anywhere in the trace.

**Informal proof.** An existential claim is established by exhibiting one execution. `Reach.lean` specifies the initial Noise run, both BIND directions, the RESUME proof, server authorization, registration and client completion. It assigns fresh names explicitly and records which linear facts are consumed and which persistent facts are read. The Lean proof checks, transition by transition, that the next rule is enabled and that the resulting trace contains each required event in the stated order. It also checks the disequalities between the original and resumed identifiers/keys and the absence of all three disclosure events. The resulting witness has 37 source-semantics steps. This length belongs only to the exhibited witness; it places no depth bound on the universal theorems.

## 3. Conditional composition

`MBoxJointComposition.final_from_contracts` is an additional conditional Lean theorem. It derives a final registration-chain conclusion from its listed structural and authorization premises on the same event trace. Its premises are separately checked in the v3.3 development.

This implication is **not** a thirteenth unconditional protocol claim. It does not assert activation, live ownership, data-plane delivery, availability or implementation refinement. The separate secrecy results remain separate results; they are not silently added as premises to this particular implication.

## 4. What the verification run establishes

The final Ubuntu security-lab run recorded:

- Lean 4.19.0;
- 34 modules compiled from source and replayed by the Lean kernel;
- 2,458 declarations, including 1,294 theorem declarations;
- 77 named axiom-dependency reports;
- 24 regression tests passed;
- all 12 claims marked `LEAN_SOURCE_PASS`;
- the source model hash unchanged.

The audited dependency reports contain only Lean's standard `propext`, `Quot.sound` and `Classical.choice`. The verifier rejects `sorryAx`, `sorry`, `admit`, `native_decide` and user-declared axioms.

To reproduce the published verification package, use the pinned toolchain and run `bash verify.sh` from `security/rc2/lean-joint-v3.3/`. The expected completion marker is `MBOX_RC2_LEAN_SOURCE_12_OK`. See `evidence/v3.3/` for the compact machine-readable results and hashes.

## 5. Explicit limits of the result

These are theorems about the **formalized symbolic source semantics** of the pinned 17-rule model. They do not prove:

- a refinement from the formal model to the executable Go, Kotlin/Java or Android implementation;
- computational cryptographic security or a reduction to assumptions about X25519, HKDF/HMAC, AES-GCM or Noise;
- correctness of Tamarin's Haskell parser, Maude, optimized search, variant generation or proof replay;
- physical absence of IPv4/IPv6/DNS/UDP leaks, fail-closed behaviour on every Android device, or uninterrupted availability;
- security of the configured SOCKS5 exit, administrator host, operating system or provisioning channel;
- any property of the planned mesh extension.

The Lean parser and semantic bridge cover the pinned input and the grammar fragment used by it; they are not a verified compiler for arbitrary Tamarin theories. The protocol model is pinned to `d560aff`; the final RC2 source snapshot is later. The source-to-code relationship remains a separate review obligation.

The final physical Android audit also recorded direct DNS/TCP traffic in specific stop/start and full-outage scenarios. See [the physical audit](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/docs/RC2_PHYSICAL_LEAK_AUDIT.md). Formal symbolic results must not be presented as evidence that those physical observations cannot occur.
