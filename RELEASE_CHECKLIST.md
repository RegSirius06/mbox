# MBox 1.0.0-rc.3 · release checklist

[Русский](RELEASE_CHECKLIST.ru.md) · [Status](docs/STATUS.md)

- [ ] Record the exact source SHA. Check clean tree, release identity, secret scans, links and formatting.
- [ ] Obtain green CI for that revision including Go, race, fuzz, native QUIC, AF_UNIX gateways, Python, Android and long transport. Review Lint findings.
- [ ] Repeat Lean in the dedicated Ubuntu lab, retain axiom reports and run the Go trace comparison. Obtain independent review before making any external audit claim.
- [ ] Sign both APKs with the original certificate. Check pin, ARM64, package, versionCode 17, embedded SHA, APK contents and SHA-256. Upgrade RC2 preserving profiles and Keystore. Verify download with VPN on and off and denial under Lockdown.
- [ ] Revisit DNS/TCP cases 07, 09 and 11. Test IPv6, UDP/DATAGRAM, LTE, handover, process death, boot, permissions, both maintenance policies and Samsung sleep. Investigate every unexplained egress.
- [ ] Verify traffic totals, filters, clear, both private exports and CPU, latency, memory and battery against RC2.
- [ ] Build matched Origin, QUIC and relay. Test upgrade, mid-upgrade failure, restore, TLS, SOCKS5, ACL and subscriptions.
- [ ] Complete at least 72 hours on REG.RU with independent QUIC and real HTTPS recovery checks.
- [ ] Check bilingual notes and replace all pending fields. Attach only verified files and checksums, recording their source revision. Publish v1.0.0-rc.3 as a prerelease only after acceptance. Never overwrite published assets.
