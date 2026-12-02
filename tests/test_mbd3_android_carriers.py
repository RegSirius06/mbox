from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
JAVA=ROOT/'android/app/src/main/java/io/mbox/android'
def test_mbd3_separate_gateway_lifecycle():
    s=(JAVA/'MBoxVpnService.java').read_text()
    assert 'else if (mbd3Carriers == null) restartCoreForNetworkChange();' in s
    assert 'MBOX_MBD3_CARRIERS' in s
    assert 'else try (QuicFailback failback' in s
    assert 'if (network == null) { carriers.close(); process.destroy(); break; }' in s
    assert 'code=PATH_VERIFIED path=' in s and 'carriers.verified(' in s
    c=(JAVA/'Mbd3Carriers.java').read_text()
    assert 'StandardCopyOption.ATOMIC_MOVE' in c
    assert 'new QuicLabTransport' in c and 'CronetBridge.start' in c
