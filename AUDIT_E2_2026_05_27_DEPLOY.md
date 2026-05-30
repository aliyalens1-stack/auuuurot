# 🔍 Полный аудит — Search Experts (CarReady) — fresh deploy

**Дата:** 2026-05-27
**Агент:** E2
**Репозиторий:** https://github.com/aliyalens1-stack/qwdqwd12214
**Окружение:** Emergent preview (Expo SDK 54 + FastAPI + MongoDB local)
**Preview URL:** https://expo-dev-build-9.preview.emergentagent.com

---

## 1. TL;DR — статус развёртывания

| Слой | Статус | Комментарий |
|---|---|---|
| Backend (`/api/health`) | 🟢 ok | FastAPI на :8001, db connected, **628 endpoints** |
| MongoDB (`test_database`) | 🟢 ok | **83 коллекции** seed-данных |
| Auth (register/login JWT) | 🟢 ok | bcrypt + PyJWT, проверено e2e |
| Expo Welcome screen | 🟢 ok | Бандл 1311 modules, «Don't buy a car blind» рендерится |
| Expo Web (mobile-first) | 🟢 ok | Metro bundler, HTTP 200 на preview |
| Static seed (cities/services/orgs) | 🟢 ok | Berlin/Hamburg/Munich/Frankfurt + EU |
| Redis | 🟡 NO-OP fallback | не установлен, не блокирует деньги/auth |
| NestJS proxy | ⚪ disabled | `NESTJS_PROXY=0` (не нужен, FastAPI самодостаточен) |
| Vite web-app | ⚪ not running | отдельный target — не входит в стандартный supervisor |
| Vite admin | ⚪ not running | отдельный target |
| Stripe/Postmark live keys | ⚪ sentinel | нужны прод-ключи через `/api/admin/integrations` |

---

## 2. Что сделано в этом разворачивании

1. **Клонирован** репозиторий в `/tmp/qwdqwd12214` (15 972 файла).
2. **Rsync** в `/app/` с сохранением `.env` и `.git`/`.emergent`.
3. **pip install -r backend/requirements.txt** — установлены 137 пакетов (FastAPI, motor, stripe 15, scikit-learn 1.8, reportlab, pyotp, emergentintegrations 0.1.0, …).
4. **yarn install** в `frontend/` (Expo SDK 54, expo-router 6, RN 0.81.5).
5. **supervisorctl restart backend frontend** — оба сервиса поднялись с первой попытки.
6. **Smoke-тесты:** `/api/health`, `/api/cities`, `POST /api/auth/register` (новый customer создан) → все 200.
7. **Скриншот welcome** — Search Experts «Don't buy a car blind» рендерится.

**Тестовые креды (созданы сейчас):**
`audit_e2_2026_05_27@example.com` / `Test12345!` → role=customer

---

## 3. Архитектура проекта

```
/app/
├── backend/                ← FastAPI (server.py = 1582 строки) + опц. NestJS
│   ├── server.py           ← 140+ include_router(), 628 endpoints в OpenAPI
│   ├── app/                ← 322 .py файла, 50+ доменных модулей
│   ├── seed_*.py           ← 9 seed-скриптов
│   ├── prod_readiness.py   ← rate-limit/idempotency/alerts/circuit-breaker
│   └── tests/              ← pytest backend-тесты
├── frontend/               ← Expo SDK 54 (mobile + web)
│   ├── app/                ← 153 .tsx экрана (expo-router file-based)
│   ├── src/                ← components, context, services, i18n, theme
│   └── app.json            ← name="frontend", scheme="frontend"
├── web-app/                ← Vite + React 18 + Tailwind (публичный лендинг)
│   └── src/                ← 94 .tsx экрана (НЕ запущен — отдельный target)
├── admin/                  ← Vite + React 18 + Tailwind (админка)
│   └── src/                ← 86 .tsx/.jsx экрана (НЕ запущен)
├── shared/domain/          ← TS contracts/validators/projections
├── memory/                 ← ~80 MD-файлов архитектурной памяти
├── docs/q1/                ← Q1-документация
└── audit/                  ← R3 reactivity audit reports
```

