from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
JAVA = ROOT / 'android/app/src/main/java/io/mbox/android'


def test_parallel_preflight_late_preference_cancellation_and_notification(tmp_path):
    subprocess.run(['javac', '--release', '17', '-d', str(tmp_path),

                    str(JAVA/'NotificationCoalescer.java'),
                    str(ROOT/'tests/Beta51TransportRaceHarness.java')], check=True, timeout=30)
    r = subprocess.run(['java', '-cp', str(tmp_path), 'io.mbox.android.Beta51TransportRaceHarness'],
                       check=True, capture_output=True, text=True, timeout=15)
    assert 'Beta51TransportRace OK' in r.stdout


def test_race_is_authenticated_and_activation_remains_single():
    service = (JAVA/'MBoxVpnService.java').read_text()
    paths = (ROOT/'client/mbd3_paths.go').read_text()
    cronet = (JAVA/'CronetBridge.java').read_text()
    assert service.count('Process process = startCoreTransport();') == 1
    assert 'raceMBD3Candidates' in paths
    assert 'context.WithTimeout(ctx, 5*time.Second)' in paths
    assert 'defer cancel()' in paths
    assert 'engine.bindToNetwork(network.getNetworkHandle())' in cronet
    assert 'MBOX_MBD3_CARRIERS' in service


def test_final_notification_and_selected_marker_wiring():
    service = (JAVA/'MBoxVpnService.java').read_text()
    picker = (JAVA/'ProfilePickerLabels.java').read_text()
    ui = (JAVA/'MainActivity.java').read_text()
    assert 'notifications.submit(newState == State.CONNECTED)' in service
    assert service.count('markConnected();') == 2
    assert 'VpnNotification.displayed(this, NOTIFICATION_ID, text)' in service
    assert 'manager.getActiveNotifications()' in (JAVA/'VpnNotification.java').read_text()
    assert 'boolean connected = vpnState == MBoxVpnService.State.CONNECTED' in ui
    assert 'eyebrow.setText(connected ? ui("PRIVATE CONNECTION")' in ui
    assert 'if (!desiredRunning || stopping.get() || instance != this) return null;' in service
    assert 'if (state == State.CONNECTED) return "Connected via " + activeTransport' in service
    assert 'ForegroundColorSpan(context.getColor(R.color.mbox_accent))' in picker
    assert '0, 1, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE' in picker
    assert ui.count('ProfilePickerLabels.color(') == 1
    assert 'ExpandableListView' in ui
