# MBox 1.0.0-rc.3 · release readiness

[Testing](TESTING.md) · [Release criteria](../RELEASE_CHECKLIST.md)

This development branch contains changes on top of the published candidate. A stable build is pending.

- The operator confirmed completion of the 72-hour REG.RU trial. One Origin returned HTTP 200 after scheduled rotations on 21 and 22 December 2026. This result is specific to that installation.
- Android force-stop exposed direct DNS traffic. Physical network coverage and migration checks were partial. Repeat Samsung sleep and wake on Wi-Fi and mobile data after the QUIC recovery changes.
- Before publishing, verify clean installation, data-preserving upgrade, live quota enforcement, backup recovery and the APK signer. Model verification cannot substitute for device tests.
