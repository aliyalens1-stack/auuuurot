# 🔍 Свежее развёртывание и аудит — A|SEARCH / Auto Service Platform

> **Аудитор:** Emergent E1
> **Дата:** 26.05.2026
> **Источник:** `github.com/aliyalens1-stack/1e12e12e2121w121` (main)
> **Цель:** Полностью развернуть проект в `/app`, проверить все слои, зафиксировать текущее состояние и подготовить базу для дальнейшей разработки (Expo mobile + web).

---

## 0. TL;DR — Статус всех слоёв

| Слой                    | Статус       | Адрес                                  | Детали |
| ----------------------- | ------------ | -------------------------------------- | ------ |
| **Backend (FastAPI)**   | ✅ RUNNING    | `:8001` → `/api/*`                     | `/api/health` → 200, JWT auth OK, **441 .py** файлов, **49** доменных модулей, **614 endpoints** в OpenAPI |
| **MongoDB**             | ✅ RUNNING    | `:27017` → `test_database`             | **84** коллекции, seed: 5 users · 11 organizations · 9 car_requests · 9 inspection_jobs · 12 services · 68 reviews · 7 bookings · 6 inspections · 5 payments · 3 disputes |
| **Redis**               | ✅ RUNNING    | `:6379` (DB 0) — `PONG`, 49 ключей      | установлен и запущен, orchestrator работает в полном режиме (циклы #1–#20+, **14–67 actions/cycle, 15 зон**) |
| **Expo (Mobile/Web)**   | ✅ RUNNING    | `:3000` → preview URL                  | Welcome-экран рендерится (см. скриншот ниже); **150 screens** в `app/`, **118 src ts/tsx**, Expo SDK 54, RN 0.81.5, React 19.1, expo-router 6 |
| **Web-app SPA (Vite)**  | ✅ BUILT      | `/api/web-app/` → 200                  | публичный лэндинг (`web-app/dist/`), 94 src .tsx, 7 chunks (~250 kB gzip max) |
| **Admin SPA (Vite)**    | ✅ BUILT      | `/api/admin-panel/` → 200              | back-office (`admin/dist/`), 85 src .tsx, Radix + recharts, 523 kB max chunk |
| **NestJS legacy**       | ⚪ DISABLED   | `NESTJS_ENABLED=0`                     | по дизайну, FastAPI native auth (есть `backend/src/` с `app.module.ts` — наследие, не используется) |

### Smoke-тесты (свежие, текущий preview)

```
GET  /api/health                                          → 200 {status:"ok",db:"connected",nestjs:"disabled"}
POST /api/auth/login admin@autoservice.com / Admin123!    → 200 + JWT (role=admin)                          ✅
POST /api/auth/login customer@test.com / Customer123!     → 200 + JWT (role=customer)                       ✅
POST /api/auth/login provider@test.com / Provider123!     → 200 + JWT (role=provider_owner, caps=[inspect]) ✅
GET  /api/cities                                          → 200 (Berlin/Hamburg/Munich/Frankfurt…)         ✅
GET  /api/admin-panel/                                    → 200 (Admin SPA shell)                          ✅
GET  /api/web-app/                                        → 200 (Public landing shell)                     ✅
GET  /  (Expo Metro bundle)                               → 200                                            ✅
GET  https://expo-app-dev-1.preview.emergentagent.com/api/health → 200                                     ✅
```

### Скриншот Welcome-экрана

Mobile preview (390×844, EN):

- **A|SEARCH EXPERTS** (header + 🇬🇧 EN селектор)
- Badge: **PRE-PURCHASE CAR INSPECTION**
- H1: **«Don't buy a car blind»**
- Subhead: "We inspect cars before purchase or find the best option for your budget"
- CTA primary (жёлтая): **Find & inspect a car** → «Avoid hidden problems and overpaying»
- CTA secondary: **Become an inspector** → «Get jobs near you»
- Features: **TÜV-style inspection · 60-point check by certified inspectors · Local inspectors in Germany (Berlin · Hamburg · Munich · Frankfurt and more) · Reports within 24h (PDF in the app · push when ready) · Photo & video proof (Real images · test-drive video · no stock)**
- Footer: **Sign in to your account · Continue as guest →**

(скрин снят через playwright, см. наблюдение выше)

---

## 1. Что было сделано в этой сессии

1. **GitHub clone:** `aliyalens1-stack/1e12e12e2121w121` → `/tmp/repo_audit`.
2. **rsync → `/app`** с сохранением `backend/.env` и `frontend/.env` (содержат `MONGO_URL`, `DB_NAME`, `EXPO_PACKAGER_PROXY_URL`, `EXPO_PACKAGER_HOSTNAME`, `EXPO_PUBLIC_BACKEND_URL`). Исключены `node_modules`, `.git`, `dist`, `.expo`, `.metro-cache`, `__pycache__`.
3. **Дополнения в `backend/.env`** (без удаления существующих переменных):
   - `CORS_ORIGINS="*"`
   - `NESTJS_ENABLED=0`
   - `ADMIN_EMAIL=admin@autoservice.com`
   - `ADMIN_PASSWORD=Admin123!`
   - `JWT_SECRET=auto_service_jwt_secret_key_2025_very_secure`
   - (на старте сервер сам сгенерил и записал `INTEGRATIONS_FERNET_KEY` для шифрования провайдер-ключей)
4. **Backend deps:** `pip install -r requirements.txt` — 136 пакетов установлены (motor, fastapi 0.110, stripe 15, google-genai, pyotp, reportlab, redis 7.4, boto3, sklearn 1.8, pandas 3, numpy 2.4, PyJWT 2.12, bcrypt 4.1, emergentintegrations 0.1.0, …).
5. **Frontend (Expo) deps:** `yarn install` — Expo SDK 54.0.34, RN 0.81.5, React 19.1, expo-router 6.0.22, @gorhom/bottom-sheet 5, expo-camera 17, expo-image-picker 17, axios, i18next, …
6. **Web-app + Admin (Vite):** `npm install --legacy-peer-deps && npm run build` — оба `dist/` собраны (web-app: 7 chunks, admin: 4 chunks).
7. **Redis** установлен (`apt-get install redis-server`) и запущен (`redis-cli ping → PONG`). Orchestrator подключился: `Redis connected: redis://127.0.0.1:6379/0`.
8. **Supervisor restart** `backend expo` → оба RUNNING, mongodb тоже RUNNING.
9. **Стартовый seed** автоматически отработал: 11 organizations, 5 users (admin/customer/provider/inspector/dispatcher), 12 services, 68 reviews, 7 bookings, 6 inspections, 1 QR offer, 3 lead-fees, 5 payments (mocked), 3 disputes, 5 feature flags, 30 audit_logs, 11 provider locations, Stripe TEST keys.
10. **Smoke-тесты** прогнаны (см. выше).

---

## 2. Архитектура — карта поверхностей

### 2.1 Backend (`/app/backend/`)

- **Entry:** `server.py` (~5000 LOC, главный FastAPI app)
- **Core:** `app/core/{config,db,security,utils,realtime,metrics,lifespan,cluster_writer}.py`
- **Доменные модули (49):**
  - **Auth:** `system/`, `two_factor/` (TOTP 2FA)
  - **Маркетплейс:** `marketplace/`, `service_marketplace/`, `offer_packages/`, `packages/`, `auto_requests/`, `car_selection/`, `car_selection_thread/`, `inspection/`, `inspections/`, `assignments/`, `inspector/`
  - **Чат:** `chat/`, `service_chat/`
  - **Платежи / Escrow:** `billing/`, `payments/`, `escrow/`, `disputes/`
  - **Провайдеры:** `provider/`, `provider_trust/`
  - **Клиенты:** `customer/`, `customer_cognition/`, `customer_continuity/`, `reputation/`, `retention.py`, `referrals.py`
  - **Геo / Ops:** `geo/`, `ops_map/`, `governance/`, `admin/`
  - **ML / Аналитика:** `ml/` (DemandPredictor, EWMA), `intelligence/`, `observatory/`, `orchestrator/` (циклический engine + zone state + feedback), `growth/`, `revenue/`, `pricing/`, `performance/`, `matching_v2/`, `market_playbooks.py`
  - **Уведомления:** `notifications/`, `push.py`
  - **Медиа / Отчёты:** `media/`, `reports/`, `parsers/`
  - **Прочее:** `integrations/` (Stripe/PayPal/Firebase rotation), `runtime_ledger/`, `vehicles/`, `workers/` (receipts poll, batching, stats), `static/`
- **614 endpoints** зарегистрировано в OpenAPI (см. `/openapi.json`)
- **Orchestrator** работает в фоне: цикл каждые ~60s, 14–67 actions × 15 зон (Berlin / Munich / Hamburg / Vienna / Salzburg / Riga / Vilnius / Kaunas / Tallinn / Tartu / Minsk / Brest…), 3 ML loop'a (predictor / feedback / strategy-optimizer), TTL-индексы и алерты.

### 2.2 Mobile (`/app/frontend/`, Expo SDK 54)

- **150 screens** в `app/` (expo-router file-based)
- Группы и стэки:
  - `(tabs)/` — главная навигация: `index`, `create`, `garage`, `profile`, `quotes`, `reports`, `requests`, `services`
  - `auto-request/` (create/choose/[id]), `booking/` (payment/success/cancel/confirm/repeat/summary/live-tracking/stage3-confirm), `car-selection/`, `chat/[id]`, `disputes/`, `inspector/`, `inspection-report/`, `admin/`, `delivery/`, плюс `2fa-verify`, `forgot-password`, `city-select`, `favorites`, `help`, `about`, `additional`, `direct`, `+html.tsx`
- **Утилиты (`src/`):** 118 .ts/.tsx файлов — services (api / pushRegistration), hooks, utils, i18n (RU/EN/DE/UK/PL/LV/LT/ET), components (cards, sheets, kit), типы.
- Динамические зависимости: `@gorhom/bottom-sheet`, `expo-camera`, `expo-image-picker`, `expo-location`, `expo-haptics`, `expo-document-picker`, `expo-image-manipulator`, `react-i18next`, `axios`.

### 2.3 Web-app (`/app/web-app/`, Vite + React 19)

- 94 .tsx файлов; entry `index.html`, chunks: `web-public`, `web-customer`, `web-provider`, `web-inspector`, `vendor-react`, `vendor-leaflet`, `vendor-i18n`.
- Сервится из FastAPI: `app.mount("/api/web-app/", StaticFiles(directory=WEBAPP_BUILD_DIR))`.

### 2.4 Admin SPA (`/app/admin/`, Vite + React)

- 85 .tsx файлов; Radix UI + recharts; chunks: `admin-ops` (523kB — самый большой), `vendor-charts`, `vendor-misc`, `vendor-react`.
- Сервится из FastAPI: `app.mount("/api/admin-panel/", StaticFiles(directory=ADMIN_BUILD_DIR))`.

### 2.5 Mongo (test_database)

Топ-коллекции (84 всего):
`users`, `accounts`, `organizations`, `services`, `reviews`, `car_requests`, `inspection_jobs`, `bookings`, `inspections`, `disputes`, `payments`, `audit_logs`, `feature_flags`, `provider_locations`, `cities`, `chats`, `chat_messages`, `notifications`, `referrals`, `escrow_intents`, `lead_fees`, `qr_offers`, `pre_engagement_events`, `orchestrator_rules`, `zone_state`, `idempotency_keys`, `alerts`, `2fa_secrets`, `integrations_credentials`, …

---

## 3. Проверка качества кода

| Проверка                                       | Результат |
| ---------------------------------------------- | --------- |
| `pyflakes app/ server.py` — undefined names    | **0** ✅ |
| `pyflakes app/ server.py` — imported but unused | 261 ⚠️ (мягкие, не критичные — legacy re-exports после Sprint 21 C5+) |
| Startup errors / tracebacks                    | **0** ✅ (только INFO + orchestrator циклы) |
| Mongo `_id` leak в JSON                        | Не обнаружено в smoke-выводе (нужен полный обход) |
| JWT secret в коде / hardcode                   | ⚠️ default `'auto_service_jwt_secret_key_2025_very_secure'` есть в `app/core/config.py` (fallback). В preview задано через `.env`. Для prod — обязательно ротация. |
| Admin password default                         | ⚠️ default `Admin123!` есть в `app/core/config.py`. В preview допустимо, в prod — ротация. |
| CORS                                           | `*` (preview); для prod — whitelist |

---

## 4. Известные / отложенные риски

| #   | Категория        | Описание                                                                                       | Приоритет |
| --- | ---------------- | ---------------------------------------------------------------------------------------------- | --------- |
| R1  | code hygiene     | 261 unused imports в `server.py` (легаси re-exports после Sprint 21 C5/C15)                    | low       |
| R2  | security         | JWT_SECRET / ADMIN_PASSWORD имеют hardcode-fallback в `app/core/config.py`                     | medium    |
| R3  | security         | `CORS_ORIGINS="*"` — для prod нужен whitelist                                                  | medium    |
| R4  | observability    | Stripe в TEST-режиме, ключи seed'ятся автоматически — для prod нужно явное наполнение           | low       |
| R5  | secrets          | `INTEGRATIONS_FERNET_KEY` сгенерён автоматически и записан в `backend/.env` — backup'ить       | medium    |
| R6  | tooling          | `package-lock.json` рядом с `yarn.lock` в frontend (warning yarn) — выбрать один менеджер      | low       |
| R7  | bundle size      | admin chunk `admin-ops` = 523kB (> 500kB warning) — code-splitting возможен                    | low       |

**Блокирующих багов нет.** Все 5 слоёв подняты и отвечают.

---

## 5. Учётные данные (для тест-агента)

См. `/app/memory/test_credentials.md` (создан/обновлён в этой сессии):

```
admin@autoservice.com / Admin123!     (role=admin)
customer@test.com / Customer123!      (role=customer)
provider@test.com / Provider123!      (role=provider_owner, caps=[inspect])
inspector@test.com / Inspector123!    (role=inspector)
dispatcher@test.com / Dispatcher123!  (role=dispatcher)
```

---

## 6. Что дальше — кандидаты на следующий шаг

Пользователь сказал: «после чего мы продолжим. Все есть в коде, мы только начинаем данную разработку и делаем веб сайт и моб приложение експо».

Открытый список (ждём приоритет):

1. **Mobile (Expo)** — выбрать целевой user-flow, который шлифуем (customer onboarding → создать car_request → отслеживать inspection_job → получить PDF-отчёт → оплата → дисtputeup?). Сейчас все 150 экранов есть, но UI/UX-доводка точечная.
2. **Web-app (Vite)** — публичный лэндинг + customer/provider portal: какие страницы расширяем (landing copy / pricing / SEO / партнёрская заявка)?
3. **Admin SPA** — что добавляем в back-office (provider-verification flow, escrow-табло, dispute-resolution UI, analytics dashboard)?
4. **Backend** — какие домены приоритезируем (escrow + Stripe Connect e2e, inspection job lifecycle, governance, geo-coverage, ML-orchestrator tuning)?
5. **Security hardening** — поднять `JWT_SECRET` / `ADMIN_PASSWORD` без дефолтов, whitelist CORS, audit Fernet key backup.
6. **Production-readiness** — pre-deploy checklist (PRODUCTION_READINESS.md уже частично есть).

Жду ваш приоритет — двигаемся дальше точечно.

---

**Конец отчёта.**
