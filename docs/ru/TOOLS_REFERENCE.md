# Инструменты репозитория — MBox 1.0.0-rc.1

[English](../TOOLS_REFERENCE.md) · [Эксплуатация Origin](ORIGIN_OPERATIONS.md) · [Справочник CLI](MBOXCTL_REFERENCE.md)

Перечень разделяет эксплуатационные инструменты, проверки разработки и исторические эксперименты. Пути указаны от корня репозитория. До выполнения прочитайте скрипт и связанное руководство: не у всех скриптов есть `--help`, неизвестный параметр может не остановить выполнение. Не запускайте весь каталог подряд. Для вмешивающихся тестов используйте отдельный стенд, а перед развёртыванием проверяйте хост, версию, цель и копии.

## Сервер и хостинг

| Путь | Где / назначение / руководство |
|---|---|
| `install.sh` | VPS, интерактивная установка и отдельные обновления; [эксплуатация](ORIGIN_OPERATIONS.md) |
| `tools/deploy-origin-root.sh` | Рабочая станция, по умолчанию read-only SSH preflight; `--apply` заменяет только Origin + CLI; [эксплуатация](ORIGIN_OPERATIONS.md) |
| `tools/install-relay.sh` | Локальная сборка/установка relay и CLI без удалённой загрузки и рестарта Origin/QUIC; `install.sh --relay-only` |
| `tools/build-relay.sh` | Сборка и проверка FastCGI из полного исходного дерева; [relay](REG_RU_SHARED_HOSTING.md) |
| `tools/relay-setup.sh` | Необязательный интерактивный мастер удалённого relay, с dry-run, `install.sh --deploy-relay`; [SSH](../SAFE_SSH_RELAY_DEPLOY.md) |
| `tools/install-experimental.sh` | Изолированный Origin, отдельные пользователь/root/служба/порты; `install.sh --experimental --help`; [стенд](../STAGING_ORIGIN.md) |
| `tools/restore-origin.py` | Интерактивный откат локального комплекта ПО из копии installer, без отката БД/ключей/конфигурации; `install.sh --restore-backup` |
| `tools/installer-progress.sh` | Внутренние функции отображения прогресса; не самостоятельный installer |
| `tools/mboxctl/mboxctl.py` | Устанавливается как `mboxctl`; [перечень команд](MBOXCTL_REFERENCE.md) |
| `tools/mbox-subscription/mbox_subscription.py` | Издатель подписок и CLI; [подписки](MBOX_SUBSCRIPTIONS.md), [эксплуатация](ORIGIN_OPERATIONS.md) |
| `tools/mbox-subscription/caddy_route.py` | Инструмент маршрута подписки Caddy; проверить действующий конфиг и TLS |
| `tools/mbox-admin/mbox_admin.py`, `config_ui.py`, `index.html` | Служба панели, конфигурационные функции и UI; installer `--with-admin` или `--with-subscriptions`; [панель](ADMIN.md) |
| `tools/mbox-admin/deploy-monitor-admin.sh` | Обновление только кода/UI панели с сохранением отката |
| `tools/mbox-admin/qr-preflight.sh` | Предварительная проверка QR в панели; см. исходник |
| `tools/mbox-admin/setup-relay-monitor.py`, `relay_monitor_remote.py` | Опциональный мониторинг relay, настройка и удалённый worker; проверить область SSH |
| `tools/mbox-audit-vps.sh` | Read-only аудит выбранных файлов по SSH, без приватных ключей/БД; проверить цель |
| `tools/mbox-relay-rotation.py` | Необязательная ротация worker: `--status` локально, `--dry-run` SSH без сигналов, `--once` для таймера; не включать без проверки совместимости |
| `tools/quic-caddy-sync.sh` | `--check`, `--stage`, `--sync` с явным окружением; подготовка/синхронизация QUIC TLS без перезаписи файлов Caddy; [TLS](QUIC_DOMAIN_TLS.md) |
| `tools/quic-cert-renew.sh` | Необязательное продление QUIC TLS, может хранить закрытый ключ CA на VPS; не активируется автоматически; [ротация](QUIC_TLS_ROTATION.md) |
| `tools/singbox_route_audit.py` | Аудит маршрутов и egress; [маршрутизация](SINGBOX.md) |
| `tools/staging-health.py` | Проверки состояния стенда, применять только к выбранному тестовому экземпляру |
| `tools/fcgi-staging/run.sh`, `origin_stub.py` | Изолированный FastCGI-стенд и заглушка, не production |

## Ключи, ссылки, сетевые утилиты

| Путь | Назначение |
|---|---|
| `tools/mbox-key/main.go` | Генерация/получение ключей; `go run ./tools/mbox-key -h` показывает `-mode`, `-private`, `-public`; не заменять серверную идентичность для upgrade |
| `tools/mbox-link/main.go` | Импорт/экспорт; `mbox-link` выводит режимы `export` / `import`; вход и выход с профилями секретны |
| `tools/mbox-netprobe/main.go` | Диагностика стадий сети для разрешённого HTTPS URL; `go run ./tools/mbox-netprobe -json -timeout 5s https://YOUR_HOST/PATH`; не проверка аутентифицированного туннеля |
| `tools/mbox-fingerprint-check.py` | Исследование fingerprint; результат не гарантирует неразличимость трафика |
| `tools/android_socks_probe.py` | Android-тест доступности; только разрешённый стенд, не предполагать публичный TCP SOCKS в production |

## Android и подготовка выпусков

