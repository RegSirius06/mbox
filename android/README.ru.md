# MBox Android — 1.0.0-beta.5.2

<!-- MBOX-BETA52-DOCS -->
> **1.0.0-beta.5.2 — кандидат prerelease.** Android versionCode 14; для публикации необходимы итоговый подписанный APK и приёмка. [Статус и условия выпуска](../docs/ru/BETA52_STATUS.md).

В Android AUTO предпочитает MBD3/APTCP, MBD2 совместимый резерв. Транспорт AUTO независим; MBD3 сохраняет логические TCP/UDP-ассоциации при обычной замене carrier.

[English](README.md) · [Руководство](../docs/ru/GETTING_STARTED.md)

Android 10+ (API 29), ARM64, `io.mbox.android`, versionCode 14. QUIC и HTTPS, ручные режимы/AUTO, QUIC DATAGRAM для UDP по требованию, RU/EN, локальные прямые профили и подписки. См. [архитектуру](../docs/ru/ARCHITECTURE.md).

Из корня репозитория запустите `python3 -m pytest -q tests` и `GO111MODULE=on go test ./client ./server ./relay`. Нужны Java 17 и настроенные Android SDK/NDK. Для подписи используйте прежний ключ: задайте `MBOX_RELEASE_KEYSTORE`, `MBOX_RELEASE_KEY_ALIAS`, `MBOX_RELEASE_SIGNER_SHA256` и выполните `bash tools/build-release-apk.sh`. Обычная сборка Gradle не является подписанным релизом. См. [чек-лист](../RELEASE_CHECKLIST.ru.md). Не публикуйте debug/lab и ключи подписи.
