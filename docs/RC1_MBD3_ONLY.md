# 1.0.0-rc.1 development: MBD3-only (#60)

This describes the development branch, not the published beta.5.2 release.
MBD3 OPEN and its authenticated version reply are now mandatory on both
client and Origin. MBD1/MBD2 OPEN is rejected after Noise authentication.
Android uses only the protected carrier descriptor; there is no protocol
selector, MBD2 fallback, or Java transport race/failback state machine.
QUIC/HTTPS selection and replacement remain in the existing MBD3/APTCP code.

## Migration and compatibility

- Back up the existing server configuration, credentials, database and binary.
  Keep beta.5.2 available for rollback. Do not deploy this branch in production
  before RC acceptance and migration of all users.
- First verify that the existing beta.5.2 Origin supports MBD3 and that every
  client uses MBD3. Test upgrading the client against this Origin in staging.
  An MBD2-only client cannot connect to the RC Origin. Older clients may need
  a manually downloaded signed APK if their VPN-dependent updater cannot run.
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
The existing APTCP dependency is unchanged.

## Required acceptance before release

Run all Go, race, Python/host Java and Android build checks. The loopback
`TestMBD3HTTPIndependentSessions` uses two different authenticated devices on
one account, verifies authenticated preflight without allocation, replacement
of two carriers, preservation of TCP/UDP and independent teardown. Run with
`MBOX_MBD3_E2E=1 MBOX_MBD3_GATEWAYS=1 MBOX_MBD3_UDP=1`. Test actual Android
handover, fail-closed TUN, Lockdown, sleep, physical network loss, and recovery
on an isolated staging Origin. Confirm rejection of authenticated MBD2 OPEN,
credential revocation and quotas. No release is authorized by source tests alone.
