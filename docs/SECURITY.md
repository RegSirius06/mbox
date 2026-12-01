> **1.0.0-beta.5.1 — current context.** The material below is retained as a historical reference, not current compatibility guidance or acceptance evidence. Use [status](BETA51_STATUS.md), [architecture](ARCHITECTURE.md) and [server setup](SERVER_QUICKSTART.md). MBD2 and explicit egress are mandatory; old formats are unsupported. FastCGI HTTP 500 remain unresolved; optional rotation is disabled on the test deployment. Physical leak testing and independent security review are incomplete.

> **beta.4.4 security status:** an independently authenticated QUIC DATAGRAM UDP lane and MBD2 country routing are now implemented; the additional AEAD epoch/replay scheme has **not** had independent cryptographic review. Neither successful Android reconnects nor passing Go tests prove physical-interface no-leak, Lockdown, TLS rotation or shared-host resource safety. See [current architecture](ARCHITECTURE.md) and [release checklist](../RELEASE_CHECKLIST.md). The older beta.4.1 section below is historical.

> Candidate beta.4.1: [security verification pending](BETA4_1_STATUS.md) and [QUIC TLS operator runbook](QUIC_TLS_ROTATION.md). Physical leak capture is required before any P0 claim.

<!-- MBOX-BETA4.1-ACTIVE-CONTEXT -->
> **Current beta.4.1 context:** The client checks authenticated Noise session health and can recover QUIC without restarting the VPN; see [current status](BETA4_1_STATUS.md), [transport/camouflage limits](TRAFFIC_CAMOUFLAGE_LIMITS.md), and [test evidence](TESTING.md). Older beta.2/3/4 observations in this document are historical, not proof of current P0 leak safety.

# MBox security boundaries — beta.4.1

[Русский](ru/SECURITY.md) · [Android guide](ANDROID_BETA4_1.md) · [Test plan](ANDROID_FAIL_CLOSED_TEST_PLAN.md)

**Experimental software; not independently security-audited.** Successful APK signing, a passing test suite, and a working VPN status do not prove absence of traffic leaks.

### Protections in the implementation

- MBox application traffic uses Noise authenticated encryption with server identity and per-profile secrets. The outer HTTPS/QUIC layer does not replace Noise.
- DOWN replay/ACK and bounded queues, session and stream limits guard important loss and resource failure modes; not every long soak or churn scenario is proven.
- Android uses `VpnService`/TUN. The intended design routes application traffic only through the MBox core. Only protected/bound outer transport sockets should use the physical network.
- The release APK is signed with a persistent certificate. Expected certificate SHA-256: `17fd9f930b8356beca8251dd215220771a3d020e56fb6a703b526c35cccd7586`. This is the **publisher** certificate, not a QUIC trust anchor.
- Release APK does not bundle the operator's QUIC endpoint; trusted QUIC TLS certificate is imported per profile.

### Remaining risks

- Physical-interface captures and kill/crash/handover validation for DNS, TCP, UDP, IPv4 and IPv6 across devices/carriers are still outstanding. Enable Android **Always-on VPN** and **Block connections without VPN** and test them. Do not claim certified fail-closed behavior based on UI state alone.
- `mbox://` links carry reusable secret credentials. Do not share them, raw logs, private keys, provisioning exports, or real backend config in public issues.
- The ISP observes the outer destination/protocol, timing and packet sizes. HTTPS frontend can observe request metadata; the origin handles authenticated decrypted traffic. Cronet reduces a particular implementation fingerprint but is not perfect browser impersonation or DPI immunity.
- Session identity, long-lived provisioning/PSK, frontend DoS boundaries, supply-chain reproducibility and independent audit are ongoing work.
- The test QUIC server certificate expires **2026-12-07**. Renew it and distribute an authenticated trust update, never an insecure TLS fallback.

Security reports should minimize sensitive network data and use private disclosure channels when needed.
