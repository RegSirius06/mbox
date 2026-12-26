# MBox security — RC2

**Documentation target:** `v1.0.0-rc.2` · [release status](../docs/STATUS.md).

[Русский](README.ru.md) · [Project](../README.md) · [Operator handbook](../docs/ORIGIN_OPERATIONS.md) · [RC2 formal research](rc2/README.md)

## Security target

MBox protects the logical tunnel between the client and the trusted Origin. The outer HTTPS or QUIC relay is an ingress transport, not the authority that issues client credentials and not the final egress. The inner MBD3/Noise session authenticates the client and derives the keys used by the MBox control and data paths.

The Noise suite remains `Noise_NKpsk0_25519_AESGCM_SHA256`. RC1/RC2 hardening is in the protocol integration and the MBD3 control/session lifecycle; it is not a newly invented cipher. MBD3 is mandatory in the current client/Origin path. Legacy MBD1/MBD2 OPEN is not a supported fallback.

## What the RC2 research establishes

The pinned RC2 joint source model contains 17 rule schemas covering the Noise handshake, registration, BIND, RESUME and the relevant disclosure/attacker actions. Lean v3.3 checks twelve source claims:

- 11 universal trace properties;
- 1 existential witness showing that an honest RESUME execution is reachable;
- five structural chain/scope properties;
- authentication-origin properties for BIND, RESUME and completion;
- matched-session control-key knowledge and directional-key secrecy;
- a clean RESUME registration-chain composition.

See [the theorem catalogue](rc2/THEOREMS.md) for textbook-style statements and proof sketches, and [the architecture boundary](rc2/ARCHITECTURE.md) for the relation to the implementation.

The final Ubuntu lab run replayed 34 Lean modules, checked 77 named axiom reports and passed 24 regression tests. The audited dependency reports contain only `propext`, `Quot.sound` and `Classical.choice`. This is a reproducible internal formal study, not an independent certification.

## What is not proved

The Lean result concerns the pinned symbolic source semantics. It is not:
- a computational proof of X25519, Noise, HKDF/HMAC or AES-GCM security;
- a machine-checked refinement of the Go, Kotlin/Java or Android implementation;
- a proof of the Tamarin parser or arbitrary Tamarin theories;
- a physical no-leak guarantee, Android Lockdown proof, availability guarantee or zero-downtime guarantee;
- a proof of the configured SOCKS5 exit, administrator host, operating system or provisioning channel;
- a proof of a mesh network, which is not implemented in this RC2 source.

The final physical Android audit recorded direct DNS/TCP observations in specific cold-start and manual stop/start scenarios, and direct connectivity checks in one full-outage scenario. It therefore does not support a blanket “no leaks” claim. Read [the complete physical audit](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/docs/RC2_PHYSICAL_LEAK_AUDIT.md).

## Trust and deployment boundaries

The Origin host, its administrator, operating system and configured egress are trusted. The administrator can access traffic after it reaches the Origin/egress path unless the application adds its own end-to-end encryption. The relay can observe outer metadata and can block, delay or replay traffic; the symbolic study does not promise availability or traffic indistinguishability.

Profiles, PSKs, subscription URLs, signing keys, private keys, HMAC keys and raw diagnostic logs are secrets. Protect provisioning, backups, logs and clipboard contents. Revoking a subscription token prevents future retrieval; it does not automatically revoke credentials already imported by a client. Use profile/PSK revocation where required.

A different Android UID should not be able to access the private MBox IPC under the intended OS sandbox. Root, a compromised OS, same-UID malicious code, a compromised Origin, stolen credentials, malicious provisioning and resource exhaustion are outside the protocol theorem claims.

## Historical RC1 research

The documents under [`security/formal/`](formal/RESULTS.md) and `FORMAL_SECURITY.md` describe the RC1 baseline and its separate models. They remain historical research records; do not combine their claim counts with the twelve RC2 v3.3 claims or present them as the current RC2 theorem set.

## Reproduction

The source model, Lean package, scripts, hashes and compact results are committed under [`security/rc2/`](rc2/). Run `bash verify.sh` from `security/rc2/lean-joint-v3.3/` with the pinned Lean toolchain. The expected marker is `MBOX_RC2_LEAN_SOURCE_12_OK`.
