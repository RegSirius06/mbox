# MBox Android — документация исходников RC2
<!-- Document lineage: this RC2 page supersedes the corresponding 1.0.0-rc.2 candidate documentation. -->

[English](README.md) · [Руководство пользователя](../docs/ru/GETTING_STARTED.md) · [Архитектура](../docs/ru/ARCHITECTURE.md) · [Сборка и выпуск](../docs/ru/ANDROID_RELEASE_ENGINEERING.md)


Android — интегрированный пользовательский VPN-клиент в этом дереве исходников. Текущий путь использует только MBD3/APTCP. AUTO выбирает между защищёнными carrier QUIC/HTTPS и использует единый supervisor восстановления. UDP приложений может идти по аутентифицированному QUIC DATAGRAM по требованию или через разрешённый надёжный stream fallback.

## Платформа и пакет

- Android 10+; ARM64 (`arm64-v8a`).
- Application ID: `io.mbox.android`.
- Идентичность продукта: MBox `v1.0.0-rc.2`. Android `versionCode 16` — монотонный счётчик пакета, а не версия продукта.
- Перед распространением проверьте подписанный APK, package identity, встроенную версию, исходную ревизию и SHA-256.

## Поведение RC2

Android service управляет VpnService/TUN, HEV и локальным Go core. Он проверяет аутентифицированный путь MBD3 до отображения connected-состояния. Ручное и автоматическое восстановление используют один путь активации; Active-политика может подготовить один спящий альтернативный carrier. Passive-политика избегает периодического liveness-обслуживания в простое. Ни один режим не гарантирует фоновое выполнение или отсутствие пауз.

Профили и HTTPS-подписки управляются в приложении. Локальный Event Log экспортирует сам пользователь; автоматическая отправка необработанных журналов не предусмотрена. Перед передачей экспортированной диагностики просмотрите и очистите её.

## Проверки разработки

CI репозитория запускает Python, Go/race, native QUIC и Android build checks. Используйте [Тестирование](../docs/ru/TESTING.md) и [приёмку RC2](../docs/ru/STATUS.md) для просмотра зафиксированных свидетельств и непроверенных областей. Для Android-сборки нужны Java 17 и настроенные Android SDK/NDK. Production signing material должен храниться вне Git.
