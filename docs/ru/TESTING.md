# Тестирование — 1.0.0-beta.5.1
[English](../TESTING.md) · [Чек-лист](../../RELEASE_CHECKLIST.ru.md)

Из корня репозитория, с фиксацией точного коммита:

```bash
git diff --check
python3 tools/check-release-docs.py
python3 tools/check-source-layout.py
bash tools/secret-scan.sh
python3 -m pytest -q tests
GO111MODULE=off go test -race ./common/dgram ./common/noise ./client ./server ./relay
GO111MODULE=off go vet ./common/dgram ./common/noise ./client ./server ./relay
(cd native-quic && go vet ./... && go test -race -count=1 ./...)
```

Разработчик сообщил о 429 успешных Python-тестах на `17ce12c`; новый прогон фиксируется отдельно. Проверьте подписанный APK, обновление поверх, явный выход, подписку v2, отклонение старого OPEN и реальные QUIC/HTTPS/AUTO. Проверьте смену сети, 15 неудачных циклов с последующим автоматическим восстановлением, expiry-восстановление, ручные режимы UDP, сон и батарею. Unit-тесты не доказывают физическое отсутствие утечек. Используйте [план физических проверок](ANDROID_FAIL_CLOSED_TEST_PLAN.md) и отдельный staging для установки/отката и измерения ресурсов FastCGI. См. [статус](../BETA51_STATUS.md).
