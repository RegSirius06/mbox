# MBox 1.0.0-rc.3 · release readiness

[Testing](TESTING.md) · [Release criteria](../RELEASE_CHECKLIST.md)

This development branch contains changes on top of the published candidate. A stable build is pending.

- One Origin recorded scheduled REG.RU rotations on 21 and 22 December 2026. Each stopped one worker and returned HTTP 200. A continuous 72-hour observation and tunnel checks remain separate.
- Android force-stop exposed direct DNS traffic. Physical network coverage and migration checks were partial. The Samsung wake issue remains unexplained.
- Before publishing, verify clean installation, data-preserving upgrade, live quota enforcement, backup recovery and the APK signer. Model verification cannot substitute for device tests.
