# UDP transport — 1.0.0-beta.5.2

<!-- MBOX-BETA52-DOCS -->
> **Preparing 1.0.0-beta.5.2.** Target public versionCode 14. The current private build still identifies as 1.0.0-beta.5.1 (versionCode 13); do not publish it as 5.2. [Status and release gates](BETA52_STATUS.md).

In MBD3 association control survives ordinary carrier replacement in the logical mux; payload never traverses APTCP. DATAGRAM epoch/key are fresh per physical carrier. UDP AUTO may use streams, strict DATAGRAM may drop packets.

[Русский](ru/UDP.md) · [Architecture](ARCHITECTURE.md) · [DATAGRAM design](QUIC_DATAGRAM_DESIGN.md)

- HTTPS/Cronet carries authenticated application UDP inside reliable MBox streams over TCP.
- QUIC/HTTP3 uses real UDP to the gateway. Application UDP can use the on-demand authenticated DATAGRAM lane with independent AEAD epochs and replay protection. TCP/control remain on reliable streams.
- UDP AUTO falls back to streams; STREAMS-only and DATAGRAM-only are diagnostic modes. DATAGRAM-only may drop UDP if unavailable. There is no direct physical UDP fallback.
- The lane retires when idle and reattaches on demand; no periodic DATAGRAM PING. A real Telegram call and subsequent idle retirement were observed in beta.5.1.

Physical IPv4/IPv6/DNS/UDP capture and Lockdown validation remain open (#30). Do not disable TLS checks or claim universal UDP availability. See [release notes](../RELEASE_NOTES.md).
