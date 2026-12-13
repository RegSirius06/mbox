# MBox RC2 architecture and the boundary of the security model

**Documentation target:** `v1.0.0-rc.2` · source baseline: `ebbb5a9e6e657f11d6271e8b4d1001dcccb7590c`.

[Русская версия](ARCHITECTURE.ru.md) · [Theorem statements](THEOREMS.md) · [Project architecture](../../docs/ARCHITECTURE.md) · [Release status](../../docs/STATUS.md)

## 1. Runtime architecture

The Android data path is:

```text
Android VpnService / TUN
        │
        ▼
HEV tun2socks
        │ private app-local socket
        ▼
Go client core
        │
        ├── MBD3 logical APTCP session and mux
        │
        └── authenticated Noise carrier
               ├── QUIC / HTTP/3 gateway
               └── HTTPS / Cronet gateway
                         │
                         ▼
                       Origin
                         │
             MBD3 session registry / policy
                         │
                         ▼
                configured SOCKS5 egress
```

The optional FastCGI relay and QUIC gateway are ingress components. They are not the final egress and are not the issuer of client credentials. Origin authenticates the client and applies the configured account and egress policy. The Origin host, its operating system, administrator and configured egress remain trusted components.

### Logical session versus physical carrier

MBD3 places the logical APTCP session above the authenticated Noise carrier. The logical session owns the application streams and UDP-association control. A physical QUIC or HTTPS carrier can be replaced without deliberately recreating the logical APTCP session. This can preserve established TCP streams across an ordinary carrier replacement, but it does not guarantee zero interruption, multipath, or survival after the logical session itself has expired or been destroyed.

The client uses a single supervisor as the owner of the active carrier. Manual reconnect, automatic recovery and planned promotion enter the same activation path. Recovery can race eligible protected QUIC/HTTPS candidates; only a selected, authenticated candidate is promoted. The implementation uses bounded retry windows and an overall recovery budget. After repeated authenticated RESUME rejection it may start a fresh MBD3 session; a fresh session cannot preserve the old TCP streams.

### Warm standby

When the Android policy is Active, the client may prepare one dormant carrier on the alternate protected path. It is authenticated, generation-checked and single-use. It is **not** attached to APTCP, does not carry application payload and is not a second live logical session. The standby can be refreshed with an empty signed DOWN request; that response alone is not treated as proof that the logical session is healthy. Promotion still goes through the normal authenticated RESUME and logical liveness check.

Passive policy avoids periodic logical liveness maintenance while idle; application demand, startup, wake and recovery still use the required authenticated operations. Active policy performs bounded liveness maintenance and permits standby preparation. These are power/recovery policies, not availability guarantees.

## 2. Cryptographic and control flow

The symbolic model retains the Noise suite:

`Noise_NKpsk0_25519_AESGCM_SHA256`

The model describes the PSK-mixed Noise handshake, ephemeral Diffie–Hellman contribution, transcript hash, final chaining key and the labelled derivation of:
- the carrier control key;
- the upload key;
- the download key.

The BIND exchange proves possession of the root control key and associates the local APTCP binding identifier with the established logical root. RESUME carries a MAC bound to the root, role/domain label and fresh ephemeral public value. The server checks that proof against a previously bound root before registering the new carrier.

The code contains corresponding Noise, MBD3 control, registry and recovery components. The formal theorem set proves properties of the symbolic model; it does not mechanically prove that every Go or Android instruction refines that model. See [the theorem catalogue](THEOREMS.md).

## 3. UDP data path

Association control remains in the reliable logical mux. UDP payload is carried over the current physical carrier:
- authenticated QUIC DATAGRAM when available and selected;
- reliable stream fallback where the configured mode permits it.

DATAGRAM uses authenticated epochs and replay protection. UDP is best-effort: packets in flight may be lost or reordered during carrier replacement. Strict DATAGRAM mode may drop UDP when the DATAGRAM lane is unavailable. The design does not provide a direct physical-network UDP bypass.

## 4. Origin, administration and subscriptions

Origin requires MBD3 and rejects legacy MBD1/MBD2 OPEN. Profiles carry an explicit `egress_id`; an absent or invalid exit must not silently select a different route. Subscription JSON v2 is a separate version dimension from MBD3 and from the release number.

