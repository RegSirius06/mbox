"""Source-level regression: MBox foreground notifications use the app's own icon.

This does not replace physical testing of Android status bars or notification permission.
"""
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SERVICE = ROOT / 'android/app/src/main/java/io/mbox/android/MBoxVpnService.java'
ICON = ROOT / 'android/app/src/main/res/drawable/ic_mbox_tile.xml'


def test_vpn_notifications_use_mbox_monochrome_icon():
    text = SERVICE.read_text(encoding='utf-8')
    assert text.count('.setSmallIcon(R.drawable.ic_mbox_tile)') == 2
    assert 'stat_sys_download_done' not in text
    root = ET.parse(ICON).getroot()
    android = '{http://schemas.android.com/apk/res/android}'
    assert root.tag == 'vector'
    paths = list(root.findall('path'))
    assert paths and all(p.get(android + 'fillColor') == '#FFFFFFFF' for p in paths)
