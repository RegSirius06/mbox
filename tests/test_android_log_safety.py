import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JAVA = ROOT / "android/app/src/main/java/io/mbox/android"


class LogSafetyTest(unittest.TestCase):
    def check_log(self, filename, marker, expected):
        source = (JAVA / filename).read_text()
        calls = re.findall(
            r'(?:android\.util\.)?Log\.w\([^;]*?;',
            source,
            re.DOTALL,
        )
        matches = [call for call in calls if marker in call]
        self.assertEqual(len(matches), 1)
        self.assertEqual(
            " ".join(matches[0].split()),
            " ".join(expected.split()),
        )

    def test_quic_bind(self):
        self.check_log(
            "QuicSocketProtector.java",
            "ANDROID_BIND code=FAIL",
            'android.util.Log.w("MBox", '
            '"QUIC_DIAG stage=ANDROID_BIND code=FAIL reason=" '
            '+ failure.getClass().getSimpleName());',
        )

    def test_hev_stop(self):
        self.check_log(
            "MBoxVpnService.java",
            "HEV stop failed",
            'Log.w(TAG, "HEV stop failed code=" '
            '+ error.getClass().getName());',
        )

    def test_tile_start(self):
        self.check_log(
            "MBoxTileService.java",
            "QS tile: direct VPN start unavailable",
            'Log.w(TAG, "QS tile: direct VPN start unavailable code=" '
            '+ denied.getClass().getName());',
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
