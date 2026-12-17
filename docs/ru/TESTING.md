# Тестирование — MBox 1.0.0-rc.3

[English](../TESTING.md) · [Чек-лист](../../RELEASE_CHECKLIST.ru.md) · [Состояние приёмки](STATUS.md)


Запускайте проверки на точном проверенном коммите и фиксируйте SHA коммита, версии инструментов, платформу и среду. Команды ниже — общий план CI/локальной проверки; авторитетную конфигурацию jobs определяет workflow.

```bash
git diff --check
python3 tools/check-release-docs.py
python3 tools/check-source-layout.py
bash tools/secret-scan.sh
python3 -m pytest -q tests
for d in common/noise common/controlmeta common/flowctl common/wire common/udpwire common/dgram common/mbd3 common/aptcpbridge lab/aptcp client server relay; do
  (cd "$d" && go vet . && go test -race .) || exit 1
done
(cd native-quic && go vet ./... && go test -race -count=1 ./...)
```

Для Android-сборки нужны настроенные Java/Android SDK/NDK. Успешная CI-сборка не является подписанным production-артефактом. Отдельно проверяйте точную подпись APK, package identity, versionName/versionCode, VCS revision и контрольную сумму.

## Зафиксированные свидетельства RC2

В CI слитого PR зафиксировано 14 успешных проверок и две пропущенные задачи `long-transport`. Go tests/race, fuzz smoke, native QUIC, Python, Android и secret scan прошли. Две пропущенные задачи не доказывают длительную transport/soak-стабильность.

Проверка Lean v3.3 отделена от application CI. Она проверяет закреплённую символическую модель исходной теории, а не refinement Go/Android. См. [формальные свидетельства](../../security/rc2/evidence/v3.3/) и [каталог теорем](../../security/rc2/THEOREMS.ru.md).

## Физические и staging-проверки

В контролируемой разрешённой staging-среде проверяйте потерю carrier, ошибки QUIC/HTTPS, длительный offline, сон/Doze, завершение процесса, ручную остановку/старт, fresh install/upgrade/restore и явный egress. Наблюдайте реальный трафик приложения и packet capture, а не только смену UI-состояния. Фиксируйте первый полезный ответ приложению, путь carrier, решение RESUME, переход на новый core и физический IPv4/IPv6/DNS/UDP-трафик.

Физический аудит RC2 имеет смешанный результат: в части сценариев failover прямой пользовательский интернет-трафик не наблюдался, в других были прямые DNS/TCP. Тест установки Origin не проверил сквозной egress, поскольку SOCKS5 upstream тестовой среды был недоступен. См. [состояние](STATUS.md).

Не отмечайте пропущенный job или непроверенный сценарий устройства как PASS. Нельзя заявлять универсальное отсутствие утечек на основании unit-теста, CI или символического доказательства.

## RC3

[RC3_TEST_REPORT.md](../../RC3_TEST_REPORT.md) · [RC3_HOME_ACCEPTANCE.md](../../RC3_HOME_ACCEPTANCE.md)
