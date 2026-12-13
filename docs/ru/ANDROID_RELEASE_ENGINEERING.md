# Сборка и выпуск Android — MBox 1.0.0-rc.2
<!-- Document lineage: this RC2 page supersedes the corresponding 1.0.0-rc.2 candidate documentation. -->

[English](../ANDROID_RELEASE_ENGINEERING.md) · [Android README](../../android/README.ru.md) · [Чек-лист RC2](../../RELEASE_CHECKLIST.ru.md)


## Идентичность приложения RC2

- Application ID: `io.mbox.android`.
- Минимальная поддерживаемая версия Android: Android 10+.
- ABI: ARM64 (`arm64-v8a`).
- Идентичность выпуска продукта: `1.0.0-rc.2`.
- Production signer и pin его сертификата должны оставаться прежними, если отдельно не утверждён проверенный план ротации ключа.

Эта страница описывает требования к сборке и проверке Android-артефактов RC2. Она не заменяет сборку из точной ревизии выпуска и проверку APK.

## Обязательные условия сборки RC2

До создания распространяемого APK RC2 отдельное изменение исходников должно синхронизировать:
- корневой `VERSION`;
- Android Gradle `versionName` и осознанно выбранный `versionCode`;
- строки версии CLI и установщика;
- APK build и production-check scripts;
- имена updater/release assets и все отображаемые строки версии;
- метку браузерного Control Center, если она должна показывать идентичность выпуска.

Затем из точного проверенного release-коммита:
1. Собрать production и diagnostic варианты с прежним production signer.
2. Проверить package ID, versionName, versionCode, ABI, встроенный VCS revision и необходимые native libraries.
3. Сверить сертификат подписи с доверенным pin и вычислить SHA-256.
4. Проверить установку поверх предполагаемого предыдущего выпуска с сохранением данных приложения, профилей, подписок и Keystore.
5. Проверить updater с включённым и выключенным Android Lockdown.
6. Публиковать только точные проверенные файлы и контрольные суммы; никогда не переименовывать APK RC1.

Существующие команды и имена артефактов RC1 — исторические свидетельства. Не копируйте исторические строки версии в release body RC2. См. [состояние приёмки RC2](STATUS.md) и [чек-лист выпуска](../../RELEASE_CHECKLIST.ru.md).
