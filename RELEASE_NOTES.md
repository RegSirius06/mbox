# MBox v1.0.0-rc.2 — release notes
<!-- Document lineage: this RC2 page supersedes the corresponding 1.0.0-rc.2 candidate documentation. -->

> **Release candidate / prerelease. Not a stable release.**

[Русский](RELEASE_NOTES.ru.md) · [Acceptance status](docs/STATUS.md) · [Security research](security/rc2/README.md)


MBox RC2 continues the MBD3-only protocol path and focuses on connection recovery, Android operation and a reproducible formal study.

## What changed

### Connection and transport recovery

- Manual reconnect, automatic recovery and planned carrier promotion now share one activation owner.
- MBD3 keeps the logical APTCP session above the physical QUIC/HTTPS carrier. An ordinary authenticated carrier replacement can preserve established TCP streams.
- Recovery may check eligible protected QUIC/HTTPS candidates in parallel, but only one authenticated candidate is promoted for the existing logical session.
- Active policy can prepare one dormant authenticated alternate carrier. It is not attached to APTCP and does not carry application data before promotion.
- RESUME remains authenticated and bound to the logical root. A replacement carrier is accepted only after the normal resume and logical liveness checks.
- Recovery is bounded by five windows and a 28 min 40 s overall budget. Three consecutive authenticated RESUME rejections can cause the client to abandon the old logical session and try a fresh one.

This is not multipath, seamless roaming or a guarantee of zero packet loss. A fresh logical session cannot preserve the old TCP streams. When the physical network or Origin is unavailable, successful recovery cannot be guaranteed.

### Android

- Updated profile and subscription workflows, including grouped profile presentation and subscription actions.
- Improved first-run and in-app guidance, RU/EN text and stability settings.
- Notification settings and stability recommendations after repeated unexpected losses.
- Quick-settings entry points and reconnect guidance.
- Active/passive maintenance policy to balance background liveness traffic and power use.

Android Doze, vendor scheduling, Always-on/Lockdown and the underlying physical network still affect behaviour. A UI state or authenticated carrier does not prove that every application destination or SOCKS5 exit is reachable.

### UDP and ingress

Application UDP can use the authenticated QUIC DATAGRAM lane or the permitted reliable-stream path. DATAGRAM is best-effort; strict DATAGRAM mode may drop packets when the lane is unavailable. REG.RU shared hosting/FastCGI remains an optional ingress with provider-controlled CPU/worker quotas; the RC2 Origin lab did not test a remote REG.RU deployment.

### Origin and administration

- Fresh-install dependency bootstrap for the exercised Ubuntu/Debian path.
- Explicit upgrade, backup and software restore operations.
- The browser Control Center remains an administration panel for Origin; it is not an end-user browser VPN client.
- FastCGI/REG.RU remains an optional ingress. Provider CPU/worker quotas are external and have not been established as safe for every workload.

### Formal security research

The v3.3 Lean package is merged into the RC2 branch. It checks twelve claims against a pinned 17-rule symbolic model of Noise, BIND and RESUME:

- eleven universal trace properties;
- one existential witness showing an honest RESUME execution is reachable.

The package records 34 Lean modules replayed, 77 axiom reports and 24 passing regression tests. The dependency audit lists only Lean's standard `propext`, `Quot.sound` and `Classical.choice`.

This is a symbolic source-model result. It is not a computational cryptographic proof, independent certification, Tamarin verification of all twelve claims or a machine-checked refinement of the Go/Android implementation. The model does not prove mesh networking.

## Compatibility and upgrade

MBD3 is mandatory in the current client/Origin path. Legacy MBD1/MBD2 OPEN is rejected. Do not infer compatibility with earlier beta clients merely because they supported MBD3. Update matched client and Origin revisions together and retain verified backups of configuration, server keys, SQLite state and subscription material.

The subscription JSON version (`v2`), MBD3 wire generation and application release version are different identifiers.

## Known limitations and acceptance

- The physical Android audit found scenarios with no direct user Internet traffic and other scenarios with direct DNS/TCP observations, including manual stop/start and one full-outage case. See [the full audit](docs/RC2_PHYSICAL_LEAK_AUDIT.md). Absolute no-leak behaviour is not claimed.
- The recorded CI run had 14 successful checks and two skipped `long-transport` jobs. Long-duration transport/soak acceptance is not established by those skipped jobs.
- The disposable Ubuntu Origin installation test passed the listed fresh-install, same-version upgrade, state-preservation and explicit software-restore scenarios. It did not establish end-to-end egress because the test SOCKS5 upstream was unavailable; remote relay deployment was not tested.
- No independent external security audit has been completed.

## Release artifacts

The Android package uses `versionCode 16`; this is the Android package build counter, not the MBox product release identifier.


MBox `v1.0.0-rc.2` is a prerelease. Publish only artifacts built from the exact reviewed RC2 release source. Before distribution, verify the embedded release identity, package identity, signer, updater metadata and SHA-256 for every client/server artifact. A source documentation update is not a substitute for building and validating the binaries.
