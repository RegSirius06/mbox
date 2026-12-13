> **Исторический материал — не инструкция для RC2.** Здесь сохранены проектные решения, команды и свидетельства периода указанной beta/RC1. Для текущей эксплуатации используйте [документацию MBox RC2](ru/README.md) и [состояние приёмки RC2](ru/STATUS.md).

<!-- MBOX-BETA52-DOCS -->

# MBox — изолированная экспериментальная установка

**Текущая версия пакета:** только отдельный Origin + собственная CLI/база/ключи/подписные credentials.
Это **не полноценная beta.5**, не QUIC-gateway и не рабочая HTTPS-панель.
Для действующей beta.4.4 никаких действий не требуется.

## Разделение

| Ресурс | Production (не изменяется) | Экспериментальный `lab` |
| --- | --- | --- |
| Origin binary | `/usr/local/bin/mbox-server` | `/opt/mbox-lab/bin/mbox-server` |
| конфиг | `/etc/mbox/` | `/opt/mbox-lab/etc/` |
| SQLite, пользователи, ключи | `/var/lib/mbox/` | `/opt/mbox-lab/state/`, ключи в `etc/` |
| systemd | `mbox-server.service` | `mbox-lab.service` |
| Origin TCP | обычно `127.0.0.1:18449` | `127.0.0.1:19449` |
| SOCKS5 выход | текущий production | `127.0.0.1:19080` (нужно настроить отдельно) |
| Unix/runtime | `/run/mbox/` | `/run/mbox-lab/` |
| user/group | `mbox` | `mbox-lab` |

Production CLI не использовать для staging: `/usr/local/bin/mboxctl` всегда привязана к prod.
В staging используется `/opt/mbox-lab/bin/mboxctl` с отдельным окружением.

## Установка с локальной Arch (после тестирования кода)

1. Применить патч и прогнать `pytest`, Go `-race`, `bash -n`, `check-source-layout`.
2. Зафиксировать проверенный код в **локальном** git-коммите на `develop/beta.5` (без push).
3. Создать из этого коммита исходный архив `git archive HEAD` и передать его
   в **новую** папку `/root/mbox-beta5-src` на Origin VPS. Не распаковывать в production root.
4. На VPS из этой папки выполнить:

```bash
sudo bash install.sh --experimental --check
sudo bash install.sh --experimental \
  --name lab --root /opt/mbox-lab --port 19449 \
  --upstream 127.0.0.1:19080 \
  --public-url https://YOUR-STAGING-FRONTEND.example \
  --origin-url https://YOUR-STAGING-ORIGIN.example
```

Второй вызов запрашивает `INSTALL-LAB`. Сценарий строит отдельные бинарники,
проверяет отсутствие коллизий и создаёт только новый systemd unit.

**Важно:** эти домены должны быть тестовыми и отличаться от production.
URL в конфиге — декларация будущего HTTPS ingress: installer не выпускает сертификаты,
не меняет Caddy, не трогает REG.RU, не создаёт QUIC-gateway и не открывает порт наружу.
Сервис доступен лишь локально на `127.0.0.1:19449`.

## Проверка

```bash
sudo systemctl status mbox-lab.service --no-pager
sudo journalctl -u mbox-lab.service -n 80 --no-pager
sudo python3 /opt/mbox-lab/bin/health.py /opt/mbox-lab
sudo /opt/mbox-lab/bin/mboxctl user list
sudo systemctl is-active mbox-server.service
```

Подписанная `/health` проверяется `health.py`: голый `curl` без HMAC может
законно получить 404, потому что Origin проверяет подпись всех запросов.

Для второго стенда задайте `--name qa2 --root /srv/qa2 --port 19500` и
другие тестовые URL. Конфигурации и службы останутся независимыми.

**Не используйте production PSK, ключи или рабочую базу в тестовом стенде.**
Для миграционных тестов нужна отдельная **санитизированная копия** и отдельная
процедура переноса, которой пока нет в этом установщике.

## Известные ограничения

- QUIC, FastCGI, локализация веб-панели и тестовые подписные HTTPS endpoints
  **ещё не развернуты** этим сценарием. Следующий отдельный этап — staged ingress.
- `--experimental` поддерживает только первую установку. Существующий
  стенд не перезаписывается; для обновления будет отдельный атомарный режим.
- Сначала довести серверные изменения beta.5 до согласованной готовности;
  ранний stage содержит пока лишь существующую версию Origin из ветки.
- При ошибке после создания пользователя/каталога система оставляет
  диагностируемое частичное состояние; автоматического опасного `rm -rf` нет.
- Общий физический сервер всё равно разделяет CPU, RAM, сеть и диск.
  Ограничивайте тестовую нагрузку, чтобы не ухудшить production.

До подключения реальных клиентов обязательны TLS/QUIC, безопасные профили,
проверка egress и полноценный регрессионный тест. Ничего не переносите
из `/var/lib/mbox` в тестовый каталог по умолчанию.
