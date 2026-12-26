# От привязки клиента к регистрации RESUME

[Обзор результатов](../LEAN.md) · [English](../../security/lean.md)

Какие события должны уже произойти, когда сервер регистрирует кандидата на возобновление сессии? Сначала докажем локальное свойство клиента. Затем покажем, как оно вместе с другими проверенными утверждениями даёт порядок событий на обеих сторонах.

## 1. Определения

**Определение 1.** Трассой назовём конечное исполнение [17 правил модели](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/lean-joint-v3.2/inputs/original.spthy) в формализованной семантике из пустого начального состояния. Запись `A(x) @ i` означает, что переход с индексом *i* породил событие *A* с аргументами *x*. Индекс задаёт порядок переходов, без привязки к часам. На одном шаге могут возникнуть несколько событий.

**Определение 2.** Буквами *c*, *r*, *k* обозначим клиента, корень логической сессии и его ключ управления. Буква *a* обозначает идентификатор привязки APTCP, *x* — параметр попытки RESUME. Совпадение событий требует равенства всех общих аргументов, указанных в формуле.

**Лемма о предшествовании.** Если внутренний факт состояния необходим переходу и отсутствует в начальном состоянии, то некоторое более раннее правило породило этот факт с теми же аргументами.

*Доказательство.* Перед первым шагом внутренних фактов нет. На каждом следующем шаге доступный факт либо сохранён из предыдущего состояния, либо добавлен только что выполненным правилом. Двигаясь назад по конечному префиксу до первого появления факта, получим искомый переход. Повторное использование постоянного факта не меняет момента его появления. Здесь рассматриваются внутренние факты состояния, которые нельзя подать как произвольное входное сообщение. ∎

## 2. Теорема о клиентской цепочке

**Теорема 2, `joint_client_root_chain`.** Для любой допустимой трассы из `ResumeProofIssued(c,r,x,k) @ i` следует существование *a, h, u, d* и индексов *n < b < i*, для которых одновременно выполнены

- `ClientNoiseComplete(c,r,h,k,u,d) @ n`,
- `ClientAPTBound(c,r,a,k) @ b`.

Здесь *h* обозначает хеш протокольной переписки, *u* и *d* — два направленных ключа первоначальной сессии.

*Доказательство.* Выберем произвольное событие из условия. Правилу `ClientResumeOpen`, которое его порождает, необходим факт `ClientRootBound`. По лемме этот факт создан раньше. Его единственный источник — `ClientBindAccept`, одновременно порождающий `ClientAPTBound`. Обозначим индекс этого шага через *b*.

Теперь проследим предпосылку `ClientBindSent` правила `ClientBindAccept`. Её создаёт `ClientBindProof` на некотором шаге *j < b*. В свою очередь, ему нужен `ClientRootPending`. Источник последнего — `ClientComplete`, на том же шаге порождающий `ClientNoiseComplete`. Обозначим его индекс через *n*. Аргументы внутренних фактов переносят одни и те же *c, r, k* через все переходы. Получаем *n < j < b < i*. После исключения промежуточного индекса *j* имеем требуемое. ∎

