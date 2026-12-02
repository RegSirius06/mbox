from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
JAVA = ROOT / 'android/app/src/main/java/io/mbox/android'


def test_parallel_preflight_late_preference_cancellation_and_notification(tmp_path):
    subprocess.run(['javac', '--release', '17', '-d', str(tmp_path),
                    str(JAVA/'TransportPolicy.java'), str(JAVA/'TransportRace.java'),
                    str(JAVA/'NotificationCoalescer.java'),
                    str(ROOT/'tests/Beta51TransportRaceHarness.java')], check=True, timeout=30)
    r = subprocess.run(['java', '-cp', str(tmp_path), 'io.mbox.android.Beta51TransportRaceHarness'],
                       check=True, capture_output=True, text=True, timeout=15)
    assert 'Beta51TransportRace OK' in r.stdout


def test_race_is_reachability_only_and_activation_remains_single():
    service = (JAVA/'MBoxVpnService.java').read_text()
    candidates = (JAVA/'TransportCandidates.java').read_text()
    cronet = (JAVA/'CronetBridge.java').read_text()
    race = (JAVA/'TransportRace.java').read_text()
    assert 'raceNext && requestedMode == TransportPolicy.Mode.AUTO && !isScreenAsleep()' in service
    assert 'raceGate.admit(attemptNetworkGeneration' in service
    assert 'underlyingChangeGeneration.get() == attemptNetworkGeneration' in service
    assert 'path = race.select(path);' in service
    assert service.count('Process process = startCoreTransport(path, mbd3Mode);') == 1
    assert service.index('path = race.select(path);') < service.index('Process process = startCoreTransport(path, mbd3Mode);')
    assert 'race.lateQuicReady() && process.isAlive()' in service
    assert 'transportPolicy.preferPreparedQuic(attemptNetworkGeneration)' in service
    assert 'QuicLabTransport.startProbe(context, network)' in candidates
    assert 'CronetBridge.probe(context, network)' in candidates
    assert 'new BridgeRequest("HEAD", "/",' in cronet
    assert 'engine.bindToNetwork(network.getNetworkHandle())' in cronet
    assert 'if (!result.completed.get()) {' in cronet
    assert 'result.done.await(500, TimeUnit.MILLISECONDS)' in cronet
    assert 'new SynchronousQueue<>()' in race
    assert 'startCoreTransport' not in candidates + race


def test_final_notification_and_selected_marker_wiring():
    service = (JAVA/'MBoxVpnService.java').read_text()
    picker = (JAVA/'ProfilePickerLabels.java').read_text()
    ui = (JAVA/'MainActivity.java').read_text()
    assert 'notifications.submit(text)' in service
    assert 'if (!desiredRunning || stopping.get()) return;' in service.split('private void publishNotification', 1)[1]
    assert 'if (state == State.CONNECTED) text = "Connected via " + activeTransport' in service
    assert 'ForegroundColorSpan(context.getColor(R.color.mbox_accent))' in picker
    assert '0, 1, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE' in picker
    assert ui.count('ProfilePickerLabels.color(this,') == 2
