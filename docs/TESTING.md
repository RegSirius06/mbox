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

The maintainer reported 429 Python tests passing at `17ce12c`; a new run must be recorded separately. Verify signed APK, in-place upgrade, explicit exit, subscription v2, old OPEN rejection and real QUIC/HTTPS/AUTO. Test network changes, 15 unsuccessful cycles followed by continued recovery, expiry recovery, manual UDP modes, sleep and power. A passing unit suite does not prove physical leak safety. Use [physical test plan](ANDROID_FAIL_CLOSED_TEST_PLAN.md) and controlled staging for install/rollback and FastCGI resource measurements. See [status](BETA51_STATUS.md).
