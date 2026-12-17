"""Production beta.5 must retain real package/signature and Lab recovery."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
S = (ROOT/'android/app/src/main/java/io/mbox/android/MBoxVpnService.java').read_text()
U = (ROOT/'android/app/src/main/java/io/mbox/android/MainActivity.java').read_text()
G = (ROOT/'android/app/build.gradle').read_text()
BUILD = (ROOT/'tools/build-release-apk.sh').read_text()
GATE = (ROOT/'tools/check-production-apk.sh').read_text()


def test_beta5_release_identity_and_shared_feature_source():
    assert "applicationId 'io.mbox.android'" in G
    assert "applicationIdSuffix '.lab'" in G
    assert (ROOT/'VERSION').read_text().strip() == '1.0.0-rc.3'
    assert 'versionCode 17' in G and "versionName '1.0.0-rc.3'" in G
    assert 'VERSION="$(cat "$ROOT/VERSION")"' in BUILD
    assert "versionCode='17' versionName='1.0.0-rc.3'" in GATE


def test_release_has_15_minute_recovery_not_lab_only():
    assert 'LAB_DEFAULT_GRACE_MINUTES = 15' in S
    assert 'if (labDeadlineExceeded()) {' not in S
    assert 'int failedCycles = recoveryBudget.recordFailedCycle();' in S
    assert 'if (isScreenAsleep()) {' in S
    assert 'if (!labWarningSent) {' in S
    assert 'if (isLab() && isScreenAsleep())' not in S
    assert 'if (!isLab() || labDeadlineExceeded())' not in S
    assert 'MBox: no connection' in S
    diagnostics = (ROOT / 'android/app/src/main/java/io/mbox/android/NotificationSettings.java').read_text()
    assert 'Recovery grace' in diagnostics and 'showRecoveryGraceDialog' in diagnostics
    assert 'DiagnosticsPage' not in U and 'NotificationSettings.show(this)' in U


def test_release_signing_fail_closed():
    wrapper = (ROOT/'tools/build-beta5-production-apk.sh').read_text()
    assert 'MBOX_RELEASE_KEYSTORE:?' in wrapper
    assert 'MBOX_RELEASE_SIGNER_SHA256:?' in wrapper
    assert 'build-release-apk.sh' in wrapper
    assert 'check-production-apk.sh' in BUILD
    assert 'Signer #1 certificate SHA-256 digest' in GATE
