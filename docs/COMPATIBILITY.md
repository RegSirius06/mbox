# Subscription compatibility

[Handbook](README.md) · [Русский](ru/COMPATIBILITY.md)

A private HTTPS subscription URL carries a bearer token. The issuer looks up the account and returns JSON profiles with id and link. Each mbox:// link has its own schema. Subscription v2, nested profile v1 and MBD3 evolve independently.

| Change | Client in this branch |
|---|---|
| Optional mirrors, extensions or unknown account metadata | No connections to unknown URLs. Unknown top-level keys are excluded from the new cache |
| Optional transport.mux | Reads known settings. The original opaque link may retain extensions |
| Missing display name | Uses an available profile name, fragment or identifier |
| Missing android_http_stack or diagnostics | Default stack and empty diagnostics |
| No QUIC fields at all | HTTPS without an additional QUIC endpoint |
| Missing required key, address, client_id or egress_id on a fresh bundle | Reject the response. Older local links retain their previous route handling |
| period_expired | Contact the administrator |
| Unsupported schema | Negotiation error. Required incompatible semantics need a negotiated version |

The mirror example tests optional extensions only. Actual failover needs trusted endpoints and binding to the same account. Do not forward bearer tokens to arbitrary hosts.

Test both directions for each release pair. Universal compatibility is not promised. Optional additions cannot change the semantics of an understood field or silently remove mandatory fields. [Server periods](PERIODS.md)
