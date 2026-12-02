# Тестирование — MBox 1.0.0-beta.5.2

<!-- MBOX-BETA52-DOCS -->
> **Подготовка 1.0.0-beta.5.2.** Целевая публичная версия: versionCode 14. Текущая частная сборка имеет идентификатор 1.0.0-beta.5.1 (versionCode 13); не публиковать её как 5.2. [Статус и условия выпуска](BETA52_STATUS.md).

[English](../TESTING.md) · [Чек-лист](../../RELEASE_CHECKLIST.ru.md) · [Доказательства](BETA52_STATUS.md)

Из корня репозитория, с фиксацией фактического коммита и среды:

```bash
git diff --check
python3 tools/check-release-docs.py
python3 tools/check-source-layout.py
bash tools/secret-scan.sh
python3 -m pytest -q tests
for d in common/noise common/controlmeta common/flowctl common/wire common/udpwire common/dgram common/procdiag common/mbd3 common/aptcpbridge lab/aptcp client server relay; do
  (cd "$d" && go vet . && go test -race .) || exit 1
done
MBOX_MBD3_E2E=1 MBOX_MBD3_GATEWAYS=1 MBOX_MBD3_UDP=1 go test -race -count=3 -run '^TestMBD3HTTPBothProtocols$' -timeout=10m ./server
(cd native-quic && go vet ./... && go test -race -count=1 ./...)
```

`common/procdiag` — временная частная диагностика; при её удалении обновить команду и CI. E2E с защищёнными адаптерными заглушками не равен реальному Android QUIC/Cronet. Проверить опубликованных MBD2-клиентов и новый MBD3 на целевом Origin, подписанное обновление поверх, все режимы протокола/транспорта, UDP, переключение профиля, явный egress, подписки v2, отклонение старого OPEN, неверных учётных данных и маршрутов.

На согласованном staging проверить restart, потерю QUIC, ошибки HTTPS, длительный offline, сон/Doze, падение процесса, fallback, чистую установку/откат. Измерять первый полезный ответ приложению и физические утечки, а не только смену CONNECTED. Фиксировать потерю carrier, решение RESUME, новое ядро, подтверждённый путь и полезный ответ. Проверить TUN/HEV при recovery и отмену STOP. Сравнивать батарею/ресурсы при одинаковых устройстве, сети и нагрузке. См. [физический план](ANDROID_FAIL_CLOSED_TEST_PLAN.md).

Пропущенные CI jobs, отчёт о reboot или CI предыдущего коммита не заменяют итоговую приёмку. См. [статус](BETA52_STATUS.md).
