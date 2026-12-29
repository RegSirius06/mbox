# MBox 1.0.1 · verification results

[Testing](TESTING.md) · [Release criteria](../RELEASE_CHECKLIST.md)

On 29 December 2026 the operator confirmed an Android upgrade over v1.0.0, connectivity with both mixed client and Origin versions, and connectivity with both components on 1.0.1. Service checks passed after the Origin and QUIC upgrade. In a local HTTP/3 test, 12 v1.0.0 clients connected and 11 kept exchanging TCP data during two carrier changes on the other client. This was not a capacity benchmark.

## Earlier checks and limitations

[Caddy routing and HTTPS connectivity](ADMIN_SCREENS.md) were checked on v1.0.0.

- The operator confirmed completion of the 72-hour REG.RU trial. One Origin returned HTTP 200 after scheduled rotations on 21 and 22 December 2026. This result is specific to that installation.
- Android force-stop exposed direct DNS traffic. Physical network coverage and migration checks were partial. Repeat Samsung sleep and wake on Wi-Fi and mobile data after the QUIC recovery changes.
- Before publishing, verify clean installation, data-preserving upgrade, live quota enforcement, backup recovery and the APK signer. Model verification cannot substitute for device tests.
