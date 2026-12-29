# MBox 1.0.1 · release readiness

[Testing](TESTING.md) · [Release criteria](../RELEASE_CHECKLIST.md)

Release `v1.0.1` is in preparation. Earlier acceptance results apply to v1.0.0. On 26 December 2026 the operator confirmed that the Android client and updated Control Center worked and [checked the Caddy route and one HTTPS client](ADMIN_SCREENS.md).

- The operator confirmed completion of the 72-hour REG.RU trial. One Origin returned HTTP 200 after scheduled rotations on 21 and 22 December 2026. This result is specific to that installation.
- Android force-stop exposed direct DNS traffic. Physical network coverage and migration checks were partial. Repeat Samsung sleep and wake on Wi-Fi and mobile data after the QUIC recovery changes.
- Before publishing, verify clean installation, data-preserving upgrade, live quota enforcement, backup recovery and the APK signer. Model verification cannot substitute for device tests.
