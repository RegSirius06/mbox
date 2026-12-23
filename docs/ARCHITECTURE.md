# Architecture — MBox 1.0.0-rc.3

[Русский](ru/ARCHITECTURE.md) · [Security boundaries](SECURITY.md) · [RC2 formal architecture](../security/rc2/ARCHITECTURE.md)


## Runtime path

```text
Android VpnService / TUN
  → HEV tun2socks
  → private app-local IPC
  → Go client core
  → MBD3 logical APTCP session
  → authenticated Noise carrier
  → QUIC/HTTP3 or HTTPS/Cronet ingress
  → Origin session registry and policy
  → configured SOCKS5 egress
```

FastCGI and the QUIC gateway are optional ingress components, not exits. Origin is the trusted endpoint that authenticates the client and applies the explicit egress policy.

## MBD3 and carrier lifecycle

MBD3 separates one logical APTCP session from the replaceable physical carrier. The logical mux owns application streams and UDP-association control. The carrier provides authenticated transport over QUIC/HTTP3 or HTTPS/Cronet.

Manual reconnect, automatic recovery and planned promotion use one activation owner. During recovery the client can check protected candidates, but only one authenticated candidate is promoted. Active policy may keep one dormant authenticated alternate carrier; it is not attached to APTCP and carries no application payload. It is not a second logical session.

RESUME is bound to the previously established logical root and the fresh carrier proof. A successful outer connection alone is insufficient: normal authenticated resume and logical liveness verification are required. Recovery is bounded; after repeated authenticated RESUME rejection a fresh logical session may be started. That fresh session cannot preserve the old TCP streams.

## Noise, BIND and key separation

The current suite is `Noise_NKpsk0_25519_AESGCM_SHA256`. BIND associates the local APTCP identifier with the authenticated logical root. RESUME proves possession of the root control key and binds the new carrier to the root and a fresh ephemeral value. The model describes separate carrier-control, upload and download key families.

The formal v3.3 results apply to the pinned symbolic theory, not automatically to every runtime operation. See [the theorem catalogue](../security/rc2/THEOREMS.md) and [formal architecture boundary](../security/rc2/ARCHITECTURE.md).

## UDP

Association control stays in the reliable logical mux. Payload may use authenticated QUIC DATAGRAM or stream fallback. UDP is best-effort; in-flight packets may be lost or reordered during carrier replacement. Strict DATAGRAM mode may drop UDP when unavailable. No direct physical UDP fallback is intended.

## Origin, panel and egress

Origin accepts MBD3; legacy MBD1/MBD2 OPEN is rejected. A profile must name an explicit `egress_id`. An absent or invalid egress must not silently select another route. Subscription JSON v2 is a separate format version from MBD3 and from the application release number.

The web Control Center is an Origin administration panel, not a browser VPN client. Keep it private by default. FastCGI/REG.RU and QUIC are ingress paths; the configured SOCKS5 service is the egress.

## Platform scope

Android is the integrated end-user VPN client in this source tree. Linux has server/relay and reusable Go components, including a limited direct HTTPS carrier path for desktop development; this branch is not a packaged desktop GUI client. Windows/macOS/iOS full-device clients are not delivered by this RC3 branch.

## Non-goals and security limits

MBD3 is not seamless multipath. There is no zero-downtime guarantee. `CONNECTED` does not prove that every application destination or exit is reachable. The formal study is not a computational cryptographic proof or Go/Android refinement. The physical Android audit has mixed results; see [RC2 physical audit](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/docs/RC2_PHYSICAL_LEAK_AUDIT.md).

## RC3 accounting

A local datagram socket pair sits between TUN and HEV. After carrier generation verification, the client counts TCP/UDP payload at that boundary, using Android socket ownership. It cannot confirm delivery at Origin. Addresses are held in a bounded in-memory flow cache. SQLite retains time buckets, app package, transport, network and aggregate bytes. Device overhead needs measurement.
