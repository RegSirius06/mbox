from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'android/app/src'
JAVA = 'java/io/mbox/android'


def test_event_export_shared_by_both_variants():
    main = (SRC / 'main' / JAVA / 'MainActivity.java').read_text()
    settings = main.split('private void showSettingsHome()', 1)[1].split('private void showAdvancedSettings()', 1)[0]
    assert 'this::showAdvancedSettings' in settings
    assert 'UpdatePanel.addBetaToggle(this, content)' in settings
    advanced = main.split('private void showAdvancedSettings()', 1)[1].split('void exportEventLogs()', 1)[0]
    assert 'Page.ADVANCED' in advanced
    assert 'this::exportEventLogs' in advanced
    assert 'DiagnosticsPage.ENABLED' not in advanced
    assert 'MBoxEventLog.clear' in advanced and 'setPositiveButton' in advanced
    assert 'content.addView(instructions)' in advanced
    assert 'UpdatePanel.addBetaToggle' not in advanced
    assert main.count('UpdatePanel.addBetaToggle(this, content)') == 1
    picker = main.split('void exportEventLogs()', 1)[1].split('private void eventExportMessage(', 1)[0]
    assert 'Intent.ACTION_CREATE_DOCUMENT' in picker
    assert 'Intent.CATEGORY_OPENABLE' in picker
    assert 'document.setType("text/plain")' in picker
    assert 'startActivityForResult(document, EVENT_LOG_EXPORT_REQUEST)' in picker
    assert 'DiagnosticsPage.ENABLED' not in picker
    result = main.split('protected void onActivityResult(', 1)[1].split('if (request == LAB_PROFILE_FILE_REQUEST)', 1)[0]
    assert 'if (request == EVENT_LOG_EXPORT_REQUEST)' in result
    assert 'result == RESULT_OK && data != null && data.getData() != null' in result
    assert 'MBoxEventLog.export(this, data.getData(), handler,' in result
    assert 'DiagnosticsPage.ENABLED' not in result
    assert 'eventExportMessage("Event log exported")' in result
    assert 'eventExportMessage("Event log export failed")' in result
    assert 'currentPage == Page.ADVANCED' in main
    diag = (SRC / 'diagnostics' / JAVA / 'SupportDetails.java').read_text()
    assert 'exportEventLogs' not in diag
    assert 'UpdatePanel.addBetaToggle' not in diag
    assert 'Intent.ACTION_CREATE_DOCUMENT' not in diag
    assert 'return "";' in (SRC / 'noDiagnostics' / JAVA / 'SupportDetails.java').read_text()


def test_event_export_localization():
    lang = (SRC / 'main' / JAVA / 'UiLanguage.java').read_text()
    for label in ('Bug reporting', 'Report a problem and attach an event log', 'Export event logs',
                  'Save a local event journal for support', 'Document picker unavailable',
                  'Event log exported', 'Event log export failed'):
        assert '{"' + label + '", "' in lang
    main = (SRC / 'main' / JAVA / 'MainActivity.java').read_text()
    assert 'GitHub issue' in main and 'Telegram topic' in main
    assert 'GitHub Issues' in main and 'соответствующей теме Telegram' in main


def test_prerelease_switch_localization_and_existing_preference():
    panel = (SRC / 'main' / JAVA / 'UpdatePanel.java').read_text()
    assert '"Include prereleases", "Получать предварительные версии"' in panel
    assert '"Participation in testing", "Участие в тестировании"' in panel
    assert 'Alpha, Beta and RC may contain bugs' in panel
    assert 'Alpha, Beta и RC могут содержать ошибки' in panel
    assert 'if (!ReleaseUpdates.production(a)) return;' in panel
    assert 'toggle.setChecked(ReleaseUpdates.beta(a))' in panel
    assert 'ReleaseUpdates.setBeta(a, checked)' in panel
