from pathlib import Path
ANDROID = Path(__file__).resolve().parents[1] / 'android/app/src/main/java/io/mbox/android'
MAIN=(ANDROID/'MainActivity.java').read_text()
DIRECT=(ANDROID/'DirectProfiles.java').read_text()

def test_direct_store_does_not_activate():
    method = DIRECT.split('static synchronized String store(Context c, String raw) throws Exception {')[1].split('static synchronized List<Entry> list',1)[0]
    assert 'CredentialVault.encryptToFile' in method
    assert 'return id;' in method
    assert '.putString("active", id)' not in method
    save = DIRECT.split('static synchronized void save(Context c, String raw) throws Exception {')[1].split('static synchronized String store(',1)[0]
    assert 'String id = store(c, raw);' in save
    assert '.putString("active", id)' in save

def test_active_import_stages_without_overwriting_live_credentials():
    assert 'DirectProfiles.store(this, value);' in MAIN
    segment = MAIN.split('private void importLink(String value) {',1)[1].split('if (MBoxVpnService.getState() != MBoxVpnService.State.STOPPED) {',1)[1].split('} else {',1)[0]
    assert 'ProfileStore.commitCandidate' not in segment
    assert 'SubscriptionStore.saveDirect' not in segment
    assert 'PROFILE_SAVED_INACTIVE' in segment

def test_lab_document_picker_does_not_require_disconnect():
    method = MAIN.split('private void pickLabProfileFile() {',1)[1].split('private void importLink(',1)[0]
    assert 'vpnStopped()' not in method
    result = MAIN.split('if (request == LAB_PROFILE_FILE_REQUEST) {',1)[1].split('if (request == VPN_REQUEST',1)[0]
    assert 'vpnStopped()' not in result
    assert 'MAX_LAB_PROFILE_FILE' in result
    assert 'raw.startsWith("mbox://")' in result

def test_import_does_not_log_link_or_secret():
    segment = MAIN.split('private void importLink(',1)[1].split('private void showImportError(',1)[0]
    assert 'MBoxEventLog.event(this, "PROFILE_SAVED_INACTIVE")' in segment
    assert 'MBoxEventLog.event(this, value)' not in segment
