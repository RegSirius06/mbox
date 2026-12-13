<!-- MBOX-BETA52-DOCS -->
> **Историческая справка beta.5.2.** Примеры относятся к прежнему выпуску; актуальную документацию RC2 см. в [руководстве](GETTING_STARTED.md) и [состоянии приёмки](STATUS.md).

Сопоставляйте одинаковую нагрузку и устройство; не суммируйте PSS и RSS и не считайте общий ток расходом VPN. Временные 5-минутные замеры использовались на частной приёмке и удалены из релизного кода. Квоты FastCGI ещё открыты.

> Прежние примеры и наблюдения ниже относятся к описанной версии; сверяйте с текущей архитектурой и фактическим развёртыванием.

# Ресурсы и лимиты

[English](../RESOURCES.md)

Дефолт для небольшого VPS:

```text
max_sessions_global = 128
default_max_sessions_per_client = 4
max_streams_per_session = 128
max_total_streams = 1024
max_stream_opens_per_second = 32
max_session_opens_per_minute = 180
max_concurrent_handshakes = 32
max_concurrent_http_requests = 64
max_handshake_attempts_per_second = 64
max_down_queue_bytes = 4 MiB
max_down_replay_bytes = 8 MiB
global_queued_bytes = 64 MiB
```

Полевой stress test Telegram/Instagram/YouTube дал пик 64 stream. После idle число потоков падало, leak не подтвердился. Поэтому 128 оставляет примерно двукратный запас.

Мониторинг:

```bash
mboxctl resources
```

Не поднимайте лимиты только чтобы скрыть lifecycle bug: сначала смотрите, освобождаются ли stream/session.
