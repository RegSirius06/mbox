# RC3 · проекция трассы Go на свидетельство Lean v3.3

Изменений в 17 правилах, 12 утверждениях и Lean-исходниках нет. Проверенный пакет внесён коммитом `4801039877bfd18e53ef6b402263d49fc2609f0f`, слияние в RC2 — `ebbb5a9e6e657f11d6271e8b4d1001dcccb7590c`. Ревизия, с которой сопоставлялся производственный код, — `36067869c7d3a4586122274f7d6f400efe8edb5e`. В RC3 изменены выдача событий и расписание проверок QUIC в AUTO + Active. Интервалы, паузы и время восстановления не входят в проверяемое свидетельство. Точный SHA проверяемой сборки записывайте командой `git rev-parse HEAD`.

- SHA-256 исходной теории original.spthy — `a056a77791e9783873087ff1fc76a041f874c4a1a76c47487eb2c9a2cc537429`.
- SHA-256 манифеста lean-joint-v3.3/SHA256SUMS — `eb22f08c5fbf5d81807b8b71073ada80908929b76f27b4f81407f4beff7e57e5`.

| События Reach.plan | Производственный путь | Как наблюдается в Go |
|---|---|---|
| ProvisionOrigin, Provision | server/crypto.go, политики клиента и статическая пара сервера | Тест создаёт изолированное окружение, ключи случайны и живут в памяти |
| ClientOpen, ServerOpenHandshake | client/crypto.go buildOpenRequestWithKeys, common/noise, server/crypto.go serverHandshake | Тест собирает полезную нагрузку инициатора и вызывает реальные Noise и обработчик сервера. Проверяет идентичность клиента и split |
| RegisterInitialRoot, ClientComplete | server/session.go registerSession, client/crypto.go finishClientHandshake, common/controlmeta | Сверяет аутентифицированный ответ MBD3, идентификатор и производный ключ с обеих сторон |
| ClientBindProof, ServerBindProof, ClientBindAccept | common/mbd3/adapter.go Bind, server/mbd3_registry.go markMBD3Bound | Реальный двусторонний Bind поверх net.Pipe. После проверки сервером отмечается привязка. Затем ожидается успешный возврат инициатора |
| ClientResumeOpen, ServerResumeHandshake | common/mbd3.ResumeProof, Noise, serverHandshake | Новая эфемерная пара и привязка к прежнему корню |
| ServerAuthorizeResume | server/mbd3_registry.go findMBD3Resume | Искажённое подтверждение отвергается. Исходное указывает на тот же логический Origin |
| RegisterResumeCandidate, ClientResumeComplete | registerSession, контрольный ключ нового носителя | Проверены новая генерация, смена ключа и отсутствие преждевременной активации |

Проверка из корня проекта:

```bash
git rev-parse HEAD
(cd security/rc2 && sha256sum --quiet -c SHA256SUMS)
python3 security/rc3/replay.py "$(command -v lean)"
python3 security/rc3/check_trace.py
go test -count=1 -race -run 'MBD3|RC3|Binding|Resume' ./client ./server ./common/mbd3
python3 -m pytest -q tests/test_rc3_android.py -k reference_trace
```

Используйте реальный бинарник Lean 4.19.0 закреплённой ревизии. Для elan укажите путь из `elan which lean`. Переносимый replay использует штатные prepare, check_module и check_all, пересоздаёт артефакты во временной директории, компилирует 34 модуля и проверяет 77 отчётов об аксиомах. Отдельная штатная команда на выделенной Ubuntu-машине — `(cd security/rc2/lean-joint-v3.3 && bash verify.sh)`. Оставьте неизменными её проверки машины и лимитов. Допущения Lean включают propext, Quot.sound и Classical.choice. См. [каталог](../rc2/THEOREMS.ru.md).

## Граница проверки

check_trace.py проверяет закреплённые хеши, извлекает порядок 14 меток из Reach.lean и имена правил из Invariant.lean, затем сопоставляет результат запуска TestRC3Witness. Ошибка, дубликат, перестановка или пропуск метки приводят к отказу. Метки ставит тест по итогам операций. При обмене BIND они отражают причинный порядок подтверждений, а не физические моменты планирования горутин. Ключи и идентификаторы через stdout не передаются.

Тестовый инициатор использует реальные примитивы и формат сообщений. Полный процесс клиента отдельно запускает TestMBD3HTTPIndependentSessions. Сопоставление меток не проверяет все подстановки переменных Lean, все варианты недоверенного ввода, шифротексты по байтам или произвольную конкурентность. Это не общее доказательство refinement, криптографической стойкости или доступности сети. Новый поиск Tamarin не запускался.

Активация носителя после регистрации выходит за конец этого свидетеля. В client/mbd3_recovery.go и server/mbd3_registry.go физический носитель имеет собственное поколение, а логический корень сохраняется. TestMBD3RefinementActivationProjection проверяет повторную активацию, вытеснение, устаревшие поколения и detach. TestMBD3ResumeAuthorizationAndGeneration и TestMBD3ResumeWireBindingAndReplay проверяют авторизацию и повтор. TestMBD3CandidateRaceCancelsLoser проверяет отмену проигравшей попытки. Mbd3Carriers.verified проверяет текущую физическую сеть на Android. Ошибки, отмена и неподтверждённые поколения не должны засчитываться как успешные переходы.
