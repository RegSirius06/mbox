<!-- MBOX-BETA52-DOCS -->
> **Historical material, not 1.0.0-beta.5.2 deployment guidance.** Original text, version references, commands and test evidence are preserved. Any “current” statements below refer to the period described there. For 1.0.0-beta.5.2 use [status](BETA52_STATUS.md) and [documentation](README.md). The private APK still identifies as 1.0.0-beta.5.1.

# Migration to beta.5 and beta.5.1 / Миграция на beta.5 и beta.5.1

**Migration guide for the beta.5.1 public prerelease / Руководство по миграции на prerelease beta.5.1.**

## EN

- beta.5 introduced the current protocol. Do not assume compatibility with
  earlier betas. Follow the [beta.5 checklist](../RELEASE_CHECKLIST.md) and
  [server guide](SERVER_QUICKSTART.md) for a pre-beta.5 migration.
- beta.5.1 is intended to preserve beta.5 Noise, UP/DOWN framing, egress,
  profile and subscription formats. Update the client first and verify against
  the existing Origin, QUIC gateway and relay. Do not regenerate keys or links.
- Use the existing signing identity and an in-place Android installation.
  The candidate uses versionCode 13, above beta.5 versionCode 12.
- Back up the existing server configuration, credentials, subscription DB,
  custom systemd units/ACL and relay state using the existing installer and
  [safe relay deployment guide](SAFE_SSH_RELAY_DEPLOY.md). Do not put secrets
  in Git or logs. If a server update is approved, verify the existing beta.5
  client against the new Origin before updating other users.
- Keep an old signed APK and server backup. Android may refuse a lower
  versionCode in-place; do not uninstall or clear app data as a routine rollback.
  Test profile/Keystore preservation and a supported rollback on a spare device.
- The relay implementation is unchanged in beta.5.1; a server
  restart is not needed to test the client. The Origin DATAGRAM race fix is
  optional for initial client testing and needs a separately approved upgrade.
- Run both directions of the compatibility matrix, HTTPS-only/QUIC-only/AUTO,
  UDP, sleep, handover, physical leak/Lockdown and actual relay acceptance.
  Do not publish or close unresolved issues based on unit tests alone.

## RU

- Для перехода со старых версий на beta.5 использовать [чек-лист](../RELEASE_CHECKLIST.ru.md)
  и [инструкцию Origin](ru/SERVER_QUICKSTART.md). Не предполагать совместимость
  beta.5 с прежними протоколами.
- beta.5.1 должна сохранять Noise, формат UP/DOWN, egress, профили и подписки
  beta.5. Сначала проверить новый клиент на действующем Origin/QUIC/relay.
  Не менять ключи, URL и подписки только ради номера версии.
- Использовать существующую подпись APK и установку поверх старого приложения.
  Кандидат использует versionCode 13 (у beta.5 — 12).
- Перед согласованным обновлением сервера сохранить конфигурации, ключи,
  БД подписок, пользовательские systemd units, ACL и состояние relay.
  Использовать существующие механизмы install.sh и [безопасный деплой](SAFE_SSH_RELAY_DEPLOY.md).
  Не отправлять секреты в Git/логи. Проверить старый клиент на обновлённом Origin.
- Хранить предыдущий подписанный APK и резервную копию сервера. Android может
  отказать в понижении versionCode поверх установленного приложения. Не удалять
  приложение и его данные ради отката без проверки сохранности профилей/Keystore.
- Реализация relay в beta.5.1 не изменена. Для первого испытания нового клиента перезапуск
  сервера не требуется. Исправление гонки DATAGRAM в Origin устанавливать
  отдельно после согласования и проверки совместимости.
- Обязательны оба направления проверки совместимости, HTTPS/QUIC/AUTO, UDP,
  сон, смена сети, Lockdown и физическая проверка утечек, реальная приёмка relay.
  Не выдавать автоматизированные тесты за эксплуатационную приёмку.
