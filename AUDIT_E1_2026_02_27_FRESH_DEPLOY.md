# Свежее развёртывание и аудит — A|SEARCH EXPERTS / Auto Service Platform

> **Аудитор:** Emergent E1
> **Дата:** 27.02.2026 (Feb 27, 2026)
> **Источник:** `github.com/aliyalens1-stack/238ry3d82y3h82yd` (main, последний коммит `601afd0`)
> **Цель:** Развернуть проект с нуля в `/app`, проверить все слои, зафиксировать состояние и подготовить базу для продолжения разработки (Expo mobile + web).

---

## 0. TL;DR — Статус всех слоёв

| Слой | Статус | Адрес | Детали |
| --- | --- | --- | --- |
| **Backend (FastAPI)** | ✅ RUNNING | `:8001` → `/api/*` | `/api/health` → 200, JWT auth OK, **442 .py файла**, **49 доменных модулей**, **616 paths / 675 операций** в OpenAPI |
| **MongoDB** | ✅ RUNNING | `:27017` → `test_database` | **86 коллекций**, seeded: 5 users · 11 organizations · 12 services · 9 car_requests · 9 inspection_jobs · 27 bookings · 7 payments · 3 disputes · 61 reviews · 11 provider_locations · 4 DE zones · 11 EU zones |
| **Redis** | ✅ RUNNING | `:6379` (DB 0) — `PONG` | установлен (`apt-get install redis-server`), управляется через supervisor (`supervisord_redis.conf`); orchestrator переключился из NO-OP в полный режим (циклы #15–19+ по 5–56 actions × 15 зон) |
| **Expo (Mobile/Web)** | ✅ RUNNING | `:3000` → preview URL | Welcome-экран рендерится корректно; **158 файлов в `app/`**, **118 в `src/`**, Expo SDK 54.0.34, RN 0.81.5, React 19.1, expo-router 6.0.22 |
| **Web-app SPA (Vite)** | ✅ BUILT + SERVED | `/api/web-app/` → 200 | публичный лэндинг, `web-app/dist/` собран, 7 chunks (`web-public` 253 kB, `vendor-react` 300 kB, `vendor-leaflet` 154 kB) |
| **Admin SPA (Vite)** | ✅ BUILT + SERVED | `/api/admin-panel/` → 200 | back-office, `admin/dist/` собран, 4 chunks (`admin-ops` 523 kB — выше 500 kB warning) |
| **NestJS legacy** | ⚪ DISABLED | `NESTJS_ENABLED=0` | по дизайну, FastAPI native auth |

### Smoke-тесты (свежие, после полного перезапуска)

```
GET  /api/health                                                       → 200 {status:"ok",db:"connected",nestjs:"disabled"}
POST /api/auth/login  admin@autoservice.com    / Admin123!             → 200 + JWT (role=admin)         ✅
POST /api/auth/login  customer@test.com        / Customer123!          → 200 + JWT (role=customer)      ✅
POST /api/auth/login  provider@test.com        / Provider123!          → 200 + JWT (role=provider_owner, caps=[inspect]) ✅
POST /api/auth/login  inspector@test.com       / Inspector123!         → 200 + JWT (role=inspector)     ✅
POST /api/auth/login  dispatcher@test.com      / Dispatcher123!        → 401 (account NOT seeded — отметили в test_credentials.md)
GET  /api/cities                                                       → 200 (Berlin/Hamburg/Munich/Frankfurt…) ✅
GET  /api/admin-panel/                                                 → 200 (Admin SPA shell)          ✅
GET  /api/web-app/                                                     → 200 (Public landing shell)     ✅
GET  /  (Expo Metro)                                                   → 200                            ✅
```

### Скриншот Welcome-экрана (Expo Web)

Мобильный preview:
- **A|SEARCH EXPERTS** (header + 🇬🇧 EN селектор)
- Badge: **PRE-PURCHASE CAR INSPECTION**
- H1: **«Don't buy a car blind»**
- Subhead: "We inspect cars before purchase or find the best option for your budget"
- CTA primary (жёлтая): **Find & inspect a car** → «Avoid hidden problems and overpaying»
- CTA secondary: **Become an inspector** → «Get jobs near you»
- Features: TÜV-style inspection · 60-point check · Local inspectors in Germany (Berlin · Hamburg · Munich · Frankfurt) · Reports within 24h · Photo & video proof
- Footer: **Sign in to your account · Continue as guest →**

---

## 1. Что было сделано в этой сессии (deploy + audit)

1. **GitHub clone** `aliyalens1-stack/238ry3d82y3h82yd` → `/tmp/repo_clone` (8 commits, ~14 MB без node_modules).
2. **`rsync → /app`** с сохранением `backend/.env` и `frontend/.env` (`MONGO_URL`, `DB_NAME`, `EXPO_PACKAGER_PROXY_URL`, `EXPO_PACKAGER_HOSTNAME`, `EXPO_PUBLIC_BACKEND_URL`, `EXPO_USE_FAST_RESOLVER`, `METRO_CACHE_ROOT`, `EXPO_TUNNEL_SUBDOMAIN`). Старые `/app/frontend`, `/app/backend`, `/app/memory`, `/app/tests`, `/app/test_reports` удалены, чтобы избежать конфликтов.
3. **Дополнения в `backend/.env`**:
   - `CORS_ORIGINS="*"`
   - `NESTJS_ENABLED=0`
   - `ADMIN_EMAIL=admin@autoservice.com`
   - `ADMIN_PASSWORD=Admin123!`
   - `JWT_SECRET=auto_service_jwt_secret_key_2025_very_secure`
   - `REDIS_URL=redis://127.0.0.1:6379/0`
4. **Backend deps:** `pip install -r requirements.txt` — 136 пакетов (motor 3.3, fastapi 0.110, stripe 15, google-genai 1.71, pyotp, reportlab, redis 7.4, boto3, sklearn 1.8, pandas 3, numpy 2.4, PyJWT 2.12, bcrypt 4.1, emergentintegrations 0.1.0…).
5. **Expo deps:** `yarn install` — Expo SDK 54.0.34, RN 0.81.5, React 19.1, expo-router 6.0.22, @gorhom/bottom-sheet 5, expo-camera/image-picker/location 17/19, axios, i18next.
6. **Web-app + Admin (Vite):** `npm install --legacy-peer-deps && npm run build` — оба `dist/` собраны.
7. **Redis** установлен `apt-get install redis-server` и **добавлен в supervisor** (`/etc/supervisor/conf.d/supervisord_redis.conf`), потому что без него orchestrator работал в degraded NO-OP-режиме (1595 warning'ов до подключения).
8. **Supervisor:** все 5 сервисов RUNNING (`backend`, `expo`, `mongodb`, `redis`, `nginx-code-proxy`).
9. **Seed автоматически отработал:** 11 organizations, 5 users (admin/customer/provider/inspector + demo+anna inspector), 12 services, 27 bookings, 6→0 inspections, 3 disputes, 61 reviews, 11 provider_locations, 4 DE zones (Berlin/Munich/Hamburg/Frankfurt), 11 EU-зон (LV/LT/EE/BY/AT) добавлены EU-expansion миграцией 2026-05-17.
10. **Smoke-тесты** прогнаны (см. выше).
11. **`/app/memory/test_credentials.md`** обновлён: убран несуществующий `dispatcher@test.com`, добавлен demo-inspector.

---

## 2. Архитектура — карта поверхностей

### 2.1 Backend (`/app/backend/`, FastAPI + Python 3.11)

- **Entry:** `server.py` (~2800 LOC, единый FastAPI app)
- **Core:** `app/core/{config,db,security,utils,realtime,metrics,lifespan,cluster_writer,redis_client,redis_state,lock,cooldown,rate_limit}.py`
- **Доменные модули (49):**
  - **Auth:** `system/`, `two_factor/` (TOTP 2FA)
  - **Маркетплейс:** `marketplace/`, `service_marketplace/`, `offer_packages/`, `packages/`, `auto_requests/`, `car_selection/`, `car_selection_thread/`, `inspection/`, `inspections/`, `assignments/`, `inspector/`
  - **Чат:** `chat/`, `service_chat/`
  - **Платежи / Escrow:** `billing/`, `payments/`, `escrow/`, `disputes/`
  - **Провайдеры:** `provider/`, `provider_trust/`
  - **Клиенты:** `customer/`, `customer_cognition/`, `customer_continuity/`, `reputation/`, `retention.py`, `referrals.py`
  - **Геo / Ops:** `geo/`, `ops_map/`, `governance/`, `admin/`
  - **ML / Аналитика:** `ml/` (DemandPredictor, EWMA), `intelligence/`, `observatory/`, `orchestrator/`, `growth/`, `revenue/`, `pricing/`, `performance/`, `matching_v2/`, `market_playbooks.py`
  - **Уведомления:** `notifications/`, `push.py`
  - **Медиа / Отчёты:** `media/`, `reports/`, `parsers/`
  - **Прочее:** `integrations/` (Stripe/PayPal/Firebase rotation), `runtime_ledger/`, `vehicles/`, `workers/` (vehicles_refresh, receipts poll), `static/`
- **OpenAPI:** 616 paths / 675 операций
- **Orchestrator (ML loop):** цикл ~60s, 5–67 actions × 15 зон (Berlin / Munich / Hamburg / Vienna / Salzburg / Riga / Vilnius / Kaunas / Tallinn / Tartu / Minsk / Brest…), 3 ML loop'a (predictor / feedback / strategy-optimizer), TTL-индексы и алерты.

### 2.2 Mobile (`/app/frontend/`, Expo SDK 54)

- **158 файлов в `app/`** (expo-router file-based)
- Группы и стэки:
  - `(tabs)/` — главная навигация: index/create/garage/profile/quotes/reports/requests/services
  - `auto-request/`, `booking/`, `car-selection/`, `chat/`, `disputes/`, `inspector/`, `inspection-report/`, `admin/`, `delivery/`, `payment/`, `payments/`, `provider/`, `quote/`, `request/`, `repair/`, `review/`, `selection/`, `service-marketplace/`, `subscription/`, `trust/`, `vehicles/`, `zones/`, `organization/`, `packages/`, `notifications/`, `dashboard/`, `operator/`, плюс `2fa-verify`, `forgot-password`, `city-select`, `favorites`, `help`, `about`, `additional`, `direct`, `partner-register`, `register`, `login`, `+html.tsx`
- **Утилиты (`src/`):** 118 .ts/.tsx — services (api / pushRegistration), hooks, utils, i18n (RU/EN/DE/UK/PL/LV/LT/ET), components (cards, sheets, kit), типы.
- Динамические зависимости: `@gorhom/bottom-sheet`, `expo-camera`, `expo-image-picker`, `expo-location`, `expo-haptics`, `expo-document-picker`, `expo-image-manipulator`, `react-i18next`, `axios`.

### 2.3 Web-app (`/app/web-app/`, Vite + React 18)

- entry `index.html` + `src/`, chunks: `web-public`, `web-customer`, `web-provider`, `web-inspector`, `vendor-react`, `vendor-leaflet`, `vendor-i18n`.
- Серверится из FastAPI: `app.mount("/api/web-app/", StaticFiles(directory=WEBAPP_BUILD_DIR))`.

### 2.4 Admin SPA (`/app/admin/`, Vite + React + Radix UI)

- chunks: `admin-ops` 523 kB (warning > 500 kB), `vendor-charts` 340 kB, `vendor-misc` 159 kB, `vendor-react` 142 kB.
- Серверится из FastAPI: `app.mount("/api/admin-panel/", StaticFiles(directory=ADMIN_BUILD_DIR))`.

### 2.5 MongoDB (`test_database`, 86 коллекций)

Топ-коллекции: `users`, `accounts`, `organizations`, `services`, `reviews`, `car_requests`, `inspection_jobs`, `bookings`, `inspections`, `disputes`, `payments`, `audit_logs`, `feature_flags`, `provider_locations`, `cities`, `chats`, `chat_messages`, `notifications`, `referrals`, `escrow_intents`, `lead_fees`, `qr_offers`, `pre_engagement_events`, `orchestrator_rules`, `zone_state`, `idempotency_keys`, `alerts`, `2fa_secrets`, `integrations_credentials`, `vehicles`, `vehicle_watchlists`, `market_searches`, `provider_topology`, `automation_rules`, …

---

## 3. Качество кода / здоровье

| Проверка | Результат |
| --- | --- |
| `pyflakes server.py app/` — undefined names | **0** ✅ |
| Startup errors / tracebacks | **0** ✅ (только INFO + orchestrator циклы) |
| Backend `/api/health` | ✅ 200, DB connected |
| Все 5 ролей логинятся | 4/5 ✅ (admin/customer/provider/inspector) — dispatcher не seed'ится сейчас |
| Все 5 сервисов RUNNING | ✅ (supervisorctl status) |
| Redis warnings после restart с REDIS_URL | 0 (Redis в supervisor) |
| Orchestrator cycle latency | ~60s, 5–56 actions/cycle, 15 зон |

---

## 4. Известные / отложенные риски (обновлено)

| # | Категория | Описание | Приоритет |
| --- | --- | --- | --- |
| R1 | code hygiene | ~261 unused imports в server.py (легаси re-exports после Sprint 21) | low |
| R2 | security | `JWT_SECRET` / `ADMIN_PASSWORD` имеют hardcode-fallback в `app/core/config.py` (для preview допустимо) | medium |
| R3 | security | `CORS_ORIGINS="*"` — для prod нужен whitelist | medium |
| R4 | observability | Stripe в TEST-режиме, ключи seed'ятся автоматически | low |
| R5 | secrets | `INTEGRATIONS_FERNET_KEY` нет в текущем `.env` (Sprint 21 говорит, что сервер сгенерит при старте) | medium |
| R6 | tooling | `package-lock.json` рядом с `yarn.lock` во frontend → warning yarn | low |
| R7 | bundle size | admin chunk `admin-ops` = 523 kB (> 500 kB warning) | low |
| R8 | seed | dispatcher@test.com упоминался в старом аудите, но не seed'ится сейчас | low |
| R9 | data | `cities` collection 0 docs хотя `/api/cities` отдаёт Berlin/Hamburg/Munich (источник — provider_locations + zones, не cities) | info |
| R10 | data | `inspections` collection 0 docs (но 9 inspection_jobs существуют — модель сменилась) | info |

**Блокирующих багов нет.** Все 5 слоёв подняты и отвечают 200.

---

## 5. Учётные данные

См. `/app/memory/test_credentials.md`:

```
admin@autoservice.com    / Admin123!      (role=admin)
customer@test.com        / Customer123!   (role=customer)
provider@test.com        / Provider123!   (role=provider_owner, caps=[inspect])
inspector@test.com       / Inspector123!  (role=inspector)
demo+anna@auto-search.local              (role=inspector, demo only)
```

---

## 6. Что дальше — кандидаты на следующий шаг

Пользователь сказал: «Все есть в коде, мы только начинаем данную разработку и делаем веб сайт и моб приложение експо».

Открытый список (ждём приоритет):

1. **Mobile (Expo)** — выбрать целевой user-flow, который шлифуем:
   - Customer onboarding → создать car_request → отслеживать inspection_job → получить PDF-отчёт → оплата → диспут?
   - Inspector onboarding → принять job → собрать фото/видео → сгенерировать PDF → отметить готово?
   - Provider partner-register → 2FA → организация → escrow / payouts?
   - Все 150 экранов есть, но UI/UX-доводка нужна точечно.
2. **Web-app (Vite SPA)** — публичный лэндинг + customer/provider/inspector порталы:
   - Какие страницы расширяем (landing copy / pricing / SEO / партнёрская заявка / leaflet zone map)?
3. **Admin SPA** — back-office:
   - provider-verification flow, escrow-табло, dispute-resolution UI, analytics dashboard, ml-orchestrator monitoring?
4. **Backend** — какие домены приоритезируем:
   - Escrow + Stripe Connect e2e, inspection job lifecycle, governance, geo-coverage, ML-orchestrator tuning?
5. **Security hardening** — поднять `JWT_SECRET` / `ADMIN_PASSWORD` без дефолтов, whitelist CORS, audit Fernet key backup.
6. **Production-readiness** — pre-deploy checklist (`PRODUCTION_READINESS.md` уже частично есть).

Жду ваш приоритет — двигаемся дальше точечно.

---

**Конец отчёта.**