The browser-based Control Center is an **administration panel included in RC2**, not a browser VPN client. It manages users, credentials, subscriptions, ingress configuration and operational views. Keep it private by default; use the documented SSH tunnel or an explicitly secured TLS/access-control deployment. Component-local UI labels do not define the MBox release identity or wire-protocol generation.

## 5. What is implemented, modelled and not claimed

| Area | Present in the RC2 source | Covered by the v3.3 symbolic results | Not established by those results |
|---|---|---|---|
| Noise/PSK handshake | Go Noise implementation and MBD3 integration | Symbolic origin, key derivation relationships and message/event properties in the pinned model | Computational security of the primitives or Go refinement |
| BIND / RESUME | Client proof, server verification, root binding and session registry | BIND origin, RESUME authorization origin, matching chains and credential-disclosure alternatives | Correctness of every runtime race, persistence operation or Android lifecycle callback |
| Carrier recovery | QUIC/HTTPS path selection, one active carrier owner, bounded recovery and dormant standby | No universal theorem about path selection, standby scheduling or availability | Zero downtime, multipath or uninterrupted application traffic |
| APTCP / MBD3 | Logical session bridge and carrier replacement | The model includes the logical root, registration and resume relationships | Full implementation refinement or every data-plane delivery property |
| UDP | Logical association control and QUIC DATAGRAM/stream payload paths | Only the message/key properties explicitly present in the pinned model | Physical UDP leak-freedom, packet delivery or QoS |
| Android TUN / Lockdown | VpnService, TUN, HEV and protected gateway integration | Not a device-level operating-system proof | Fail-closed on every OEM/device and every stop/start condition |
| Mesh | No production mesh network in this RC2 source | The twelve v3.3 claims do not prove a mesh topology | Mesh routing, multi-hop authorization or mesh key lifecycle |

## 6. Research model and trust boundary

The v3.3 model contains 17 rule schemas and is pinned to the source revision recorded in `security/rc2/SOURCE_REVISIONS.json` (`d560aff...`). The final RC2 source baseline is later (`ebbb5a9...`). The research package records provenance, but explicitly does not claim a verified model-to-code refinement.

Lean checks the parsed, pinned model fragment, the event formulas and the formal proofs with its kernel. The bridge and parser cover this exact input and grammar fragment; they are not a verified parser/compiler for arbitrary Tamarin theories. The final package reports 34 modules, 12 claims (11 universal, one existential), 77 axiom reports and 24 passing regression tests. The allowed dependency reports are `propext`, `Quot.sound` and `Classical.choice`.

The results are symbolic, not computational. They do not establish AES-GCM/X25519/Noise implementation security, independent certification, physical leak-freedom, availability, traffic indistinguishability, or protection after compromise outside the explicit model.

## 7. Implementation guidance derived from the verified invariants

The proved properties provide design constraints for future code, not a certificate for code that has not been related to the model:

1. Keep one explicit logical root for the authenticated session; do not infer root identity from a transport name or an untrusted carrier identifier.
2. Bind the APTCP session identifier to that root through an authenticated BIND exchange. Both endpoints must verify the same client, root, binding identifier and root control key.
3. Accept RESUME only against an already bound root and only after checking a proof that binds the root, role/domain label and fresh ephemeral value. A transport handshake alone is not RESUME authorization.
4. Derive carrier-control, upload and download keys under distinct labels. Do not reuse a key across these families or across unrelated registrations.
5. Enforce uniqueness in the server registry: a key or authenticated output must not alias a different client/root/session registration.
6. Treat credential and key disclosures as explicit compromise events. A system-level revocation/rotation procedure must be implemented and tested; the symbolic theorem does not revoke a real PSK.
7. For any new carrier type, multi-hop route or mesh feature, add its state transitions and attacker actions to the model, regenerate the formulas, and re-prove the affected properties before making a security claim.

These constraints are useful when reviewing the implementation. They become an implementation guarantee only after a separate refinement argument connects the concrete Go/Android state machine and cryptographic API calls to the formal transitions, and after physical/network tests cover the operating-system boundary.
