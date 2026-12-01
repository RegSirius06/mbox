# Architecture — 1.0.0-beta.5.1
[Русский](ru/ARCHITECTURE.md) · [Security](SECURITY.md)

Android VpnService/TUN → HEV → Go core / Noise / record v2 → QUIC/HTTP3 gateway or HTTPS/Cronet (optional FastCGI) → Origin → allowlisted SOCKS5 exit. Gateway and relay are ingress components; different exit countries do not imply independent origins.

MBD2 authenticates the device and explicit `egress_id` in Noise OPEN. MBD1/empty OPEN and unauthenticated control are unsupported; an unknown or missing egress must not silently use another route. Subscription v2 is separate from MBD2. `MBD2` is the four-byte magic for the authenticated OPEN payload format (device ID plus explicit egress), not the name of the whole wire protocol or its record version. The original expansion of the letters MBD was not documented.

TCP and control use reliable MBox streams. QUIC application UDP can use the authenticated DATAGRAM lane, attached on demand, with per-epoch AEAD and replay protection; UDP AUTO falls back to streams. No periodic DATAGRAM PING. HTTPS carries UDP via reliable streams. ACK/replay and ordered DOWN delivery remain part of the session protocol.

AUTO is failover, not seamless multipath: a failed QUIC candidate is followed by HTTPS, bounded recovery and scheduled non-destructive QUIC probing. HTTPS removes idle keepalive; on-demand expiry recovery needs field validation. See [known limitations](../RELEASE_NOTES.md).

During awake AUTO recovery, protected QUIC H3 and HTTPS HEAD reachability checks run concurrently for up to 2.5 seconds; the first reachable carrier gets the sole Noise OPEN. A late QUIC result can trigger failback after HTTPS verification. If neither responds, the existing selection policy resumes. This is not a parallel authenticated session race or seamless stream migration.
