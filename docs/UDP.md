# UDP transport — MBox 1.0.0-rc.3

[Русский](ru/UDP.md) · [Architecture](ARCHITECTURE.md)


In MBD3, UDP association control remains in the reliable logical mux. UDP payload is carried over the current authenticated physical carrier; it does not become an APTCP byte stream.

- **QUIC/HTTP3:** application UDP may use the authenticated DATAGRAM lane with independent epochs and replay protection.
- **HTTPS/Cronet:** application UDP uses the permitted reliable stream path.
- **AUTO:** may use DATAGRAM when available and fall back to streams according to the configured policy.
- **STREAMS-only:** keeps application UDP on reliable streams.
- **DATAGRAM-only:** may drop application UDP when the DATAGRAM lane is unavailable. It is a strict diagnostic/selection mode, not a guarantee of UDP delivery.

The DATAGRAM lane is created on demand and can retire when idle. TCP and control remain on reliable streams. A carrier replacement can lose packets already in flight; UDP is best-effort. There is no direct physical UDP fallback.

The physical Android audit did not establish universal UDP/IPv6 leak-freedom or delivery under all failure modes. Controlled DATAGRAM-only outage and broader physical UDP capture remain separate acceptance work. See [RC2 physical audit](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/docs/RC2_PHYSICAL_LEAK_AUDIT.md) and [status](STATUS.md).
