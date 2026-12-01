# MBD3 integration boundary

Development only; do not deploy to production before acceptance.

- Root Go module; native-quic and common/dgram, common/originauth retain their modules.
- APTCP v1.1.0 (3875fadcdd8437632763b52870ae902854b75e26), original library, Apache-2.0.
- MBD2 OPEN and reply unchanged. MBD3 authenticated OPEN selects a separate mode, reply includes MBD3. No fallback to MBD2 on failure.
- MBD3: existing logical mux -> one APTCP logical session -> loopback bridge -> existing Noise HTTP stream -> server-local APTCP -> logical mux -> configured SOCKS egress. APTCP binding uses a domain-separated proof of the Noise control key and APTCP session ID. No new public listener.
- Fixed Noise carrier only. Replacement of the entire carrier with preserved logical streams, transport racing, Android offline lifecycle and UDP are subsequent work (#51–53). Existing carrier ACK/replay is retained in this stage. No claim of hard memory bound or local adversary resistance.
- Server [server] mbox.conf: legacy_mbd2_enabled=true, mbd3_enabled=false, aptcp_buffer_bytes=5242880; rendered in transport object. Direct JSON uses identical keys. Changes require explicit sync/restart in staging.
- Client transport.protocol=MBD3 or MBOX_PROTOCOL=MBD3; default MBD2. Android diagnostics switch only when disconnected. MBD3 rejects UDP instead of bypassing VPN. Buffer setting: transport.aptcp_buffer_bytes (65536..5242880).
- APTCP timeout 35 minutes, initial connection/binding bounded separately. Global queue admission reserves estimated buffers; measure RSS and resolve upstream soft threshold before production.
- Run go mod verify, go test -race ./..., then MBOX_MBD3_E2E=1 go test -race -run '^TestMBD3HTTPBothProtocols$' -timeout=3m ./server. E2E uses real client subprocess, local HTTP and local SOCKS echo. It does not test actual QUIC/HTTPS, Android lifecycle, frontend Origin HMAC middleware or released historical clients.

## Independent Noise carrier lifecycle (experimental)
A logical origin is registered separately from physical Noise carriers and consumes one session admission slot. A replacement OPEN carries the root identity plus a domain-separated proof inside Noise. The Origin verifies account, auth handle, PSK hash, device, route and resolved egress. A candidate does not displace a carrier until its authenticated physical OPEN; generations cannot move backwards. APTCP itself performs RESUME. An authenticated DETACH closes only the physical carrier; CLOSE on the active carrier closes the logical origin.

The Go recovery worker recreates a Noise carrier using the currently configured HTTP transport, without rereading Android temporary credential files. Five active windows with pauses are bounded by APTCP retention. This does **not** yet switch Java Cronet/QUIC transport instances, implement the Android recovery UI, or carry UDP. Keep MBD3 opt-in and do not deploy for general traffic. A fresh same-identity logical session replaces an old one only after successful APTCP binding. This is not a substitute for the Android offline event tests.

## Android protected carrier candidates
MBD3 uses an app-private atomic descriptor with protected Cronet and QUIC gateways. Go never falls back to direct networking in this mode. AUTO races independent stateless authenticated Noise preflights (no APTCP RESUME, no server session allocation); the winner alone opens a carrier. On network change Android refreshes gateways without restarting the core, unless all physical networks are lost. Failback probes QUIC while HTTPS is alive; APTCP resumes only after selecting the candidate. A physical-network disappearance intentionally closes the core and uses the existing Android offline wait. This iteration needs real-device QUIC/Cronet, cancellation, offline and battery acceptance; UDP remains disabled in MBD3.

## Logical UDP associations (experimental)
UDP OPEN/READY/CLOSE stay in the reliable logical mux; packet payload is sent only through the active physical Noise carrier, using the existing authenticated QUIC DATAGRAM lane or stream fallback. No UDP payload is written to APTCP. A carrier change preserves the logical HEV/SOCKS5 association, but in-flight datagrams may be lost or reordered. A new DATAGRAM attachment uses the new physical Noise SID, fresh keys and epoch; strict DATAGRAM mode does not silently use streams. Existing association idle/rate/quota rules still apply. Physical offline terminates the whole logical session.

For the personal APK retain the beta.5.1 versionName and versionCode 13; keep the exact core commit in diagnostics and do not publish or tag the experimental binary. A future beta.5.2 release needs a greater versionCode and the same signer.

### Private device acceptance journal

The existing bounded two-file local event journal now contains fixed-label VPN state,
TUN lifecycle, core lifecycle, APTCP binding, carrier loss/resume, elapsed recovery
milliseconds, recovery windows/pauses, and authenticated path/generation changes.
`CARRIER_RESUMED` means the logical probe succeeded; `PATH_VERIFIED` additionally
requires the current Android gateway to match. Repeated health checks are not events.
`CORE_LOG_END` means the log pipe ended, not necessarily a crash.

During VPN service use a local sample is taken immediately and every five minutes:
Android-process PSS and cumulative CPU milliseconds, protocol/state/path, display
and Doze state, device battery percent, charge counter (uAh), charging-source flags
and average battery current (uA, signed). The Android-native MBox and QUIC processes
sample their own current RSS, peak RSS (KiB) and cumulative CPU milliseconds at the
same nominal interval independently. Native samples reset on process restart.
PSS and RSS are different accounting metrics; never sum them as total unique memory.
`NA` denotes unavailable measurements. Battery values are device-wide, not per-app
energy attribution. Compare matched MBD2/MBD3 periods on the same handset with the
same screen/charging/workload conditions. No root, extra permissions, network
requests, alarms or wake locks are introduced. Deep sleep can delay sample times.
All records stay local until the user explicitly exports the event journal.
