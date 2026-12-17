"""Check runtime translation using a minimal Context stub, plus UI wiring.

The Android APK and device are covered separately by release acceptance.
"""
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
JAVA = ROOT / 'android/app/src/main/java/io/mbox/android'
DIAG = ROOT / 'android/app/src/diagnostics/java/io/mbox/android/SupportDetails.java'


def test_literal_ui_keys_have_translations():
    language = (JAVA / 'UiLanguage.java').read_text()
    keys = set(re.findall(r'\{\s*"((?:\\.|[^"\\])*)"\s*,', language))
    for file in (JAVA / 'MainActivity.java', JAVA / 'TrafficPage.java', JAVA / 'NotificationSettings.java', DIAG):
        src = file.read_text()
        used = set(re.findall(r'\bui\("((?:\\.|[^"\\])*)"\)', src))
        used.update(re.findall(r'(?:addPageAction\(content,|openPage\()\s*"([^"\n]*)"\s*,', src))
        used.update(re.findall(r'(?:addPageAction\(content,|openPage\()\s*"[^"\n]*"\s*,\s*"([^"\n]*)"', src))
        # Literal URL examples are not natural-language UI labels.
        assert used - keys <= {'mbox://…', 'https://your-server.example/api/v2/…'}, (file.name, used - keys)


def test_dynamic_ui_and_notification_use_translation():
    activity = (JAVA / 'MainActivity.java').read_text()
    refresh = activity.split('void refreshUi() {', 1)[1]
    assert 'disconnectButton.setText(ui(vpnState' in refresh
    assert 'ui("Starting…")' in refresh and 'ui("Disconnecting…")' in refresh
    assert 'status.setText(UiLanguage.message(this, uiMessage))' in refresh
    assert 'UiLanguage.message(this, MBoxVpnService.getConnectionPhase())' in refresh
    assert 'UiLanguage.message(this, MBoxVpnService.getLastError())' in refresh
    builder = (JAVA / 'VpnNotification.java').read_text()
    service = (JAVA / 'MBoxVpnService.java').read_text()
    assert '.setContentText(UiLanguage.message(context, text))' in builder
    assert 'TextUtils.equals(UiLanguage.message(this, text),' in service
    assert 'MBoxVpnService.pathRtt()' in DIAG.read_text()


def test_real_language_dictionary_in_jvm(tmp_path):
    context = tmp_path / 'Context.java'
    context.write_text('''package android.content;
import java.util.Locale;
public class Context {
    public static final int MODE_PRIVATE=0;
    public String language="system";
    public Locale locale=Locale.ENGLISH;
    public Prefs getSharedPreferences(String name,int mode){return new Prefs();}
    public Resources getResources(){return new Resources();}
    public class Prefs {
        public String getString(String key,String fallback){return language;}
        public Prefs edit(){return this;}
        public Prefs putString(String key,String value){language=value;return this;}
        public boolean commit(){return true;}
    }
    public class Resources {
        public Config getConfiguration(){return new Config();}
    }
    public class Config {
        public java.util.List<Locale> getLocales(){return java.util.List.of(locale);}
    }
}''')
    harness = tmp_path / 'LocalizationHarness.java'
    harness.write_text('''package io.mbox.android;
import android.content.Context;
import java.util.Locale;
public class LocalizationHarness {
    static void eq(String want,String actual){
        if(!want.equals(actual))throw new AssertionError(want+" != "+actual);
    }
    public static void main(String[] args){
        Context c=new Context();
        String[] keys={"Connect","Disconnect","Stop connection","Starting…","Connecting…","Disconnecting…","Retry","Switching VPN profile…"};
        String[] ru={"Подключиться","Отключиться","Остановить подключение","Запуск…","Подключение…","Отключение…","Повторить","Переключение профиля VPN…"};
        for(int i=0;i<keys.length;i++)eq(keys[i],UiLanguage.text(c,keys[i]));
        UiLanguage.set(c,"ru");
        for(int i=0;i<keys.length;i++)eq(ru[i],UiLanguage.text(c,keys[i]));
        eq("Подключено через QUIC: Ready",UiLanguage.message(c,"Connected via QUIC: Ready"));
        eq("Повторная попытка через 1.5 с…",UiLanguage.message(c,"Retry after 1.5 s…"));
        eq("Ожидание трафика или пробуждения…",UiLanguage.message(c,"Waiting for traffic or wake…"));
        eq("Технический код XYZ",UiLanguage.message(c,"Технический код XYZ"));
        eq("Сборка ядра: abc123\\nПотоки TCP / UDP: 1 / 2",UiLanguage.coreStatistics(c,"Core build: abc123\\nTCP streams / UDP flows: 1 / 2"));
        UiLanguage.set(c,"en");
        eq("Disconnect",UiLanguage.text(c,"Disconnect"));
        eq("Invalid PSK",UiLanguage.message(c,"Некорректный PSK"));
        eq("Connected via QUIC: Ready",UiLanguage.message(c,"Connected via QUIC: Ready"));
        c.locale=Locale.forLanguageTag("ru");
        UiLanguage.set(c,"system");
        eq("Отключиться",UiLanguage.text(c,"Disconnect"));
    }
}''')
    subprocess.run(['javac', '--release', '17', '-encoding', 'UTF-8', '-d', str(tmp_path),
                    str(context), str(JAVA / 'UiLanguage.java'), str(harness)], check=True, timeout=30)
    subprocess.run(['java', '-cp', str(tmp_path), 'io.mbox.android.LocalizationHarness'], check=True, timeout=10)


def test_diagnostic_only_translation_does_not_enter_production():
    marker = 'VPN notification posted='
    assert marker in DIAG.read_text()
    shared = ROOT / 'android/app/src/main/java'
    disabled = ROOT / 'android/app/src/noDiagnostics/java'
    for root in (shared, disabled):
        for file in root.rglob('*.java'):
            assert marker not in file.read_text(), file
