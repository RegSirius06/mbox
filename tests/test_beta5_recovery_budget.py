"""Compile/run the same Java budget used by Android without an Android SDK."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
JAVA = ROOT / "android/app/src/main/java/io/mbox/android"


def test_recovery_budget_host_jdk():
    with tempfile.TemporaryDirectory() as temp:
        subprocess.run(
            ["javac", "-d", temp, str(JAVA / "RecoveryBudget.java"),
             str(ROOT / "tests/RecoveryBudgetHarness.java")],
            check=True, timeout=30,
        )
        out = subprocess.check_output(
            ["java", "-cp", temp, "io.mbox.android.RecoveryBudgetHarness"],
            text=True, timeout=30,
        )
        assert "RecoveryBudget OK" in out
