# MBox 1.0.0-beta.5.1 — чек-лист выпуска
[English](RELEASE_CHECKLIST.md) · [Примечания](RELEASE_NOTES.ru.md)

- [ ] Проверить итоговый коммит, CI, `VERSION`, Android `io.mbox.android`, versionCode 13, ARM64, Android 10+.
- [ ] Выполнить `git diff --check`, `bash tools/secret-scan.sh`, `python3 tools/check-release-docs.py`, `python3 tools/check-source-layout.py`, `python3 -m pytest -q tests`.
- [ ] Выполнить Go race/vet для common/dgram, common/noise, client, server, relay и отдельно native-quic; записать фактические результаты.
- [ ] Проверить двуязычные инструкции, миграцию и известные ограничения; закрывать только выполненные Issues. Milestone не обязан закрываться одновременно с публикацией.
- [ ] Собрать `bash tools/build-release-apk.sh` с исходным production signer; проверить `tools/check-production-apk.sh`, фактическую SHA-256 и установку поверх предыдущего APK.
- [ ] Проверить базовые QUIC/HTTPS/AUTO, обновлённые профили и явные выходы. Не считать физические проверки утечек, батареи и длительного сна пройденными без доказательств.
- [ ] Зафиксировать версию реально развёрнутых компонентов, резервные копии, известные HTTP 500 REG.RU и неактивную ротацию на полигоне.
- [ ] После проверки владельцем объединить ветку, проверить CI и создать новый тег `v1.0.0-beta.5.1` на итоговом SHA (не перезаписывать тег). Подготовить RU/EN release body, заполнить PENDING-поля по факту, прикрепить подписанный APK и checksum, отметить prerelease.
- [ ] Проверить stable/beta, повторный показ диалога, загрузку APK через VPN, отказ при неверной подписи и установку Android после публикации. Не публиковать ключи, токены или debug/lab APK.
