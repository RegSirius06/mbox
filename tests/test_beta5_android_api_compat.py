"""Guard Android API 29 compatibility and removal of the obsolete Lab page."""
from pathlib import Path

JAVA = Path(__file__).resolve().parents[1] / "android/app/src/main/java/io/mbox/android"


def test_removed_transport_laboratory_has_no_dangling_navigation():
    source = (JAVA / "MainActivity.java").read_text()
    assert "Page.LAB" not in source
    assert "private void showLabTools()" not in source
    assert "private void navigateBack()" in source


def test_event_log_uses_android_api_compatible_files_methods():
    source = (JAVA / "MBoxEventLog.java").read_text()
    assert "Files.readString(" not in source
    assert "Files.writeString(" not in source
    assert "Files.readAllBytes(day.toPath())" in source
    assert "Files.write(day.toPath(), date.getBytes(StandardCharsets.UTF_8))" in source
    assert 'MAX_FILE = 512 * 1024' in source
