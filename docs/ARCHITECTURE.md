# Architecture — MBox 1.0.0-beta.5.2

<!-- MBOX-BETA52-DOCS -->
> **Preparing 1.0.0-beta.5.2.** Target public versionCode 14. The current private build still identifies as 1.0.0-beta.5.1 (versionCode 13); do not publish it as 5.2. [Status and release gates](BETA52_STATUS.md).

[Русский](ru/ARCHITECTURE.md) · [Security](SECURITY.md) · [Integration](BETA52_MBD3_INTEGRATION.md)

Android VpnService/TUN → HEV → Go core. MBD3 runs the application mux over one logical APTCP session; its physical carrier uses existing Noise HTTP framing (record v2), either protected QUIC/HTTP3 gateway or HTTPS/Cronet, optionally FastCGI. Origin feeds the carrier into a local APTCP bridge and logical mux, then the allowlisted SOCKS5 egress. MBD2 retains its original mux/Noise lifecycle. The two versions can share one Origin without new public listeners.

Authenticated OPEN binds the account, device, explicit egress and protocol; resume also binds the logical identity and proof. Generation checks protect stale carriers. MBD2 and MBD3 are OPEN markers, distinct from subscription v2 and record v2. MBD1 and implicit default egress are unsupported. Unknown or invalid routes must not select a different egress.

Protected stateless preflight authenticates a candidate without allocating/replacing a logical session. Only the selected carrier resumes. APTCP can retain TCP streams and association control across ordinary carrier replacements; physical offline or destroyed logical state requires a fresh session. UDP payload is not replayed through APTCP: it is sent over the current authenticated DATAGRAM or stream path. See [UDP](UDP.md).

The Android supervisor owns fresh core attempts, fail-closed TUN/HEV and physical-network waits. MBD3 has bounded carrier recovery; protocol AUTO separately permits authenticated MBD2 fallback after repeated failed fresh starts. See [stabilization](BETA52_STABILIZATION.md). A healthy session is not deliberately interrupted to switch protocol. This is not seamless multipath, and CONNECTED is not proof of working egress or all application traffic.

The relay/gateway are ingress components, not exits. Different configured countries need not be independent Origins. SOCKS5 exit routing is external to MBox; see [sing-box](SINGBOX.md).
