# Testing — 1.0.0-beta.5.1
[Русский](ru/TESTING.md) · [Checklist](../RELEASE_CHECKLIST.md)

Run from repository root and record the exact commit:

```bash
git diff --check
python3 tools/check-release-docs.py
python3 tools/check-source-layout.py
bash tools/secret-scan.sh
python3 -m pytest -q tests
GO111MODULE=off go test -race ./common/dgram ./common/noise ./client ./server ./relay
GO111MODULE=off go vet ./common/dgram ./common/noise ./client ./server ./relay
(cd native-quic && go vet ./... && go test -race -count=1 ./...)
```

Maintainer smoke tests on 1 December 2026 confirmed beta.5 ↔ beta.5.1 client/Origin interoperability in both directions, in-place APK installation, real Telegram UDP/DATAGRAM, HTTPS YouTube, panel edits and subscription emoji without duplicate profiles. Patch 08 (`8114852`, 445 Python tests reported passing) recovered after a network change via HTTPS in about 0.90 s and returned to verified QUIC in another 0.36 s; the exported log covers only 48 seconds of that build. These are short maintainer tests, not a comprehensive transport/device matrix. Record every subsequent run separately. Verify signed APK, in-place upgrade, explicit exit, subscription v2, old OPEN rejection and real QUIC/HTTPS/AUTO. Test network changes, 15 unsuccessful cycles followed by continued recovery, expiry recovery, manual UDP modes, sleep and power. A passing unit suite does not prove physical leak safety. Use [physical test plan](ANDROID_FAIL_CLOSED_TEST_PLAN.md) and controlled staging for install/rollback and FastCGI resource measurements. See [status](BETA51_STATUS.md).
