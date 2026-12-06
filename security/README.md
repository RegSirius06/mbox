# MBox security — 1.0.0-rc.1, in plain language

[Русский](README.ru.md) · [Project](../README.md) · [Operator handbook](../docs/ORIGIN_OPERATIONS.md)

## What changed and why

RC.1 is not merely a renamed beta. We hardened the cryptographic protocol, separated key purposes more explicitly, bound control and session resumption to the authenticated handshake, limited key/nonce use, and tightened the local transport boundary. This breaks compatibility with earlier beta clients and servers; upgrade both sides. The underlying Noise suite is still `Noise_NKpsk0_25519_AESGCM_SHA256`: we changed its protocol integration, not invented a new cipher. The local Android path now uses a private Unix socket with peer identity checks; APTCP on Origin uses private in-process transport. The trusted Origin-to-egress path is not a separate encrypted tunnel.

## Who can see my data?

The security target is the inner tunnel from the client to Origin. An outer HTTPS or QUIC relay is not entrusted with the plaintext application payload, even though it terminates its own TLS layer. Under the modeled assumptions it cannot derive the inner traffic keys or manufacture an authenticated inner record merely by owning the relay's outer authentication secret. It can observe metadata, block, delay or replay traffic; no universal availability or undetectability guarantee is made. The Origin administrator, operating system and configured exit are trusted and may see traffic not separately encrypted by the application. End-to-end HTTPS of an application remains an independent protection. The profile issuer must be trusted, and its secret subscription URL and PSK must not be exposed to an untrusted relay.

An ordinary Android app under a different UID should not have access to the private MBox IPC. This depends on the real operating system, sandbox and deployed library. Root, a compromised operating system, same-UID malicious code, a compromised Origin, stolen profiles, malicious provisioning and resource exhaustion are not solved by this protocol.

## What was checked?

| Method | Result / meaning |
|---|---|
| Tamarin symbolic verification | 13 assertions verified in one full handshake/resume theory; the source lemma also proved independently. Includes agreement, secrecy under stated assumptions, uniqueness, reachability and a deliberately demonstrated limitation. |
| Local/relay symbolic model | All 10 assertions of the separate contract (including `AUTO_typing`) verified; source lemma independently checked. See the report for exact assumptions and formulas. |
| Finite-state checks, Lean and source refinement | Bounded state checks, formal arithmetic/model arguments and a conditional manual correspondence argument, not a proof of every executable instruction. |
| Internal implementation testing | Go tests/race, Python regressions, fuzzing, resource lifecycle, hostile-relay test and session continuity tests; see the dated reports and exact commits. |
| Physical smoke test | Matched RC.1 client/Origin, QUIC/HTTPS, handover, recovery from airplane mode and subscription refresh reported by the maintainer. Not a complete physical leak or endurance test. |

The full handshake/resume proof has 9 universal and 4 existential assertions, not 13 unconditional secrecy theorems. One existential assertion shows that the early OPEN message lacks forward secrecy if both long-term credentials are later exposed. This is a known limit, not a failed replay. Do not equate handshake metadata with established transport payload. See [formal results](formal/RESULTS.md) and [computational limits](formal/COMPUTATIONAL.md).

## Can I reproduce the research?

Yes, the source, models, proof scripts, recorded evidence and commands are available for inspection and reproduction. This is an internal, publicly reproducible study, not independent certification. A successful replay tests the specified model; a new software build or change of assumptions requires its own evaluation.

- [Threat model, key schedule and hardening](FORMAL_SECURITY.md)
- [Tamarin results, dependency structure and reproduction](formal/RESULTS.md)
- [Provisioning boundaries](formal/BOUNDARIES.md)
- [Local/relay contract](formal/LOCAL_RELAY_REFINEMENT.md) and [local IPC](LOCAL_IPC_RC1.md)
- [Source refinement](formal/REFINEMENT_RC1.md) and [final scoped argument](formal/REFINEMENT_FINAL_RC1.md)
- [Historical static security audit](../docs/SECURITY_AUDIT_RC1.md), [current acceptance](../docs/STATUS.md) and [tests](../docs/TESTING.md)

For the proof replay, use Tamarin 1.12.0 and Maude 3.5.1, Python 3, Bash and GNU tools on a Linux lab. The detailed report records the original tool metadata and memory use; reserve sufficient RAM. From repository root:

```bash
cd security/formal
OUT="$HOME/mbox-formal-replay-$(date -u +%Y%m%dT%H%M%SZ)"
THREADS=16 TAMARIN_TIMEOUT=2h bash replay.sh "$OUT"
```

Require both the independent source lemma and all 13 full-model assertions to be verified, not just exit code 0. The independent source theory uses induction and no other lemma; other assertions use its established source invariant. The report explains why this dependency structure is acyclic. Use the other models' own scripts/documentation for their verification. For Linux regression tests, see `security/check-linux.sh` and [testing](../docs/TESTING.md); do not run invasive tests against another user's service or a public production relay.

## Remaining limits and reporting

No claim of a machine-checked proof of the complete Go/Android binary, computational reduction, perfect anonymity, universal availability, full forward secrecy of every message, independent audit or zero vulnerabilities is made. Physical IPv4/IPv6/DNS/UDP and Lockdown checks, matched battery profiling, fresh installation and failure rollback require their own evidence. Report suspected security problems privately to the maintainer using an available private channel; never post credentials, raw packet captures, keys or secret subscription URLs in public issues. Supply the affected version, minimized reproduction and redacted results.
