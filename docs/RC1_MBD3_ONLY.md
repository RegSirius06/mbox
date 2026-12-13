> **Historical record — not an RC2 runbook.** This page preserves the design, commands and evidence from the named beta/RC1 period. For current operation use the [MBox RC2 documentation](README.md) and [RC2 acceptance status](STATUS.md).

# 1.0.0-rc.1 development: MBD3-only (#60)



This describes the development branch, not the published beta.5.2 release.
MBD3 OPEN and its authenticated version reply are now mandatory on both
client and Origin. MBD1/MBD2 OPEN is rejected after Noise authentication.
Android uses only the protected carrier descriptor; there is no protocol
selector, MBD2 fallback, or Java transport race/failback state machine.
QUIC/HTTPS selection and replacement remain in the existing MBD3/APTCP code.

## Migration and compatibility

**Final 1.0.0-rc.1 is incompatible with earlier beta releases in both directions.** The Noise prologue, control-key derivation, authenticated control and RESUME binding were hardened. This is a cryptographic protocol change, not just removal of MBD2. The underlying Noise primitive suite is retained.

- Back up config, keys, SQLite, subscription state, old binary and old signed APK. Prepare matched RC.1 Origin and client; validate them on a separate lab before a coordinated production maintenance window. Older clients may need a manually downloaded signed APK if their VPN-dependent updater cannot run.
- Do not infer final RC.1 compatibility with beta.5.2 merely from MBD3 support. Keep SSH access outside the VPN. See the [complete handbook](ORIGIN_OPERATIONS.md) and [security overview](../security/README.md).
- Retain existing accounts, keys, profiles, device IDs and egress routes. The
  server flags `legacy_mbd2_enabled` and `mbd3_enabled` are removed; mboxctl
  discards old INI values when loading and no longer emits them in runtime JSON.
  Older runtime JSON fields are ignored. APTCP is always enabled, and its
  existing `aptcp_buffer_bytes` limit remains configurable.
- Old client protocol preferences and `transport.protocol`/`MBOX_PROTOCOL`
  are no longer used. Transport and UDP modes remain independent settings.
- Upgrade the staging Origin only after clients have been tested. For rollback
  restore the backed-up beta server binary and configuration together; verify
  services and the actual tunnel. Do not rely on removed protocol flags.

The string `MBD2` in the DATAGRAM attachment format is a distinct authenticated
wire-format marker, not a legacy Noise OPEN. Changing it would break existing
MBD3 DATAGRAM interoperability. Shared Noise, HTTP records, physical stream
queues, UDP guards and logical mux primitives are not a second VPN protocol.
Final RC.1 uses the pinned local `third_party/ptcp_go` and private transport boundaries; see [local IPC](../security/LOCAL_IPC_RC1.md).

## Required acceptance before release

Run all Go, race, Python/host Java and Android build checks. The loopback
`TestMBD3HTTPIndependentSessions` uses two different authenticated devices on
one account, verifies authenticated preflight without allocation, replacement
of two carriers, preservation of TCP/UDP and independent teardown. Run with
`MBOX_MBD3_E2E=1 MBOX_MBD3_GATEWAYS=1 MBOX_MBD3_UDP=1`. Test actual Android
handover, fail-closed TUN, Lockdown, sleep, physical network loss, and recovery
on an isolated staging Origin. Confirm rejection of authenticated MBD2 OPEN,
credential revocation and quotas. No release is authorized by source tests alone.
