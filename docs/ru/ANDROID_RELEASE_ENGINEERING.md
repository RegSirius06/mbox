# Сборка и подпись Android — MBox 1.0.0-beta.5.2

<!-- MBOX-BETA52-DOCS -->
> **Подготовка 1.0.0-beta.5.2.** Целевая публичная версия: versionCode 14. Текущая частная сборка имеет идентификатор 1.0.0-beta.5.1 (versionCode 13); не публиковать её как 5.2. [Статус и условия выпуска](BETA52_STATUS.md).

Публичная цель — versionName 1.0.0-beta.5.2 / versionCode 14. Команды и имена ниже пока относятся к частной сборке 5.1; выполнить #59, обновить source/release gates, удалить активные samplers, затем собрать новый артефакт с исходной подписью и проверкой SHA-256. Не публиковать переименованный старый APK.

[English](../ANDROID_RELEASE_ENGINEERING.md) · [Чек-лист](../../RELEASE_CHECKLIST.ru.md)

**Параметры:** `io.mbox.android`, `versionName=1.0.0-beta.5.1`, `versionCode=13`, Android 10+ ARM64. APK содержит `lib/arm64-v8a/libmbox.so` и `libmboxquic.so`, без debug endpoint/сертификатов.

Из корня репозитория после финального коммита, с прежней production-подписью и проверенным SHA-256 сертификата:

```bash
bash tools/build-release-apk.sh
bash tools/check-production-apk.sh dist/release/MBox-1.0.0-beta.5.1-android-arm64.apk
(cd dist/release && sha256sum -c MBox-1.0.0-beta.5.1-android-arm64.apk.sha256)
```

Переменные подписи и требования к SDK описаны в [Android README](../../android/README.ru.md). Ключ хранится вне Git; пароль вводится локально. Скрипт не перезаписывает существующий APK. Сохраните предыдущую сборку, проверьте установку поверх и сохранность профилей/Keystore. Подставляйте фактические хеши в текст GitHub Release вне репозитория после сборки. Не публикуйте debug/lab APK.

[Историческое руководство beta.4.3](RELEASE_ENGINEERING_BETA43.md) сохранено для справки, не используйте его номера версий для текущего релиза.
