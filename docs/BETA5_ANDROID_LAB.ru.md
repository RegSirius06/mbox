<!-- MBOX-BETA52-DOCS -->
> **Исторический материал, не инструкция для 1.0.0-beta.5.2.** Сохранён исходный текст, включая прежние версии, команды и результаты тестов. Даже если ниже написано «актуальный», это относится к описанной там версии. Для текущей подготовки 1.0.0-beta.5.2 используйте [статус](ru/BETA52_STATUS.md) и [указатель документации](ru/README.md). Частный APK пока 1.0.0-beta.5.1.

# MBox Lab (beta.5 development): отдельный Android APK

Lab отличается **applicationId `io.mbox.android.lab`**, подпись debug-ключом и отдельным хранилищем. Production-приложение `io.mbox.android` сохраняется. Две VPN-службы могут быть установлены на одном устройстве, но **Android разрешает активным только один VPN**. Перед переключением остановить текущую VPN и настроить Always-on/Lockdown заново при необходимости.

Это **тестовая сборка текущего кода**, а не завершённый beta.5 release. Build variant `lab` (на основе debug) не изменяет обычные `debug` / `release` и подписанный production APK. Для тестового телефона нужен Android 10+, arm64, JDK 17+, Android SDK, Gradle wrapper, Go 1.26+.

## Сборка на Arch

```sh
cd ~/src/mbox-main
export JAVA_HOME=/usr/lib/jvm/java-17-openjdk
export PATH="$JAVA_HOME/bin:$PATH"
bash android/tools/build-lab-apk.sh
adb install -r android/app/build/outputs/apk/lab/app-lab.apk
adb shell pm path io.mbox.android.lab
adb shell pm path io.mbox.android
```

Проверь, что первое возвращает путь, а второе по-прежнему присутствует; если production установлен — не удалять его. **Не использовать `adb install -r android/app/build/outputs/apk/debug/app-debug.apk`**: у обычного debug старый `applicationId`.

## Импорт профиля

Lab не содержит PSK, HMAC, ключей или ссылок подписки. Используем файл, полученный от **тестового** Origin:

```sh
adb push ~/Downloads/mbox-beta5-lab.mbox /sdcard/Download/mbox-beta5-lab.mbox
```

На Android: **MBox Lab → Settings → Import .mbox file (Lab)** → Downloads → `mbox-beta5-lab.mbox`. Убедись, что `QUIC` соответствует `https://YOUR_LAB_IP:19443`, и сверь fingerprint серверного ключа с доверенным источником перед подтверждением. Профиль импортируется через существующий подтверждающий диалог с зашифрованным хранилищем приложения, отдельно от production. После импорта удалите временную открытую копию:

```sh
adb shell rm /sdcard/Download/mbox-beta5-lab.mbox
```

Сначала выбрать **QUIC-only** в транспортных настройках MBox Lab; тестовый HTTPS `19444` не существует. `AUTO` и HTTPS оцениваем после отдельного развёртывания frontend.

## Smoke test

1. Отключить production VPN (в том числе Always-on/Lockdown, если мешает смене VPN).
2. В Lab импортировать профиль, вручную выбрать QUIC; подключиться, проверить `CONNECTED via QUIC` и реальный TCP-трафик.
3. На VPS смотреть только логи тестовых служб: `journalctl -fu mbox-lab.service -u mbox-lab-quic.service`.
4. Проверить сайт, Telegram, YouTube, UDP в diagnostic mode, переход Wi-Fi ↔ LTE, выключение экрана/сон; фиксировать реальные результаты, не считать наличие `CONNECTED` достаточным тестом.
5. Повторно запустить production APK и проверить прежний профиль. Не удалять и не менять `/etc/mbox` / `/var/lib/mbox`.

Серверный `QUIC --probe` подтверждает TLS/HTTP3, **не** Noise/UDP/TUN. Встроенный update-check для Lab выключен, чтобы beta.4.4 релизы не мешали тестам.

## Git и отчёт

Коммитить только код и инструкции; не добавлять `.mbox` файлы, APK, `*.key`, local.properties, passwords, private URLs. Milestone beta.5 остаётся открытым до функциональной приёмки; #12 — включая rollback, #19 — включая физическую проверку Android notification.
