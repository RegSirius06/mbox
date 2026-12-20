# MBox 1.0.0-rc.3 · release checklist

[Русский](RELEASE_CHECKLIST.ru.md) · [Status](docs/STATUS.md)

- [ ] For shared Caddy check `--shared`, the site and subscriptions on 443, the separate listener and rollback. Test actual sessions for other applications.
- [ ] Record the exact source SHA. Check clean tree, release identity, secret scans, links and formatting.
- [ ] Obtain green CI for that revision including Go, race, fuzz, native QUIC, AF_UNIX gateways, Python, Android and long transport. Review Lint findings.
- [ ] Repeat Lean in the dedicated Ubuntu lab, retain axiom reports and run the Go trace comparison. Obtain independent review before making any external audit claim.
- [ ] Sign the APK with the original certificate. Check pin, ARM64, package, versionCode 17, embedded SHA, APK contents and SHA-256. Upgrade RC2 preserving profiles and Keystore. Verify download with VPN on and off and denial under Lockdown.
- [ ] Disclose DNS exposure on force-stop and partial network coverage (#65, #66). Check Samsung sleep separately.
- [ ] Verify traffic totals, filters, clear, both private exports and CPU, latency, memory and battery against RC2.
- [ ] Build matched Origin, QUIC and relay. Disclose the limits of migration testing (#67). Back up before any upgrade.
- [ ] Verify rotation status and dry run in the panel. Check issuance, refresh, quotas and recovery with a separate v2 test subscription. Disclose the ongoing rotation trial in the RC3 notes.
- [ ] Check bilingual notes and replace all pending fields. Attach only verified files and checksums, recording their source revision. Publish v1.0.0-rc.3 as a prerelease only after acceptance. Never overwrite published assets.

## After RC3 publication, before the stable release

- [ ] Complete at least 72 hours on REG.RU with independent QUIC and real HTTPS recovery checks.
