# MBox RC.1 — trust boundaries v0.5 (research obligations)

Base: 14a7ced0b762ef271e0ddf9f35b518075bf79b16 + tested v0.4 + Lean syntax fix.
This supplement changes research models only. It does not patch Android IPC,
Origin IPC, sing-box configuration, provisioning wire format or production code.
No Lean/Tamarin execution of these changes in the authoring environment.

## Data path and separate trust domains

```
Android app/TUN -> HEV -> local SOCKS -> Go/APTCP bridge -> Noise Seal
     -> HTTPS/QUIC -> untrusted relay (outer TLS may end here) -> Origin
     -> Noise Open -> local APTCP -> local SOCKS TCP/UDP -> sing-box
     -> configured outbound/exit -> destination
```

In the pinned source:
- `common/aptcpbridge/bridge.go`: `net.Listen("tcp", "127.0.0.1:0")` and
  `io.Copy` on accepted local sockets; `client/mbd3.go`: aptcp.NewClient
  uses that TCP port. `server/mbd3.go`: aptcp.NewServer on loopback with port 0.
- `common/mbd3/adapter.go`: `Bind` checks HMAC at session establishment;
  it is not encryption/authentication of every subsequent local frame.
- `client/main.go` and `client/socks_guard.go`: local SOCKS and command policy;
  command validation is not process authentication.
- `server/egress.go`: validates the named SOCKS5 upstream as literal loopback.
  `server/streams.go`: dials upstream with `net.DialTimeout`; for physical MBD3
  stream the destination is local APTCP, for the logical path it is upstream.
  `server/udp_socks.go`: loopback SOCKS5 UDP ASSOCIATE, explicitly no-auth,
  then UDP relay; wrapping is not encryption. Address/port restrictions and
  no direct UDP target dialing are useful fail-closed routing, not IPC privacy.
- `relay/main.go`: HTTP reverse proxy; outer TLS termination does not remove
  inner Noise encryption. ClientID, session routing, lengths, timing and
  peer addresses are not claimed secret. No claim of traffic-analysis resistance.
- Actual sing-box configuration and network namespace/process permissions on
  production hosts have not been inspected. In particular, do not assume every
  outbound is encrypted: direct/other routes and DNS must be assessed separately.
  Even encrypted outbounds terminate somewhere; application TLS may independently
  protect payload, but does not hide all destination metadata from proxies/exits.

A passive network attacker, full relay administrator, ordinary Android app
(other UID), unprivileged Linux process (other UID), process under same service
UID, compromised subscription issuer/TLS, revealed individual keys, and root/
OS compromise are distinct capabilities. Reading and connecting/injecting are
also different. A loopback listener may be reachable to other processes but
this alone does NOT prove packet capture or traffic theft. A normal app does
not automatically get packet capture, another VPN's TUN FD, or process memory.
Full OS/root access at a plaintext endpoint is outside a pure tunnel guarantee.
An app-owned local socket must not be assumed inaccessible solely because its
port is randomized. A malicious local process could disrupt service even when
payload confidentiality is maintained; availability is a separate property.

## Provisioning

`android/app/src/main/java/io/mbox/android/SubscriptionStore.java` at the base:
HTTPS required, redirects disabled, standard Android URL TLS, JSON validation,
consistent clientID/PSK/Origin public key within each bundle; on refresh
`checkIdentity` compares previous clientID and Origin public key (not PSK or
route). No independent profile-signature verification was found in that path.
This is source evidence, not execution of Android TLS or trust-store checks.
Trusted QR URL authenticates the address/token, not arbitrary future responses.
Model authenticated HTTPS separately from TLS/issuer compromise, including
bearer-token and profile-secret disclosure. If compromised relay hosts the
subscription issuer or holds its secrets, the relay-only theorem is inapplicable.
An additional signed profile scheme would need independently anchored trust,
plus separate confidentiality for the PSK; a signature alone is not sufficient.
No such new wire scheme is introduced in this patch. Refresh/rollback/revocation
and certificate-trust configuration remain separate obligations.

## Acceptance criteria before claiming local-path security

| Boundary | Required evidence / next design decision |
|---|---|
| Android HEV -> local SOCKS | Ordinary test app under another UID cannot use or impersonate MBox's local SOCKS endpoint; use synthetic traffic on a dedicated test device. Assess existing HEV API, prefer app-private IPC or existing authenticated local transport. |
| Android Go -> APTCP bridge | Inspect upstream ptcp_go API for in-process net.Conn/Listener support. Prefer eliminating public-in-namespace TCP endpoint, then app-private Unix socket with verified UID/directory permissions if supported. Preserve recovery, TCP and UDP behavior. Do not fork crypto merely to compensate for IPC. |
| Origin Noise -> APTCP | Same isolation requirement against unrelated Linux service UIDs. Confirm endpoint ownership and same-UID threat separately. |
| Origin -> sing-box | Verify actual listeners, UDP association and service identities. Prefer isolated IPC/network namespace shared only by the two intended services or narrowly scoped process/UID-based access controls, after integration checks; do not assume TCP/UDP loopback means private. Test unintended connection/injection rejection and intended TCP/UDP egress, route fail-closed and recovery. No blind production firewall changes. |
| sing-box -> exits | Inventory actual inbound/outbound/DNS routes without publishing endpoints, PSKs or other secrets. Distinguish encrypted links, direct egress, and endpoint trust. |
| relay | Use a controlled test relay with synthetic payload markers; verify it receives only Noise ciphertext and allowed metadata, also when external TLS terminates there. No production packet captures or third-party traffic. |

Tests must use dedicated lab identities, non-sensitive synthetic traffic, and
no production keys. Negative tests should separate unauthorized connection,
reading existing plaintext, modification, and denial of service; do not label
connection reachability as traffic disclosure without evidence. Test both
client and server directions. Run old and patched versions with same setup.

## Formal scope

`MBox.lean`: direct/TLS/unverified import, conditional response authenticity,
concrete counterexample for trusted URL alone, refresh identity counterexample,
and explicit plaintext-boundary dependency. These are small logical contracts,
not security proofs of TLS, OS/IPC, or sing-box. Existing nonce/replay/budget
and ideal cryptographic theorems are preserved; more axiom reports are printed.
`mbox_v2.spthy`: only guardedness correction, with unchanged protocol rules;
its Provision rule remains a conditional trusted-credentials abstraction.
`mbox_boundaries.spthy`: separate ideal established transport and TLS models,
with explicit local read capability events and expected attack witnesses.
Not a composed proof of full handshake+subscription+APTCP+egress. The local
read rules model the consequence IF that capability exists, not its real-world
exploitability. No local integrity/refinement/liveness theorem is supplied here.
`verify.sh`: requires supported Maude, enables derivation checks with larger
configurable timeout, verifies both theories and every listed lemma, refuses
incomplete results. Witness verification denotes the modeled negative case.
CryptoVerif and numerical AES-GCM bounds remain OPEN. Public release docs wait
until actual results, assumptions and unresolved issues are reviewed.
