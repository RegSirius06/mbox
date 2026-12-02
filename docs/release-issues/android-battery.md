<!-- MBOX-BETA52-DOCS -->
> **Historical material, not 1.0.0-beta.5.2 deployment guidance.** Original text, version references, commands and test evidence are preserved. Any “current” statements below refer to the period described there. For 1.0.0-beta.5.2 use [status](../BETA52_STATUS.md) and [documentation](../README.md). The private APK still identifies as 1.0.0-beta.5.1.

# Android power/idle profiling for on-demand QUIC DATAGRAM and recovery

**Severity:** medium (P2), performance validation. **Component:** Android VpnService + native QUIC + Go core.

beta.4.4 removes persistent DATAGRAM PINGs and starts a lane on real UDP; it expires at idle (~30–33s in operator logs) and reattaches on demand with a new AEAD epoch. Android supervisor polling, screen wake checks, and foreground UI refresh were reduced. The maintainer observed acceptable battery life, but no controlled power benchmark exists.

**Acceptance plan:** compare beta.4.3/beta.4.4 on the same phone, screen off/on, Wi-Fi/mobile, UDP idle vs sustained video/voice, good/poor signal, airplane mode, Lockdown, two battery conditions where possible; measure Android Battery Historian/bugreport, wakelocks, network wakeups, radio activity, QUIC handshakes, CPU, reconnect failures and overnight battery delta. Preserve fail-closed and recovery. Avoid claims of negligible drain without measurements.