### Backend domains (50+ модулей)
- **identity:** `app/system/auth`, `auth_v2`, `auth_password_reset`, `two_factor` (TOTP)
- **marketplace:** `quick_request`, `matching_v2`, `pricing` (v1+v2 density), `packages`, `auction`, `service_marketplace`, `cities`, `partner_register`
- **geo:** `geo`, `geo/topology`, `geo/coverage_projection`, `ops_map`, `marketplace/clusters`
- **money:** `payments`, `escrow`, `billing`, `disputes`, `integrations/stripe_connect`, `payments/snapshot_checkout`, `payments/paypal`
- **inspector flow:** `auto_requests`, `inspector/cabinet`, `inspector/timeline`, `inspector/contact`, `inspector/offline_replay`, `inspector/journey_analytics`, `inspections/v2`
- **comms:** `chat`, `chat/canonical`, `service_chat`, `notifications/projector`, `notifications/customer_pipeline`, `postmark` webhook
- **intelligence:** `ml/predictor` (sklearn EWMA), `orchestrator/*` (cycle + pre-engagement + feedback + strategy optimizer), `market_playbooks`
- **car-selection:** `car_selection/*` (customer/admin/provider), `car_selection_thread`, `offer_packages`
- **vehicles:** `vehicles` (memory MVP), `vehicles/public_memory`, `vehicles/ingest`, `vehicles/refresh`, `vehicles/watchlist`, `market_searches`
- **trust:** `provider_trust`, `reputation`, `growth/reactivation`, `growth/nudges`, `growth/auto_money`
- **admin:** `admin/dashboard`, `admin/contact_audit`, `admin/control_tower`, `admin/forecast`, `admin/ops_alerts`, `admin/partner_verifications`, `admin/verification_queue`, `admin/stripe_settings`, `admin/workers`
- **ops:** `runtime_ledger`, `parsers` (mobile.de), `inspection/router`, `provider/onboarding`, `customer_continuity`, `customer_cognition`, `observatory`, `system/support_tickets`, `system/telemetry`, `system/realtime`

### Frontend domains (Expo, 153 экранов)
- **auth:** login/register/2fa/forgot-password/verify
- **onboarding:** city-select, partner-register
- **customer tabs:** home, auto-request, booking, quote, selection, profile
- **inspector cabinet:** dashboard, jobs, availability, payouts, performance, verification, security, settings
- **provider cabinet:** workspace, candidates, requests, earnings
- **marketplace:** services, packages, subscriptions
- **admin/operator/organization** разделы
- chat, messages, заметки, поддержка
- i18n: ru + en + de + es (по lexicon)

### MongoDB collections (83)
Ключевые: `users(6+)`, `accounts(1)`, `organizations(11)`, `services(12)`, `branches(11)`, `bookings(27)`, `car_requests(9)`, `inspection_jobs(9)`, `inspection_reports(13)`, `payments(7)`, `disputes(3)`, `reviews(65)`, `zones(15)`, `orchestrator_logs(116+)`, `governance_actions(87)`, `action_feedback(479)`, `audit_logs(30)`, `dedupe_buckets(131)`.

---

## 4. Smoke-результаты

| Тест | Команда | Результат |
|---|---|---|
| Health | `GET /api/health` | `{"status":"ok","db":"connected","nestjs":"disabled"}` ✅ |
| Cities | `GET /api/cities` | Berlin, Hamburg, Munich, Frankfurt + EU ✅ |
| Register | `POST /api/auth/register` | JWT + user object (role=customer) ✅ |
| Expo Web | `https://expo-dev-build-9.preview.emergentagent.com` | HTTP 200, welcome рендерится ✅ |
| Metro bundle | `Web Bundled 6603ms (1311 modules)` | без ошибок ✅ |

---

## 5. Что нашёл при аудите

### 🟢 Без BLOCKER'ов
В отличие от предыдущего аудита (E1 2026-05-27 v2), в этом релизе **синтаксические ошибки `t` already declared в `messages.tsx` и `organization/[id].tsx` уже исправлены** — Metro бандлится с первой попытки.

