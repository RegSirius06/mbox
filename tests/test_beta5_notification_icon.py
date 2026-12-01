"""Source-level regression: MBox foreground notifications use the app's own icon.

This does not replace physical testing of Android status bars or notification permission.
"""
from pathlib import Path
import xml.etree.ElementTree as ET
import re

ROOT = Path(__file__).resolve().parents[1]
SERVICE = ROOT / 'android/app/src/main/java/io/mbox/android/MBoxVpnService.java'
ICON = ROOT / 'android/app/src/main/res/drawable/ic_mbox_tile.xml'


def test_vpn_notifications_use_mbox_monochrome_icon():
    text = SERVICE.read_text(encoding='utf-8')
    # Every current and future notification must use the monochrome MBox icon.
    builder = SERVICE.with_name('VpnNotification.java').read_text(encoding='utf-8')
    icons = re.findall(r'\.setSmallIcon\(\s*([^)]*)\)', text + builder)
    assert len(icons) >= 2  # shared foreground/status builder and recovery warning
    assert text.count('buildVpnNotification(text)') == 2
    assert all(icon.strip() == 'R.drawable.ic_mbox_tile' for icon in icons)
    assert '"mbox-recovery"' in text
    assert 'stat_sys_download_done' not in text
    root = ET.parse(ICON).getroot()
    android = '{http://schemas.android.com/apk/res/android}'
    assert root.tag == 'vector'
    paths = list(root.findall('path'))
    assert paths and all(p.get(android + 'fillColor') == '#FFFFFFFF' for p in paths)
