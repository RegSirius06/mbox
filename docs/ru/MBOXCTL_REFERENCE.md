# Справочник команд mboxctl — MBox 1.0.0-rc.3

[English](../MBOXCTL_REFERENCE.md) · [Эксплуатация Origin](ORIGIN_OPERATIONS.md) · [Реализация](../../tools/mboxctl/mboxctl.py)

Установленный `mboxctl` — административный CLI, не клиент туннеля. Выполняйте команды на нужном Origin с соответствующими правами. Точный синтаксис: `mboxctl GROUP COMMAND --help`; не переносите параметры между подкомандами автоматически. `ID`, `PATH`, `KEY`, `VALUE` и другие обозначения прописными буквами заменяются фактическими значениями. Перед изменениями делайте диагностику и проверенные копии; не публикуйте секретный вывод. Команда `mboxctl version` выводит идентификатор сборки CLI; для проверки происхождения сравните бинарник с ревизией исходников выпуска и build manifest.

[Где найти команды в панели](ADMIN.md)

В панели можно повторить `cover simulate --hours 24 --seed 1`, `logs --lines 80` и `user expiry ID --days 30`. Последняя команда заменяет срок, отсчитывая 30 суток от текущего момента. Для продления используйте `user renew`.

Для `relay bench` доступны 1–500 запросов, 1–20 запросов в секунду, 1–16 потоков и ожидание 1–15 секунд. Дополнительно CLI ограничивает параллельность удвоенным числом слотов релея. В панели частота должна позволять отправить запросы за 210 секунд. Служба остановит операцию через 240 секунд. Начните с короткого замера на своей установке.


## Общие команды и управление службой

| Команда | Назначение / эффект |
|---|---|
| `mboxctl version` | Версия CLI, не доказательство ревизии запущенного Origin |
| `mboxctl status` | Состояние Origin |
| `mboxctl resources` | Лимиты, ресурсы процесса/cgroup и runtime-счётчики |
| `mboxctl doctor` | Проверка конфигурации, БД, ключей, upstream и службы |
| `mboxctl logs -n 100` / `logs -f` | Последние записи / непрерывный просмотр журналов |
| `mboxctl server status` | Состояние службы |
| `mboxctl server start` / `stop` / `restart` | Управление службой, возможен обрыв соединений |
| `mboxctl sync` | Формирование runtime-конфига и запрос перечитывания авторизации |
| `mboxctl sync --restart` | Формирование конфига и перезапуск, разрыв сессий |
| `mboxctl db check` / `db vacuum` | Проверка целостности / обслуживание БД; планируйте vacuum |
| `mboxctl admin status` | Состояние панели |

## Конфигурация и инициализация

| Команда | Назначение / эффект |
|---|---|
| `mboxctl init` | Интерактивная инициализация новой установки |
| `mboxctl init --force` | **Разрушительная** повторная инициализация с backup, не upgrade |
| `mboxctl migrate legacy --server-json PATH` | Миграция старой конфигурации, только для подходящей установки |
| `mboxctl config show` | Просмотр настроек; вывод считать секретным |
| `mboxctl config get KEY` | Чтение параметра |
| `mboxctl config set KEY VALUE` | Изменение существующего `section.key`; кроме секции `quic`, перезапускает Origin и пересоздаёт пакеты Origin/relay |
| `mboxctl config upgrade` | Обновление схемы конфигурации |
| `mboxctl config validate` | Проверка настроек |
| `mboxctl origin paths` | Информация о путях Origin |
| `mboxctl origin caddy` | Конфигурация для Caddy; проверить до применения |
| `mboxctl site set [тема]` / `status` / `rollback` | Установить сайт на VPS, проверить выбор или вернуть предыдущие файлы |
| `mboxctl site caddy [--apply]` | Проверить или добавить маршрут на домене Origin |
| `mboxctl site caddy --shared [--apply / --undo]` | Проверить общий Caddy с импортами, применить либо удалить блок сайта. Флаги взаимоисключающие. |
| `mboxctl site verify origin` / `relay` | Сверить опубликованный сайт по HTTPS |
| `mboxctl site relay [тема] [--apply]` / `relay-rollback [--apply]` | Проверка, публикация и откат по сохранённому SSH-профилю |
| `mboxctl cover status` / `test` | Просмотр/проверка необязательного cover |
| `mboxctl cover enable` / `disable` | Изменение настройки cover с перезапуском Origin |
| `mboxctl cover simulate --hours 24 --seed 1` | Симуляция расписания cover, не развёртывание и не доказательство |