| Путь | Назначение |
|---|---|
| `tools/build-release-apk.sh` | Подписанный production APK RC.1; `MBOX_DIAGNOSTICS=0` или `1`; [сборка](ANDROID_RELEASE_ENGINEERING.md) |
| `tools/build-apk.sh` | Вспомогательная сборка APK; не считать автоматически публичным production |
| `tools/build-beta5-production-apk.sh` | Обёртка с историческим именем; проверить реализацию, для RC.1 использовать release-скрипт |
| `tools/check-production-apk.sh` | Проверка структуры, production-подписи, manifest |
| `tools/check-unsigned-apk.py` | Только структура, не проверка подписи |
| `tools/check-diagnostics-apk.py` | Проверка маркеров диагностики для ожидаемого `true`/`false` |
| `tools/check-release-docs.py` | Read-only проверка идентичности релиза, текущих документов и ссылок |
| `tools/check-source-layout.py` | Проверка структуры исходников |
| `tools/secret-scan.sh` | Поиск секретов в репозитории; не доказательство их отсутствия |
| `android/tools/build-core.sh` | Сборка Go core и QUIC; сверить встроенные VCS-метаданные |
| `android/tools/build-debug.sh`, `build-lab-apk.sh` | Debug/lab сборки, не production APK |
| `android/tools/build-hev-private.sh` | Сборка изменённого приватного HEV; сохранять контрольную сумму и происхождение |
| `android/tools/configure-quic-lab.sh`, `preflight-lockdown.sh` | Настройка/проверки лаборатории Android; не доказательство отсутствия физических утечек |

Пример проверки подготовленных исходников и уже собранного production APK (нужно корректное окружение с pin подписи):

```bash
git diff --check
python3 tools/check-release-docs.py
python3 tools/check-source-layout.py
bash tools/check-production-apk.sh dist/release/MBox-1.0.0-rc.1-android-arm64.apk
python3 tools/check-diagnostics-apk.py dist/release/MBox-1.0.0-rc.1-android-arm64.apk false
(cd dist/release && sha256sum -c MBox-1.0.0-rc.1-android-arm64.apk.sha256)
```

Собирайте оба варианта из одного чистого проверенного дерева. Скрипт отказывается перезаписывать существующий артефакт: при повторной сборке сначала перенесите старые APK и checksum-файлы в приватный каталог копий. Задайте `JAVA_HOME` для требуемого JDK, `ANDROID_HOME` для SDK, `MBOX_RELEASE_KEYSTORE`, `MBOX_RELEASE_KEY_ALIAS`, `MBOX_RELEASE_SIGNER_SHA256` для внешнего keystore издателя, alias и независимо сохранённого доверенного отпечатка сертификата. Не передавайте пароль keystore через аргументы командной строки.

```bash
MBOX_DIAGNOSTICS=0 bash tools/build-release-apk.sh
MBOX_DIAGNOSTICS=1 bash tools/build-release-apk.sh
python3 tools/check-diagnostics-apk.py dist/release/MBox-1.0.0-rc.1-android-arm64.apk false
python3 tools/check-diagnostics-apk.py dist/diagnostics/MBox-1.0.0-rc.1-android-arm64.apk true
(cd dist/diagnostics && sha256sum -c MBox-1.0.0-rc.1-android-arm64.apk.sha256)
```

Сверьте встроенный VCS revision обоих APK с выбранным исходником: извлеките `lib/arm64-v8a/libmbox.so` во временный файл и выполните `go version -m` для него. Одного versionName недостаточно: две разные сборки RC.1 могут показывать одинаковую версию. Сохраните исходные результаты сборки; копируйте их в отдельный каталог для публикации и формируйте контрольные суммы по публикуемым именам файлов.

В RC.1 два подписанных варианта одного ARM64-пакета/версии. Диагностическую сборку из `dist/diagnostics` публикуйте как основной `MBox-1.0.0-rc.1-android-arm64.apk`. Сборку из `dist/release` публикуйте как `MBox-1.0.0-rc.1-android-arm64-no-diagnostics.apk`. В обеих доступен пользовательский экспорт Event Log; только первая содержит Debug Tools. Updater выбирает основной файл, поэтому следующее обновление RC может вернуть Debug Tools. Это не два независимых приложения. Будущая стабильная версия должна увеличить `versionCode`, сохранить подпись издателя и использовать каноническое имя стабильного APK без Debug Tools. Не распространяйте сборки до проверки фактической ревизии, подписи, маркеров диагностики, общего экспорта и хеша.

## История и разработка

| Путь | Назначение |
|---|---|
| `tools/create-beta44-issues.sh` | Историческое создание issues, меняет GitHub; не повторять для RC.1 |
| `tools/prepare-beta44-prerelease.sh` | Историческая подготовка выпуска, не способ публикации RC.1 |
| `tools/plan-beta5-routes.py` | Историческое планирование миграции маршрутов, читать исходник |
| `security/check-linux.sh` | Воспроизводимая проверка Linux и регрессий, только отдельный стенд |
| `security/formal/replay.sh`, `replay.py` | Повтор доказательств и проверка артефактов; [результаты](../../security/formal/RESULTS.md) |
| `security/formal/verify-local-relay.sh`, `verify.sh` | Проверки формальных моделей; сверить требования и исследовательскую документацию |

Исторические отчёты сохранены, а не переименованы в доказательства для RC.1. См. [тестирование](TESTING.md) и [обзор безопасности](../../security/README.ru.md).
