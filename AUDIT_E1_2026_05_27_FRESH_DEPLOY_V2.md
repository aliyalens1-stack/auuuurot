# 🔍 Полный аудит — Search Experts (CarReady) — fresh deploy

**Дата:** 2026-05-27 (v2, после повторного раскатывания репозитория)
**Агент:** E1
**Репозиторий:** https://github.com/aliyalens1-stack/12412412412131cccc
**Окружение:** Emergent preview (Expo SDK 54 + FastAPI + MongoDB local)
**Заменяет/дополняет:** `AUDIT_E1_2026_05_27_DEPLOY.md`

---

## 1. TL;DR

| Слой | Статус | Комментарий |
|---|---|---|
| Backend (`/api/health`) | 🟢 ok | FastAPI на 8001, db connected, ~621 endpoint в 140 роутерах |
| MongoDB (`test_database`) | 🟢 ok | **83 коллекции** с seed-данными |
| Auth (register + login JWT) | 🟢 ok | bcrypt+PyJWT, проверено e2e |
| Expo Welcome (Search Experts) | 🟢 ok | Бандл 1318 modules, рендерится «Don't buy a car blind» |
| **Frontend bundle (web)** | 🟡 **починен** | Были **2 фатальные SyntaxError**, теперь Web Bundled OK |
| Redis | 🟡 NO-OP fallback | не установлен в pod, не блокирует деньги/auth |
| NestJS proxy | ⚪ disabled | флаг `NESTJS_PROXY=1` не выставлен |
| web-app / admin (Vite) | ⚪ не подняты | контейнер настроен только под Expo + FastAPI |
| Stripe/Postmark/Push live | ⚪ sentinel keys | требуются продакшен-ключи |

---

## 2. Что было сделано в этом аудите

1. **Клонирован репозиторий** в `/tmp/repo_clone` → `rsync` поверх `/app` (с сохранением `/app/backend/.env`, `/app/frontend/.env`, `.git`, `.emergent`).
2. **Установлены backend-зависимости** (`pip install -r backend/requirements.txt`, включая stripe 15.0.1, pyotp, reportlab, scikit-learn, redis-client).
3. **Установлены frontend-зависимости** (`yarn install` в `frontend/`).
4. **Перезапущены supervisor-сервисы** `backend` + `expo`.
5. **Починены 2 фатальных синтаксических бага** (см. раздел 4), без которых web-bundle падал при старте.
6. **Запущены smoke-тесты** (`/api/health`, `/api/cities`, `POST /api/auth/register`, `POST /api/auth/login`).
7. **Сделан скриншот** welcome-экрана в превью.

---

## 3. Архитектура (без изменений с прошлого аудита)

```
/app/
├── backend/                ← FastAPI (server.py 1582 строки) + NestJS подсистема (опц.)
│   ├── server.py           ← ~140 include_router(), ~621 endpoints
│   ├── app/                ← 50+ доменных модулей
│   ├── seed_*.py           ← 9 seed-скриптов
│   └── tests/              ← pytest backend-тесты
├── frontend/               ← Expo SDK 54, expo-router 6, RN 0.81.5, React 19
│   ├── app/                ← 152 .tsx экрана (file-based routing)
│   └── src/                ← components, context, services, i18n, theme, ...
├── web-app/                ← Vite + React + Tailwind (публичный сайт) — не запущен
├── admin/                  ← Vite + React + Tailwind (админка)     — не запущен
├── shared/domain/          ← кроссплатформенные TS-модули (contracts, validators, ...)
├── memory/                 ← ~80 MD-файлов архитектурной памяти
└── docs/                   ← Q1-документация
```

**Backend домены:** identity (core, two_factor, governance), marketplace (matching_v2, pricing, packages), money (payments, billing, escrow, disputes, runtime_ledger), comms (chat, notifications), geo (ops_map, zones), intelligence (ml, orchestrator, market_playbooks), media/reports.

**Frontend домены:** auth (login/register/2fa/forgot/verify), onboarding (city-select, partner-register), customer (tabs, auto-request, booking, quote, selection), provider/inspector cabinets, marketplace (services, packages, subscriptions), admin/operator/organization, чат, заметки, профиль, поддержка.

---

## 4. Найденные дефекты и исправления

### 🔴 BLOCKER #1 — `app/messages.tsx:85` (SyntaxError: Identifier 't' has already been declared)
```ts
function ServiceChatsSection({ chats, colors, t, formatTime }: ...) {
  const { t } = useTranslation();   // ❌ t уже в параметрах
```
**Эффект:** Web bundle полностью падал → главный экран после auth не открывался.
**Фикс:** удалён повторный `const { t } = useTranslation()` (t уже приходит из пропсов).

### 🔴 BLOCKER #2 — `app/organization/[id].tsx` (3 места)
- `InfoTab` (line 540)
- `ServiceCard` (line 601)
- `ReviewCard` (line 664)