У `init` также есть `--public-url`, `--origin-url`, `--base-path`, `--first-user`, `--listen`, `--upstream`, `--max-slots`, `--max-body-bytes`, `--relay-runtime-dir`. Не переинициализируйте сервер ради перехода на RC3. У `migrate legacy` есть необязательные переопределения public/Origin URL. Исходная конфигурация и runtime JSON различны; используйте штатные операции CLI вместо ручной правки сгенерированного JSON. После изменения проверьте настройки и требования конкретной операции к reload/restart; не перезапускайте все службы автоматически.

### Параметры конфигурации и ограничения

Синтаксис ключей: `section.key`, например `mboxctl config get limits.max_sessions_global`. `config set` не создаёт произвольных новых ключей. Изменение секции `quic` меняет только сохранённые настройки профиля; оно не перенастраивает действующую TLS-службу. Для остальных секций команда валидирует и сохраняет конфиг, вызывает restart Origin и генерацию локальных файлов relay/Origin; не выполняйте её в середине активного сеанса без предупреждения. `cover enable/disable` тоже перезапускает Origin.

| Секция | Ключи и смысл |
|---|---|
| `server` | `listen`, `upstream`, `public_url`, `origin_url`, `base_path`, `server_private_key`, `server_public_key`, `origin_hmac_secret`, `credential_dir`, `credential_reload_socket`, `enable_udp`, `enable_udp_lab`, `aptcp_buffer_bytes` |
| `relay` | `max_slots` (1–128; по умолчанию 4), `max_body_bytes` (2097152), `runtime_dir` (приватный каталог) |
| `quic` | `enabled` (по умолчанию false), `url`, `server_name`, `ca_file` |
| `auth` | `require_authenticated_control` — обязательно true; старые legacy-параметры не включают прежний протокол |
| `camouflage` | `open_path`, `up_path`, `down_path`, `close_path`, `content_type`, `down_max_bytes`, `up_max_bytes`, `padding_classes`, `padding_extra_class_percent`, `padding_random_max_bytes`, `batch_min_bytes`, `noise_chunk_min_bytes`, `noise_chunk_max_bytes`, `idle_min_ms`, `idle_max_ms`, `wake_min_ms`, `wake_max_ms`, `active_jitter_percent`, `active_min_ms`, `active_max_ms`, `active_backoff_max_ms`, `failure_timeout_ms`, `retry_min_ms`, `retry_max_ms` |
| `cover` | `enabled` (true для нового production Origin, прежний выбор сохраняется), `path`, `status_file`, `idle_after_ms`, `start_grace_min_ms`, `start_grace_max_ms`, `max_rps`, `max_requests_per_hour`, `request_timeout_ms`, `quiet_weight`, `casual_weight`, `active_weight`, `burst_weight` |

`server.aptcp_buffer_bytes`: 65536–5242880 (по умолчанию 5242880). URL должны быть HTTPS, `public_url` должен завершаться `base_path`; `base_path` начинается с `/` и не заканчивается `/`. Пути credential должны быть абсолютными. Не меняйте ключи сервера и маршруты без отдельного плана миграции.

