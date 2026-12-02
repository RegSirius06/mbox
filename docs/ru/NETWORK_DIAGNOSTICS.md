<!-- MBOX-BETA52-DOCS -->
> **Подготовка 1.0.0-beta.5.2.** Целевая публичная версия: versionCode 14. Текущая частная сборка имеет идентификатор 1.0.0-beta.5.1 (versionCode 13); не публиковать её как 5.2. [Статус и условия выпуска](BETA52_STATUS.md).

Сопоставляйте ID сборки, MBD3_APTCP_BOUND, MBD3_CARRIER_LOST, MBD3_RESUME_REJECT_BUDGET, MBD3_PATH_VERIFIED_* и VPN_STATE_* с полезным трафиком. CORE_FATAL_HEALTH может сопровождаться автоматическим Retry. Периодические ресурсы — частная диагностика; Event Log сохраняется. Старые примеры stack — история.

> Прежние примеры и наблюдения ниже относятся к описанной версии; сверяйте с текущей архитектурой и фактическим развёртыванием.

**1.0.0-beta.5.1:** `DATAGRAM ACTIVE`, затем `STREAMS_FALLBACK` примерно после 30 с простоя может быть штатным сном. Реальный новый UDP-пакет должен инициировать reattach без перезапуска Noise. `REQUESTED` не доказывает, что socket/attach установлен. Смотрите коды стадий и время, удаляйте из логов секреты.

# Диагностика сети

<!-- MBOX-BETA4.1-ACTIVE-CONTEXT -->
> **Актуальный контекст beta.5.1:** семь нажатий на заголовок открывают диагностику и экспорт ограниченного журнала. `CORE_BUILD_*`, `CORE_HTTP_*`, `CORE_EXIT_NETWORK_CHANGE`, `TRANSPORT_RACE_*`, `SESSION_VERIFIED_*` различают сборку, ошибки, подготовку транспорта и подтверждённую сессию. См. [статус](../BETA51_STATUS.md). Старые наблюдения ниже исторические, а не доказательство отсутствия утечек.

[English](../NETWORK_DIAGNOSTICS.md)

Главный принцип — локализовать стадию:

```text
DNS -> адрес -> TCP -> TLS -> сертификат -> ALPN -> HTTP -> MBOX_OPEN -> NOISE -> TUNNEL
```

В normal mode IP/session IDs редактируются/хэшируются. `--network-debug` включайте только временно: он раскрывает endpoint IP. PSK/private key/provisioning link логировать нельзя.

Android:

```bash
adb logcat -c
adb logcat -v threadtime -s MBox:I AndroidRuntime:E
```

Профиль:

```bash
sudo mboxctl user link USER --android-http-stack cronet --network-debug
```

Для per-IP контроля используйте `--android-http-stack go`.
