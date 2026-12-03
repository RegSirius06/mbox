# MBox Android — 1.0.0-rc.1

<!-- MBOX-RC1-DOCS -->
> **1.0.0-rc.1 — подготовка релиз-кандидата (не опубликован).** Android versionCode 15; для публикации необходимы итоговый подписанный APK и приёмка. [Статус и условия выпуска](../docs/ru/STATUS.md).

Android использует только MBD3/APTCP. AUTO транспорта сохраняет выбор QUIC/HTTPS и восстановление логической сессии.

[English](README.md) · [Руководство](../docs/ru/GETTING_STARTED.md)

Android 10+ (API 29), ARM64, `io.mbox.android`, versionCode 15. QUIC и HTTPS, ручные режимы/AUTO, QUIC DATAGRAM для UDP по требованию, RU/EN, локальные прямые профили и подписки. См. [архитектуру](../docs/ru/ARCHITECTURE.md).

Из корня репозитория запустите `python3 -m pytest -q tests` и `GO111MODULE=on go test ./client ./server ./relay`. Нужны Java 17 и настроенные Android SDK/NDK. Для подписи используйте прежний ключ: задайте `MBOX_RELEASE_KEYSTORE`, `MBOX_RELEASE_KEY_ALIAS`, `MBOX_RELEASE_SIGNER_SHA256` и выполните `bash tools/build-release-apk.sh`. Обычная сборка Gradle не является подписанным релизом. См. [чек-лист](../RELEASE_CHECKLIST.ru.md). Не публикуйте debug/lab и ключи подписи.
