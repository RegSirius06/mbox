# MBox security boundaries — RC3 · 1.0.0-rc.3

[Русский](ru/SECURITY.md) · [Architecture](ARCHITECTURE.md) · [Physical Android audit](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/docs/RC2_PHYSICAL_LEAK_AUDIT.md) · [Formal theorems](../security/rc2/THEOREMS.md)


MBox is experimental networking software and has not received an independent external security audit. A passing unit suite, signed APK, authenticated Noise handshake or `CONNECTED` state does not prove physical no-leak behaviour or uninterrupted service.

## Protocol boundary

- MBD3 is mandatory in the current client/Origin path. Legacy MBD1/MBD2 OPEN is rejected; do not disable TLS or authentication to restore an old client.
- Noise provides the authenticated cryptographic carrier. Outer TLS/QUIC is a transport layer and does not replace Noise.
- BIND associates the logical APTCP identity with the authenticated root. RESUME must prove possession of the bound root control key and pass server-side checks before a carrier is registered.
- A 404/410 response is not by itself cryptographic proof that the logical session has been destroyed. Recovery uses a bounded rejection policy and may eventually create a fresh session.
- UDP is best-effort. QUIC DATAGRAM has authenticated epochs/replay protection; stream fallback is used only where policy permits. No direct physical UDP bypass is intended.

## Platform boundary

Android VpnService/TUN, HEV and protected gateway sockets are intended to fail closed. The physical audit recorded DNS/TCP observations in specific cold-start and manual stop/start scenarios. Always-on/Lockdown settings, OEM behaviour, Doze, updater exceptions and physical-network routing require device-level testing. Do not claim that every Android device is leak-free.

## Cryptographic research boundary

The RC2 Lean v3.3 package checks twelve claims about a pinned 17-rule symbolic Noise/BIND/RESUME theory. It is not a computational security proof, an independent audit, or a verified refinement of the Go/Android code. See [the theorem catalogue](../security/rc2/THEOREMS.md), [architecture boundary](../security/rc2/ARCHITECTURE.md) and [machine evidence](../security/rc2/evidence/v3.3/).

The model does not prove the configured SOCKS5 exit, administrator host, OS, provisioning channel, physical no-leak behaviour, availability, traffic indistinguishability or mesh networking.

## Operational rules

- Keep Origin administration and SOCKS5 listeners private.
- Protect PSKs, server private keys, HMAC keys, subscription URLs, tokens, databases, backups and raw diagnostics.
- Revoke a user/PSK when already-issued credentials must be invalidated; revoking a subscription token only prevents future retrieval.
- Keep publisher signing keys and QUIC TLS trust anchors separate.
- Validate the configured egress and DNS policy independently.
- Report exploitable vulnerabilities privately; do not publish secrets or unredacted logs.

See [RC2 acceptance status](STATUS.md), [physical audit](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/docs/RC2_PHYSICAL_LEAK_AUDIT.md) and [security research](../security/README.md).