| Ключ секции `limits` | Исходное значение |
|---|---:|
| `max_sessions_global` | 128 |
| `default_max_sessions_per_client` | 4 |
| `max_streams_per_session` | 128 |
| `max_total_streams` | 1024 |
| `max_stream_opens_per_second` | 32 |
| `max_session_opens_per_minute` | 180 |
| `max_concurrent_handshakes` | 32 |
| `max_concurrent_http_requests` | 64 |
| `max_handshake_attempts_per_second` | 64 |
| `max_down_queue_bytes` | 4194304 |
| `max_down_replay_bytes` | 8388608 |
| `global_queued_bytes` | 67108864 |

Это значения исходного кода, не описание уже настроенного сервера. Сначала измеряйте `resources`, затем меняйте лимиты только по результатам испытаний. Детали [ресурсов](RESOURCES.md). `mboxctl config validate` проверяет синтаксис и диапазоны, а не пригодность сети или безопасность выбранной архитектуры.

## Пользователи и выдача профилей

| Команда после `mboxctl user` | Назначение |
|---|---|
| `add ID [ID ...]` | Создать пользователей; `--count`, `--prefix`, `--width`, `--note`, `--max-sessions` / `--max-devices`, `--unlimited`, `--days`, `--expires-at` |
| `import CSV_FILE` | Импорт CSV; обязательный столбец `id`, необязательные `label`, `note`, `max_sessions`, `expires_at`; новые случайные PSK, дубликаты отклоняются |
| `list [--enabled] [--revoked]`, `show ID`, `count` | Просмотр пользователей |
| `rename ID NEW_ID` | Переименование; затем проверить выданные профили и подписки |
| `enable ID`, `disable ID`, `revoke ID` | Изменение доступа; проверить эффект для текущих сессий |
| `rotate ID [--print-link] [--name NAME]` | Ротация PSK, включает пользователя и снимает отзыв; старые credentials не подходят для новых соединений |
| `limit ID N`, `devices ID N` | Лимит параллельных сессий; или `--unlimited` |
| `limits ID` | Установки, трафик и расписание. Для числа установок используйте `--devices`. Команда `user devices` меняет лимит сессий |
| `periods --period-days N` | Предпросмотр массового изменения. Проверьте результат перед применением с `--apply HASH`. См. [Периоды](PERIODS.md) |
| `expiry ID --days N` / `--at DATE` / `--clear` | Установить/снять срок действия |
| `renew ID DAYS` | Продлить срок |
| `delete ID [ID ...]` | Удалить пользователей; без подтверждения только при явном `--yes` |
| `link ID --egress-id EGRESS` | Секретная прямая ссылка профиля |
| `app-link ID --egress-id EGRESS` | Секретная app-link |
| `qr ID --egress-id EGRESS` | Секретный QR; опционально `--app-link` |
| `export ID --egress-id EGRESS --output PATH` | Экспорт; опционально `--all-enabled`, `--no-qr` |

Для `link`, `app-link`, `qr` доступны дополнительные параметры: `--name`, `--network-debug`, `--android-http-stack {cronet,go}`, `--deterministic-transport`, `--quic-url`, `--quic-ca-file`, `--quic-server-name`. Это параметры выдачи профиля; используйте документированное доверие TLS и не добавляйте диагностические флаги без необходимости. Явный egress обязателен для этих команд и экспорта. Результаты — секреты. Лимит сессий не доказывает владение физическим устройством. См. [подписки](MBOX_SUBSCRIPTIONS.md) и [безопасность](../../security/README.ru.md).

Пример для настроенного Origin с существующим ID выхода `exit1`:

```bash
mboxctl user add alice --max-devices 2 --days 30
mboxctl user show alice
mboxctl user devices alice 3
mboxctl user expiry alice --days 30
mboxctl user link alice --egress-id exit1
```

Передавайте ссылку по конфиденциальному аутентифицированному каналу. Не прикладывайте к issues. Отзыв URL подписки не аннулирует уже импортированные credentials: отзывайте учётную запись или меняйте PSK.

## Управление relay