Везде та же ошибка: `t` принимается параметром и тут же re-declared через `useTranslation()`.
**Фикс:** удалены избыточные `const { t } = useTranslation()` во всех трёх компонентах.

### 🟡 LOW — Redis offline
Backend стартует с предупреждениями `Redis unavailable (Error 111 ... 6379)` и переключается на NO-OP fallback. Влияет: rate-limit, sessions cache, orchestrator state. **Money flows не блокирует.**

### 🟡 LOW — `expo-localization` плагин при первом старте
После `yarn install` плагин уже был установлен, но Expo CLI кешировал старый граф и ругался. После обычного рестарта supervisor решилось.

### 🟡 LOW — `Metro cache deserialize error`
`Unable to deserialize cloned data due to invalid or unsupported version` — старый кеш Metro несовместим с текущей версией. Падает с fallback на full crawl, не блокирует.

### 🟢 INFO — TODO/FIXME в backend: **4** (некритично, ранее зафиксировано).

---

## 5. Smoke-результаты

| Тест | Команда | Результат |
|---|---|---|
| Health | `GET /api/health` | `{"status":"ok","db":"connected","nestjs":"disabled"}` ✅ |
| Cities | `GET /api/cities` | Berlin, Hamburg, Munich, Frankfurt + еще ~10 ✅ |
| Register | `POST /api/auth/register` | JWT + user object (role=customer) ✅ |
| Login | `POST /api/auth/login` | JWT + user object ✅ |
| Expo tunnel | `expo start --tunnel --port 3000` | Tunnel ready ✅ |
| Welcome screen | https://...preview.emergentagent.com | «Search Experts / Don't buy a car blind» рендерится ✅ |
| Web bundle | Metro web | `Web Bundled 2199ms ... (1318 modules)` ✅ |

**Тестовые креды (сохранены в `/app/memory/test_credentials.md`):**
`audit_e1_2026_05_27_b@example.com` / `Test12345!` (customer)

---

## 6. Данные в MongoDB (`test_database`)

83 коллекции (вырос на 3 с прошлого аудита). Сохранены ключевые: `users(6+)`, `organizations(11)`, `services(12)`, `provider*`, `bookings(27)`, `car_requests(9)`, `inspection_jobs(9)`, `inspection_reports(13)`, `payments(7)`, `disputes(3)`, `reviews(65)`, `zones(15)`, `orchestrator_logs(116+)`, `governance_actions(52+)`, `audit_logs(30+)`.

---

## 7. Чего НЕ хватает для production

| Чего нет | Зачем нужно | Как добавить |
|---|---|---|
| Реальный Stripe Connect ключ | live escrow / payouts | через `/api/admin/integrations` (encrypted) + `STRIPE_CONNECT_ENABLED=1` |
| Postmark/SMTP API key | транзакционные email (квитанции, инвойсы) | `ar_webhook_router` уже подключен — нужен ключ |
| Firebase `google-services.json` | push-уведомления (Android) | requires user upload; работает только после native build |
| Redis (managed) | rate-limit, sessions, orchestrator state | `apt-get install redis-server` локально или managed |
| Отдельный preview для web-app/admin | три-фронтальный QA | отдельные деплой-таргеты |
| Mongo backup cron | даун-рестор policy | см. `PRODUCTION_READINESS.md` §3 |

---

## 8. Архитектурная зрелость

Это **зрелый pre-production проект**, не MVP. В `memory/` лежит ~80 структурированных MD-документов (фризы, sprint-логи, phase-планы 3A→9). Корневых аудитов уже было 15 штук — этот шестнадцатый.

**Назначение продукта:** Маркетплейс предпокупочной инспекции авто в Германии (Berlin/Hamburg/Munich/Frankfurt+) — три роли: customer (заказчик), inspector (выезжает на осмотр), provider (мастерская). Замкнутая денежная петля: marketplace → bids → escrow → work → chat → trust → arbitration → real Stripe payouts.

---

## 9. Рекомендации к следующему шагу

Когда продолжим, рекомендую выбрать одно из направлений (по приоритету сверху вниз):

1. **Прогнать end-to-end сценарий «customer → request → matching → offer → payment(test) → inspection → report»** через `testing_agent` и зафиксировать список реально работающих и сломанных потоков. Я предполагаю, что после фикса 4 синтакс-ошибок ещё могут всплыть проблемы в продуктовом UI.
2. **Поднять Redis** локально, перезапустить backend, убедиться что orchestrator/rate-limit перешли в полноценный режим.
3. **Получить live ключи** Stripe Connect / Postmark (через `ask_human`), прокинуть через `/api/admin/integrations`, провести 1 реальную транзакцию €1.
4. **Запустить web-app и admin** в отдельных preview-инстансах (Emergent позволяет отдельные деплой-таргеты).
5. **Целевая доработка фич** — скажите, какой пользовательский поток финализируем первым (customer auto-request, inspector cabinet, admin verification queue, escrow/disputes).

Жду указания, какое направление берём.
