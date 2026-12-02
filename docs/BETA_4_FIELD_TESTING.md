<!-- MBOX-BETA52-DOCS -->
> **Historical material, not 1.0.0-beta.5.2 deployment guidance.** Original text, version references, commands and test evidence are preserved. Any “current” statements below refer to the period described there. For 1.0.0-beta.5.2 use [status](BETA52_STATUS.md) and [documentation](README.md). The private APK still identifies as 1.0.0-beta.5.1.

# Beta 4 field testing

[Русский](ru/BETA_4_FIELD_TESTING.md) · [Network matrix](NETWORK_COMPATIBILITY.md)

Observed on the maintainer's **debug** Android client: native QUIC over Wi-Fi, HTTPS over restricted MTS/MegaFon, Auto/failover, Telegram and repeated reconnects. The **signed release** APK passed installation and version verification, but an independent complete release-transport matrix is pending. Tele2/T2 on another phone, physical leak capture and long soak are not yet verified.

Please report network, mode, phone/Android version, timing and sanitized log stages to [GitHub Issues](https://github.com/RegSirius06/mbox/issues). Never publish a complete `mbox://` profile, PSK, server secrets, or raw sensitive logs.
