# Architecture — MBox 1.0.0-rc.1

<!-- MBOX-RC1-DOCS -->
> **1.0.0-rc.1 — release candidate in preparation (not published).** Android versionCode 15; publication requires final signed APK and acceptance. [Status and release gates](STATUS.md).

[Русский](ru/ARCHITECTURE.md) · [Security](SECURITY.md) · [Integration history](BETA52_MBD3_INTEGRATION.md)

Android VpnService/TUN → HEV → private peer-UID-checked Unix IPC → Go core. MBD3 runs the application mux over one logical APTCP session; its carrier uses hardened Noise and HTTP record v2 over QUIC/HTTP3 or HTTPS/Cronet, optionally FastCGI. Origin uses a private in-process APTCP bridge, logical mux and the allowlisted SOCKS5 egress. Only MBD3 is accepted; MBD2 OPEN is rejected; the beta cryptographic protocol is incompatible. See [local IPC](../security/LOCAL_IPC_RC1.md), [specification](../security/FORMAL_SECURITY.md) and [refinement](../security/formal/REFINEMENT_FINAL_RC1.md).

Authenticated OPEN binds the account, device, explicit egress and protocol; resume also binds the logical identity and proof. Generation checks protect stale carriers. MBD3 and the rejected MBD2 are OPEN markers, distinct from subscription v2 and record v2. MBD1/MBD2 and implicit default egress are unsupported. Unknown or invalid routes must not select a different egress.

Protected stateless preflight authenticates a candidate without allocating/replacing a logical session. Only the selected carrier resumes. APTCP can retain TCP streams and association control across ordinary carrier replacements; physical offline or destroyed logical state requires a fresh session. UDP payload is not replayed through APTCP: it is sent over the current authenticated DATAGRAM or stream path. See [UDP](UDP.md).

The Android supervisor owns fresh core attempts, fail-closed TUN/HEV and physical-network waits. MBD3 has bounded carrier recovery and fresh-session recovery; no protocol fallback. See [migration](RC1_MBD3_ONLY.md). This is not seamless multipath, and CONNECTED is not proof of working egress or all application traffic.

The relay/gateway are ingress components, not exits. Different configured countries need not be independent Origins. SOCKS5 exit routing is external to MBox; see [sing-box](SINGBOX.md).