Команды управляют необязательным relay на разрешённом аккаунте хостинга. Это отдельные операции от обновления Origin. См. [shared hosting](REG_RU_SHARED_HOSTING.md), [безопасное развёртывание по SSH](../SAFE_SSH_RELAY_DEPLOY.md).

| Команда после `mboxctl relay` | Назначение |
|---|---|
| `setup` | Проверяет HTTPS и доступ к REG.RU. Автоматически настраивает недостающие или неисправные ключи через SSH. Публикация сайта выполняется отдельно. |
| `setup --check` | Проверяет доступ без установки ключей или изменения профиля |
| `setup --refresh sites` | Повторно устанавливает правила публикации после обновления тем или домена. Доступны также `checks`, `monitor`, `rotation`. |
| `bundle [--output PATH]` | Формирование пакета relay |
| `paths` | Локальные пути relay |
| `configure --ssh HOST --remote-dir DIR --remote-private-dir DIR` | Настройка цели развёртывания |
| `deploy --dry-run` | Предварительный просмотр цели и операции |
| `deploy` | Явная загрузка; сохранить ID резервной копии |
| `rollback --ssh HOST --remote-dir DIR --remote-private-dir DIR --backup-id ID` | Восстановление удалённой копии (`latest` по умолчанию) |
| `status` | Хеши локального кандидата/удалённого relay и статус; допускает переопределение SSH/каталогов |
| `test` | Неаутентифицированная проверка доступности; ожидается 404, это не проверка туннеля |
| `stats` | Слоты и рабочие процессы |
| `bench --requests 12 --concurrency 1 --rps 1 --timeout 5 --confirm` | Небольшой разрешённый замер, не нагрузочный тест production |

Параметры deploy: `--ssh`, `--ftp-host`, `--ftp-user`, `--ftp-plain`, `--remote-dir`, `--remote-private-dir`, `--origin-config`, `--relay-binary`, `--relay-sha256`, `--skip-health-check`. Предпочитайте аутентифицированный SSH, сохраняйте frontend и копии, оставляйте health check включённым. Для обновления файлов сайта используйте `mboxctl site relay`. Обычный FTP создаёт риск раскрытия credentials. `--skip-health-check` отключает автоматическую проверку/откат и не подходит для штатной эксплуатации. Несовпадение хешей само по себе не означает дефект: удалённая сборка могла быть намеренно сохранена.

## Резервирование и прочие операции

| Команда | Назначение |
|---|---|
| `mboxctl backup create [--output PATH]` | Создание копии и изолированное тестовое восстановление |
| `mboxctl backup verify PATH` | Проверка восстановления без замены рабочего состояния |
| `mboxctl backup list [--directory DIR]` | Список копий (`/root` по умолчанию) |
| `mboxctl backup prune --keep 3 --dry-run` | Предпросмотр удаления; убрать dry-run только после проверки |
| `mboxctl link inspect PATH --redact` | Просмотр локального профиля с редактированием секретов; проверить вывод |
| `mboxctl android assetlinks --sha256-cert SHA256 [--output PATH]` | Данные Android App Links для сертификата издателя |

`backup create` сохраняет весь текущий каталог `MBOX_ETC` (обычно `/etc/mbox`) как `etc-mbox` и онлайн-снимок SQLite `users.db`, режим архива 0600. Не включает весь `/var/lib/mbox`, бинарники, unit-файлы или внешние ключи/данные. Сохраняйте недостающие компоненты отдельно. Общей подкоманды `mboxctl backup restore` в этом парсере нет. Используйте [процедуру отката](ORIGIN_OPERATIONS.md) и проверяйте состав архива, подписки, ключи и конфигурацию служб перед восстановлением. Не заменяйте открытую SQLite. Храните отдельно доверенный отпечаток сертификата издателя: SHA-256 файла APK и отпечаток сертификата — разные величины.

[Квоты и расчётные периоды](PERIODS.md) · [Совместимость API](COMPATIBILITY.md)
