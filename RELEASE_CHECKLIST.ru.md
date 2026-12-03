# MBox 1.0.0-rc.1 — чек-лист выпуска

[English](RELEASE_CHECKLIST.md) · [Статус](docs/ru/STATUS.md)

- [ ] Проверить итоговый коммит: `git diff --check`, `bash tools/secret-scan.sh`, `python3 tools/check-release-docs.py`, `python3 tools/check-source-layout.py`, `python3 -m pytest -q tests`, Go vet/race/E2E, native-quic и CI.
- [ ] Миграция MBD3-only: [план](docs/ru/RC1_MBD3_ONLY.md), установка/upgrade/rollback, профили/ключи/SQLite, egress, отказ MBD2 OPEN. Production не менять до миграции всех клиентов.
- [ ] Физическая приёмка Android и [updater](docs/ru/RC1_UPDATER.md), Lockdown, утечки, сон, QUIC/HTTPS, UDP, батарея; FastCGI HTTP 500 и квоты.
- [ ] Изолированные испытания безопасности #61, отчёт, исправления и повторная проверка. Не заявлять независимый аудит без него.
- [ ] `bash tools/build-release-apk.sh`, проверка подписи исходного издателя и SHA-256, обновление поверх beta.5.2. versionCode 15, прежний applicationId. Не переименовывать старый APK.
- [ ] Только после приёмки: review, merge, CI, тег `v1.0.0-rc.1`, prerelease, APK и checksum. Заполнить PENDING вне Git фактическими хешами и результатами. Не перезаписывать опубликованные релизы.
- [ ] Проверить опубликованное обновление, закрыть только подтверждённые задачи. Debug Tools/Event Log оставить в RC.
