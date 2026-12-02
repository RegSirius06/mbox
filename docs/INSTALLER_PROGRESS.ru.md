<!-- MBOX-BETA52-DOCS -->
> **Исторический материал, не инструкция для 1.0.0-beta.5.2.** Сохранён исходный текст, включая прежние версии, команды и результаты тестов. Даже если ниже написано «актуальный», это относится к описанной там версии. Для текущей подготовки 1.0.0-beta.5.2 используйте [статус](ru/BETA52_STATUS.md) и [указатель документации](ru/README.md). Частный APK пока 1.0.0-beta.5.1.

# MBox installer: понятный прогресс и логи

Патч изменяет **только вывод и журналирование `install.sh` и
`tools/install-experimental.sh`**. Конфиги, сетевые порты и systemd-службы
остаются прежними. **Не повторяйте `--experimental --install` на уже
существующем `/opt/mbox-lab`: текущий установщик предназначен только для
нового экземпляра.**

## Что показывается

```text
[  0%] Starting experimental-lab (10 steps)
Full installation log: /var/log/mbox-installer/experimental-lab.xxxx.log
[  0%] [01/10] Build mbox-server
         … Build mbox-server still running (5s); log: ...
[ 10%] [01/10] OK · Build mbox-server (elapsed 27s)
...
[100%] experimental-lab completed (71s)
```

Процент означает **долю завершённых этапов**, а не прогресс компилятора
(у `go build` такого показателя нет). Каждые ~5 секунд во время долгой
сборки выводится новое сообщение: CLI больше не выглядит зависшим.

Журналы: `/var/log/mbox-installer/`, каталог `0700`, файлы `0600`.
Для просмотра на VPS в другом терминале:

```bash
sudo ls -lt /var/log/mbox-installer/
sudo tail -f /var/log/mbox-installer/experimental-lab.*.log
```

Системные сервисы по-прежнему журналируются отдельно через
`journalctl -u mbox-lab.service` / `journalctl -u mbox-server.service`.
Не публикуйте сырые журналы: они могут содержать адреса и другие
операторские данные.

## Применение

На **Arch** в рабочем Git-дереве после предыдущего патча experimental:

```bash
python3 ~/Downloads/mbox-installer-progress/make_progress_patch.py --repo . --check
python3 ~/Downloads/mbox-installer-progress/make_progress_patch.py --repo . --diff > ~/Downloads/mbox-installer-progress.patch
git apply --check ~/Downloads/mbox-installer-progress.patch
git apply ~/Downloads/mbox-installer-progress.patch
bash -n install.sh tools/install-experimental.sh tools/installer-progress.sh
python3 -m pytest -q tests/test_installer_progress.py tests/test_experimental_installer.py
python3 -m pytest -q tests
git diff --check
```

**Не запускайте установку повторно прямо сейчас.** Для проверки
текущего стенда достаточно:

```bash
systemctl is-active mbox-server.service mbox-lab.service
python3 /opt/mbox-lab/bin/health.py /opt/mbox-lab
```

При будущей установке на VPS перенесите изменённые исходники **в
отдельный каталог**, прежде чем вызывать `install.sh`. Не обновляйте
содержимое `/usr/local/bin/mbox-server` вручную.

## Firewall

`127.0.0.1:18449` и `127.0.0.1:19449` — loopback TCP: **ничего
открывать в публичном firewall не требуется**. Если позже поднимете
отдельный публичный QUIC gateway на `19443/udp`, проверьте что порт
свободен, запущен слушатель и настроен корректный TLS-сертификат с IP SAN.
Только затем разрешайте **UDP 19443** в используемом firewall и у
хостинг-провайдера. Не открывайте TCP Origin наружу.