### 🟡 LOW — Redis offline
Backend стартует с `Redis unavailable (Error 111 connecting to 127.0.0.1:6379)` и переходит в NO-OP fallback. Влияет на rate-limit, sessions cache, orchestrator state — **money flows не блокирует**.

### 🟡 LOW — webpack errors в stale-логах
В предыдущих логах был остаток от CRA-style template (`src/index.css`, `border-border` Tailwind class). После рестарта чистый процесс — `expo start --web --port 3000` использует Metro, не webpack. Стало.

### 🟡 LOW — `tailwind.config.js` warning
Expo фронт **не использует Tailwind напрямую** (у него NativeWind/StyleSheet), но в дереве лежит admin/web-app конфиг — фон.

### 🟢 INFO
- TODO/FIXME в backend: **4** (некритично)
- ~80 MD-файлов в `/app/memory/` — sprint-логи, freeze-документы
- 15+ корневых аудит-документов от E1/E2 за разные даты

---

## 6. Чего не хватает до production

| Чего нет | Зачем нужно | Как добавить |
|---|---|---|
| Live Stripe Connect ключ | реальный escrow / payouts | `/api/admin/integrations` (зашифровано) + `STRIPE_CONNECT_ENABLED=1` |
| Postmark/SMTP key | транзакционные email | `ar_webhook_router` уже подключен — нужен ключ |
| Firebase `google-services.json` | Android push | пользовательский upload + native build |
| Redis (managed) | full rate-limit/sessions/orchestrator | `apt install redis-server` или managed |
| Vite web-app + admin preview | отдельный QA на 3 фронта | отдельные деплой-таргеты Emergent |
| Mongo backup cron | DR policy | см. `PRODUCTION_READINESS.md` §3 |

---

## 7. Архитектурная зрелость

**Это зрелый pre-production проект, не MVP.** В `memory/` ~80 MD-документов (фризы, sprint-логи, phase-планы 3A→9). Корневых аудитов уже 16 штук — это семнадцатый (первый от E2 v2).

**Назначение продукта:** Маркетплейс предпокупочной инспекции авто в Германии (Berlin/Hamburg/Munich/Frankfurt+, расширение на LV/LT/EE/BY/AT) — три роли: **customer** (заказчик), **inspector** (выезжает на осмотр), **provider** (мастерская/диллер).

**Замкнутая денежная петля:** marketplace → bids → escrow → work → chat → trust review → arbitration (disputes) → real Stripe payouts через Connect Express.

**Особенности:**
- Density-aware pricing v2 (учитывает плотность инспекторов в зоне)
- ML demand prediction (sklearn EWMA + behavioural signals)
- Orchestrator с pre-engagement + feedback loop + strategy optimizer
- Vehicle Memory System (temporal evolution, watchlist, saved searches)
- Inspector cognition layer (drafts, journey analytics, continuity ledger)
- Append-only thread в car-selection с offer-packages (immutable commercial)

---

## 8. Готовность к продолжению разработки

✅ **Готов к продолжению.** Все слои поднимаются, бэкенд отдаёт 628 endpoint'ов, фронт бандлится с первой попытки, БД заполнена seed-данными.

### Куда движемся дальше — варианты (выберите):

1. **E2E прогон ключевого потока** (`customer → request → matching → offer → payment(test) → inspection → report`) через `testing_agent_v3` — зафиксировать список реально работающих и сломанных user-stories.
2. **Поднять Redis** в pod, перезапустить backend → проверить, что orchestrator/rate-limit вышли в полноценный режим.
3. **Подключить web-app + admin** как отдельные deploy-таргеты (нужно: 2 preview URL от Emergent или local proxy через nginx).
4. **Получить live Stripe Connect + Postmark ключи** → провести €1 транзакцию end-to-end.
5. **Целевая доработка** — назовите конкретный user-flow (например, inspector cabinet до конца, или customer auto-request под Berlin live).

Жду, какое направление берём первым.
