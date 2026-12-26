"""RC2 source contracts; hardware and timing acceptance remain separate."""
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
JAVA = ROOT / 'android/app/src/main/java/io/mbox/android'

def test_passive_uses_event_wake_without_periodic_timer():
    recovery = (ROOT / 'client/mbd3_recovery.go').read_text()
    assert 'if paths.activeMaintenance() {' in recovery
    assert 'case <-inner.healthWake:' in recovery
    # Once failure is confirmed, Passive and Active use the very same reconnect.
    assert 'code=PASSIVE_WAIT' not in recovery
    assert 'manualReconnect' not in recovery
    assert 'current = reconnectMBD3(' in recovery
    assert 'json.put("active",active)' in (JAVA / 'Mbd3Carriers.java').read_text()

def test_grouped_profile_selection_is_a_full_page_and_preserves_service_path():
    src = (JAVA / 'MainActivity.java').read_text()
    assert 'ExpandableListView' in src and 'expandGroup(selectedGroup)' in src
    assert 'list.setSelectedGroup(selectedGroup)' in src
    assert 'Page.PROFILE_PICKER' in src and 'showFullPage(root)' in src
    assert 'SubscriptionStore.subscriptionLabel(this, id, false)' in src
    assert 'selectSubscriptionProfile(id, selected)' in src
    assert 'MBoxVpnService.ACTION_SWITCH_SUBSCRIPTION' in src
    assert 'chooseProfiles(false, id);' in src
    assert 'if (groups.isEmpty()) { showImportDialog(); return; }' in src
    assert 'ProfileLatency.measure(this, groupIds.get(group)' in src
    assert 'profilePickerJob = job' in src and 'job.cancel()' in src
    assert 'currentPage != Page.PROFILE_PICKER || profilePickerList != list' in src
    assert 'dialog.dismiss(); selection.run()' not in src
    assert 'ProfileLatency.show(' not in src
    assert 'chooseProfiles(false); return;' in src


def test_profile_selection_marker_is_single_and_not_part_of_profile_names():
    flag = (JAVA / 'ProfileFlag.java').read_text()
    picker = (JAVA / 'ProfilePickerLabels.java').read_text()
    subscriptions = (JAVA / 'SubscriptionStore.java').read_text()
    activity = (JAVA / 'MainActivity.java').read_text()
    assert 'return name == null ? "" : name;' in flag
    assert 'static final String SELECTED = String.valueOf((char) 1);' in picker
    assert 'new SpannableString("● " + label.substring(SELECTED.length()))' in picker
    assert 'ForegroundColorSpan(context.getColor(R.color.mbox_accent))' in picker
    assert 'selectedMarker && id.equals(activeId(c)) ? ProfilePickerLabels.SELECTED : ""' in subscriptions
    assert 'ProfilePickerLabels.SELECTED : "") + ProfileFlag.label(name)' in subscriptions
    assert 'ProfilePickerLabels.SELECTED : "") + ProfileFlag.label(item.name)' in activity


def test_getting_started_has_exactly_five_numbered_steps_and_real_spotlights():
    src = (JAVA / 'MainActivity.java').read_text()
    assert 'guideStep = 0;' in src
    assert '1/5 · Welcome to MBox' in src
    assert '2/5 · Participation in testing' in src
    assert '3/5 · Connection maintenance' in src
    assert '4/5 · Home screen' in src
    assert src.count('5/5 · Profiles & settings') == 1
    assert src.count('4/5 · Home screen') == 1
    assert 'installGuideOverlay(focus, cardTitle, cardBody)' in src
    assert 'new GuideScrim(target)' in src and 'PorterDuff.Mode.CLEAR' in src
    for target in ('connectButton', 'homeChooseProfileTarget', 'homeProfilesTarget',
                   'homeSettingsTarget', 'profileSubscriptionsTarget',
                   'profileLocationTarget', 'profileClipboardTarget', 'profileAddTarget',
                   'settingsTransportTarget', 'settingsNotificationsTarget'):
        assert target in src
    assert 'settingsTransportTarget = addPageAction(content, UiLanguage.text(this, "Transport", "Транспорт")' in src
    for action in ('guideBack()', 'guideNext()', 'finishGuide()'):
        assert action in src
    assert 'showGuide()' in src
    assert 'Math.min(step+1,5)' not in src
    assert 'showGuide(5)' not in src


def test_stability_prompt_does_not_enable_mode_automatically():
    src = (JAVA / 'StabilitySettings.java').read_text()
    notify = src.split('static void notifyOffer',1)[1]
    assert '.setContentIntent(open)' in notify and '86_400_000L' not in notify
    assert '.putBoolean("active"' not in notify
    assert 'test' in notify
    assert not list((ROOT / 'android/app/src').rglob('DiagnosticsPage.java'))
    assert 'StabilitySettings.notifyOffer(a,true)' not in (JAVA / 'MainActivity.java').read_text()

def test_only_existing_preflight_for_path_measurement():
    src = (ROOT / 'client/mbd3_paths.go').read_text()
    probe = src.split('func (m *mbd3PathManager) measurePaths',1)[1].split('func (m *mbd3PathManager) probe(',1)[0]
    assert 'm.probe(' in probe and 'openTunnelHTTP' not in probe


def test_subscription_preflight_does_not_activate_profile_or_open_logical_tunnel():
    src = (JAVA / 'ProfileLatency.java').read_text()
    assert 'SubscriptionStore.probeEntries(c,id)' in src
    assert 'ProfileStore.writeProbeKeys(x,stdin)' in src
    assert 'MBOX_PROBE_ONLY' in src and 'MBOX_MBD3_CARRIERS' in src
    assert 'commitCandidate' not in src and 'selectEndpoint' not in src
    assert 'selectPreferredNetwork' in src and 'QuicLabTransport' in src and 'CronetBridge.start' in src
    main = (ROOT / 'client/main.go').read_text()
    probe = main.split('if os.Getenv("MBOX_PROBE_ONLY") == "1"',1)[1].split('t, err := newConfiguredTunnel()',1)[0]
    assert 'io.ReadFull(os.Stdin' in probe and 'manager.measurePaths' in probe
    assert 'listenLocalSOCKS' not in probe and 'openTunnel' not in probe
