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