В Lean предысторию привязки устанавливает [prior_client](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/Structure.lean#L149-L170). Последний переход разбирает [joint_client_root_chain](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/Structure.lean#L213-L228).

## 3. Теорема о регистрации без предшествующего раскрытия

**Определение 3.** Регистрацию в момент *i* назовём чистой, если до *i* в модели отсутствуют раскрытие PSK клиента *c*, раскрытие статического ключа, которому соответствует профиль этого клиента, и раскрытие ключа управления именно для тройки *(c,r,k)*. Условие о времени относится к раскрытию. Для самого события профиля исходная формула не задаёт порядка относительно *i*.

**Теорема 11, `joint_clean_resume_registration_chain`.** Пусть имеется чистое событие `ResumeCandidate(c,r,s,x,y,h₂,k,k₂,u₂,d₂) @ i`. Тогда найдутся *a, h, u, d* и следующие события одной трассы.

| Индекс | Событие |
|---|---|
| p | `ServerCandidate(c,r,h,k,u,d)` |
| q | `ClientNoiseComplete(c,r,h,k,u,d)` |
| b | `ServerBindAccepted(c,r,a,k)` |
| t | `ClientAPTBound(c,r,a,k)` |
| e | `ResumeProofIssued(c,r,x,k)` |
| z | `ResumeAuthorized(c,r,x,k)` |

Одновременно выполнены **p < q < t < e < z < i** и **p < b < t**.

*Доказательство.* По серверной цепочке (1) до регистрации была авторизация в момент *z*. По происхождению авторизации (6) до *z* либо клиент выдал доказательство, либо произошло одно из указанных раскрытий. Второй случай противоречит чистоте, так как *z < i*. Получаем *e < z*.

Применим теорему 2 к событию на шаге *e*. Найдётся клиентская привязка в момент *t < e*. По происхождению BIND (7) и чистоте ей предшествует серверное принятие той же привязки *a* при *b < t*. По утверждению 5 совпавшая пара привязок даёт согласованные начальные события с общими *h, k, u, d* при *p < b* и *q < t*.

Остаётся доказать *p < q*. На шаге *p* правило начальной регистрации также порождает `JointRegistered(c,r,r,h,k,u,d)`, а на шаге *q* клиент порождает `JointCompleted` с тем же кортежем. По утверждению 8 и чистоте существует регистрация этого кортежа при некотором *p′ < q*. По единственности регистрации (3) имеем *p′ = p*. Следовательно, *p < q*. Все заявленные неравенства установлены. ∎

Обратите внимание, что теорема не упорядочивает *q* и *b*. Она также не гарантирует последующую активацию зарегистрированного кандидата. [Композиция утверждений в Lean](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/Results.lean#L80-L87) использует восемь предпосылок об одной трассе, включая совместное появление начальных событий.

## 4. Указатель результатов

В [опубликованном отчёте](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/evidence/v3.3/claims.tsv) статус каждой строки — `LEAN_SOURCE_PASS`. Строки 1–11 относятся ко всем конечным допустимым трассам. Для строки 12 построен свидетель существования одной трассы.

| № | Формула | Содержание |
|---|---|---|
| 1 | [`joint_server_root_chain`](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/lean-joint-v3.2/inputs/original.spthy#L264) | Цепочка корня на сервере |
| 2 | [`joint_client_root_chain`](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/lean-joint-v3.2/inputs/original.spthy#L275) | Цепочка корня на клиенте |
| 3 | [`joint_registered_output_scope`](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/lean-joint-v3.2/inputs/original.spthy#L282) | Единственность регистрации при совпадении ключа того же назначения |
| 4 | [`joint_registered_key_families_disjoint`](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/lean-joint-v3.2/inputs/original.spthy#L291) | Разделение ключей разного назначения |
| 5 | [`joint_matching_bind_has_matching_noise`](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/lean-joint-v3.2/inputs/original.spthy#L301) | Согласованная начальная сессия при совпадении BIND |
| 6 | [`joint_resume_authorization_origin`](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/lean-joint-v3.2/inputs/original.spthy#L329) | Происхождение авторизации RESUME с оговорками о раскрытии |
| 7 | [`joint_bind_origin`](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/lean-joint-v3.2/inputs/original.spthy#L338) | Происхождение BIND в обоих направлениях с оговорками о раскрытии |
| 8 | [`joint_completed_origin_or_credentials`](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/lean-joint-v3.2/inputs/original.spthy#L351) | Предшествующая регистрация либо раскрытие учётных данных |
| 9 | [`joint_matched_control_knowledge_requires_reveal`](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/lean-joint-v3.2/inputs/original.spthy#L363) | Знание ключа управления при полном совпадении требует его раскрытия |
| 10 | [`joint_matched_directional_secrecy`](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/lean-joint-v3.2/inputs/original.spthy#L370) | Секретность направленных ключей при полном совпадении |
| 11 | [`joint_clean_resume_registration_chain`](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/lean-joint-v3.2/inputs/original.spthy#L379) | Цепочка чистой регистрации RESUME |
| 12 | [`joint_honest_resume_reachable`](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/lean-joint-v3.2/inputs/original.spthy#L312) | Достижимость честного RESUME |

## 5. Как проверить доказательства

[Итоговая теорема](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/Theory.lean) `MBoxPSK.Source.verified_theory` связывает 12 формул с разобранным текстом модели. [Сертификат](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/Certificate.lean) объединяет универсальные свойства и свидетель достижимости. [Сводка запуска](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/evidence/v3.3/summary.txt) фиксирует 34 модуля. В [77 отчётах о зависимостях](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/evidence/v3.3/axioms.tsv) фигурируют только `propext`, `Quot.sound` и `Classical.choice`.

В чистой копии проекта откройте корневой каталог. Нужны Linux с работающим пользовательским сеансом systemd и контроллерами cgroup, Bash, Python 3, GNU coreutils и заранее установленный Lean 4.19.0. Запускайте от обычного пользователя.

```bash
(
  set -eu
  cd security/rc2/lean-joint-v3.3
  lean --version
  printf '%s  %s\n' \
    'a056a77791e9783873087ff1fc76a041f874c4a1a76c47487eb2c9a2cc537429' \
    'lean-joint-v3.2/inputs/original.spthy' | sha256sum -c -
  bash verify.sh
)
```

Проверьте нулевой код завершения и итоговую строку `MBOX_RC2_LEAN_SOURCE_12_OK`. В каталоге из строки `EVIDENCE:` сравните `claims.tsv`, `summary.txt` и `axioms.tsv` с опубликованными данными. При расхождении не переносите прежнюю оценку на новую модель. [Сценарий проверки](https://github.com/RegSirius06/mbox/blob/32b70265a5b84b2eb966e0d702d1b4f174f35949/security/rc2/lean-joint-v3.3/verify.py) отдельно проверяет контрольную сумму модели, генерацию формул и повторную проверку деклараций ядром Lean.

**Область результата.** Доказательства используют символическую семантику зафиксированной модели. Перенос на исходники Go и Android потребовал бы отдельного доказательства соответствия. В модель не входят квоты, веб-панель, зеркала подписок и фактическая доступность сети. Заявления об их корректности требуют отдельных проверок.
