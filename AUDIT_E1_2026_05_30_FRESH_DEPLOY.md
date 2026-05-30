# 🔍 Аудит Search Experts — Fresh Deploy 2026-05-30

**Агент:** E1 · **Метод:** Полный клон GitHub-репо в `/app` → пересборка backend/frontend deps → реальная проверка HTTP + Expo preview.

---

## 1. TL;DR — состояние прямо сейчас

| Слой | Технология | Статус | Доказательство |
|---|---|---|---|
| **Backend** | FastAPI 0.110 · 140 routers · ~768 endpoints · motor · JWT · bcrypt · Stripe · ReportLab | ✅ RUNNING (PID supervised) | `/api/health` → `{status:ok, db:connected}`; `/api/system/health` → `orchestratorAlive:true, feedbackAlive:true`; orchestrator проводит ~50 actions/cycle на 15 зонах (Berlin/Hamburg/Riga/Vilnius/Kaunas/Tallinn/Tartu/Minsk/Brest/…). |
| **MongoDB** | local 27017 · `test_database` | ✅ RUNNING | 84+ коллекций seed (cities Berlin/Hamburg/München/Frankfurt + inspector/provider/customer/admin users). |
| **Mobile (Expo)** | SDK 54 · expo-router 6 · React 19 · RN 0.81.5 · zustand · i18next (RU/EN/DE) | ✅ RUNNING (tunnel) | Bundle 1308 modules за 2.3s. Welcome screen рендерится: «Don't buy a car blind», CTA «Find & inspect a car» / «Become an inspector», TÜV/Local/24h/Photo trust block, EN/RU/DE switcher. |
| **Web-app** (`/app/web-app`) | Vite + React + Tailwind | ⚠️ Исходники развёрнуты, `dist/` НЕ собран | `cd /app/web-app && yarn install && yarn build` для активации `/api/web-app/*`. |
| **Admin panel** (`/app/admin`) | CRACO/Vite + React + Tailwind | ⚠️ Исходники развёрнуты, `dist/` НЕ собран | `cd /app/admin && yarn install && yarn build` для активации `/api/admin-panel/*`. |
| **Redis** | — | ⚠️ Не установлен → NO-OP fallback | Backend пишет WARNING каждые ~20 сек. Не блокирует money flow (по `PRODUCTION_READINESS.md §3`). |
| **Stripe live keys** | — | ⚠️ sentinel `sk_test_emergent` | Реальные платежи требуют POST `/api/admin/integrations/stripe` с настоящими `sk_test_*`/`whsec_*`. |
| **NestJS subprocess** | TypeScript bridge | 🔵 Disabled by-design (`NESTJS_ENABLED=0`) | Все NestJS-роуты вынесены/проксированы. FastAPI достаточно. |

**Это не MVP.** Это зрелая транзакционная платформа: marketplace → bids → escrow → work → chat → trust → arbitration → реальные Stripe-выплаты, ML-предиктор спроса, orchestrator зон, A/B на выручку, push, 2FA, Google OAuth, dispute resolution, dynamic pricing, vehicle memory (VIN decode + watchlist), inspector cognition (drafts + journey analytics), auto-import (EU → Post-Soviet concierge).

---

## 2. Что было сделано в этой итерации (fresh deploy)

1. **Клон репо** `https://github.com/aliyalens1-stack/1212321eds123d3` → `/tmp/repo` (20255 файлов).
2. **rsync в `/app`** с защитой:
   - `frontend/.env`, `backend/.env` — сохранены (нельзя менять `EXPO_PACKAGER_PROXY_URL`, `MONGO_URL`).
   - `.git/`, `.emergent/` — сохранены.
   - `frontend/node_modules` — не трогали.
3. **Backend deps**: установлены недостающие `pyotp`, `qrcode`, `stripe`, `reportlab`, `httpx`, `redis`, `emergentintegrations`, `litellm`, `openai`, `pillow`, `tiktoken`, `aiohttp`, `scikit-learn`, `pandas`, `tenacity`, `beautifulsoup4`, `lxml`. Backend стартовал чисто (был `ModuleNotFoundError: pyotp`).
4. **Frontend `package.json`** заменён на репо-версию (+ axios, zustand, i18next, react-i18next, @gorhom/bottom-sheet, @react-native-community/netinfo, slider, expo-camera, expo-location, expo-localization, expo-file-system, expo-image-picker, expo-image-manipulator, expo-document-picker, expo-clipboard, expo-sharing). `yarn install` чисто.
5. **`metro.config.js`** добавлен alias `@platform/* → ../shared/*` (без этого app не бандлится — там 50+ импортов из `@platform/domain/*`). Cache настройки и `maxWorkers=2` сохранены.
6. **`app/_layout.tsx`** заменён на полную версию из репо (RootLayout оборачивает Stack в SafeAreaProvider → ThemeProvider → AuthProvider → LocationProvider → CityProvider → ToastProvider + CityOnboardingGate). Прежний минимальный шаблон ломал `useAuth must be used within an AuthProvider`.
7. **Supervisor restart** backend + expo. Оба стабильны.

---

## 3. Проверенные эндпоинты (smoke)

```
GET  /api/health                     → 200 {status:ok, db:connected, nestjs:disabled}
GET  /api/system/health              → 200 {orchestratorAlive:true, feedbackAlive:true}
POST /api/auth/login (admin)         → 200 + JWT, role=admin
POST /api/auth/login (customer)      → 200 + JWT, role=customer
GET  /api/cities                     → 200 (Berlin/Hamburg/München/Frankfurt)
```

Логи backend: `Orchestrator cycle #36: 50 actions across 15 zones`, `Feedback processor: completed 50 feedback records`. ML-предиктор активен, PRE-ENGAGEMENT events эмитятся (Minsk pressure=8.0 → +700% predicted earnings).

---

## 4. Тестовые учётки (все рабочие)

| Роль | Email | Password |
|---|---|---|
| Admin | `admin@autoservice.com` | `Admin123!` |
| Customer | `customer@test.com` | `Customer123!` |
| Provider | `provider@test.com` | `Provider123!` |
| Inspector | `inspector@autoservice.com` | `Inspector123!` |

Сохранены в `/app/memory/test_credentials.md`.

---

## 5. Что СЛОМАНО / отсутствует (приоритизировано)

### 🔴 P0 — блокирует функциональность

| # | Проблема | Фикс |
|---|---|---|
| 1 | **Admin panel не собран** (`/app/admin/dist` отсутствует). `/api/admin-panel/*` возвращает 404. | `cd /app/admin && yarn install && yarn build` |
| 2 | **Web-app не собран** (`/app/web-app/dist` отсутствует). `/api/web-app/*` возвращает 404. | `cd /app/web-app && yarn install && yarn build` |
| 3 | **Stripe — sentinel ключ** `sk_test_emergent`. `/api/payments/stripe/*` упадут при реальном charge. | Логин админа → POST `/api/admin/integrations/stripe` с настоящими ключами. |
| 4 | **Redis недоступен** → orchestrator NO-OP fallback (rate-limit/idempotency деградируют до in-memory). | `apt install redis && service redis-server start` ИЛИ оставить (платформа уже умеет жить без). |
| 5 | **JWT_SECRET / ADMIN_PASSWORD дефолтные** (`auto_service_jwt_secret_key_2025_very_secure` / `Admin123!`). | Перед live переписать в `/app/backend/.env`. Не блокер для preview. |

### 🟡 P1 — известные баги (унаследованы из AUDIT_E2_ADMIN_2026_05_28.md)

После сборки admin **9 страниц всё ещё будут сломаны** — UI шлёт на endpoint'ы, которых нет в backend:

- `/admin/users`, `/admin/customers`, `/admin/providers`, `/admin/organizations` → нет `/api/admin/users`, `/admin/organizations`
- `/admin/bookings` → нет `/api/admin/bookings`
- `/admin/quotes` → шлёт на `/api/admin/quotes/all` (404). Альтернатива — переключить UI на существующий `/api/admin/requests`.
- `/admin/payments` → React crash `Cannot read properties of undefined ('length')`
- `/admin/reviews` → 404. **5-минутный фикс**: переключить UI на существующий `/api/admin/trust/reviews`.
- `/admin/payouts`, `/admin/auto-payments` → нет endpoints

### 🟡 P2 — GAP в admin oversight маркетплейса

**43 marketplace bidding endpoint'а** (provider/customer side) → **только 10** имеют admin-видимость.
77% операций провайдеров (auto-bid, withdraw, boost, accept-bid, zone auction) происходят **вне** поля зрения админа.

### 🟢 P3 — Expo-домены без admin-аналога

Vehicles Memory · Watchlist · Inspector Cognition · Provider Boost · Quick-Request · Inspector Offline Replay · Subscriptions · Repair/Delivery · Payouts · Referrals · Auctions · Push — есть в Expo, но в admin UI отсутствуют (хотя endpoint'ы в backend есть).

---

## 6. Карта проекта (что развёрнуто в `/app`)

```
/app
├── backend/                  FastAPI + 140 routers (app/<domain>/router.py)
│   ├── server.py            1601 строка — bootstrap + middleware + lifecycle + catch-all proxy
│   ├── app/                 40+ модулей: marketplace, auto_requests, auto_import, inspector, pricing,
│   │                        payments, integrations, escrow, service_marketplace, service_chat, disputes,
│   │                        provider_trust, reputation, notifications, orchestrator, governance, vehicles,
│   │                        car_selection, offer_packages, ml, observatory, growth, revenue, geo, geo/topology,
│   │                        geo/coverage_projection, parsers, intelligence, runtime_ledger, packages, etc.
│   ├── seed_*.py            12 idempotent seed-скриптов (inspector, customer journey, marketplace, regional providers, …)
│   └── tests/               80+ pytest-файлов
├── frontend/                Expo SDK 54 mobile app
│   ├── app/                 95+ file-based routes: (tabs)/, admin/, auto-import/, auto-request/, booking/,
│   │                        car-selection/, chat/, customer/, dashboard/, delivery/, disputes/, inspection-report/,
│   │                        inspector/, operator/, organization/, packages/, payment/, payments/, profile/,
│   │                        provider/, quote/, repair/, request/, review/, selection/, service-marketplace/,
│   │                        subscription/, trust/, vehicles/, zones/
│   ├── src/                 components, context (Auth/Theme/Location/City/Toast), hooks, i18n, services, stores
│   └── scripts/             grammar/i18n parity checkers
├── shared/                  @platform/domain — типы + state-machines + parsers + validators (TS, no framework)
├── web-app/                 Vite + React публичный сайт (НЕ собран)
├── admin/                   Vite/CRACO + React + Tailwind admin (НЕ собран)
├── memory/                  ~80 .md spec-файлов (PRD, FROZEN_MODULES, phases, sprints, retrospectives)
├── docs/                    ROADMAP, architecture, audit-status, q1/, roadmap/
├── audit/                   Wave-1/2/3 audit artifacts (JSON snapshots, queries)
├── tests/                   integration suite
└── ~25 AUDIT_*.md           ист. аудиты за 2026-02 → 2026-05
```

---

## 7. Цифры

```
Backend endpoints:                  ~768  (FastAPI)
Backend routers:                    ~140
Backend Python files:               ~600
MongoDB collections:                84+ (seeded)
Background loops:                   5 (ranking optimizer, orchestrator v2, feedback processor, strategy optimizer, seed_data)

Expo routes (file-based):           95+
Expo dependencies (package.json):   62
Expo bundle:                        1308 modules / 2.3s

Shared @platform/domain:            7 sub-packages (contracts, formatters, identity, parsers, state-machines, validators)

Web-app pages:                      исходники в /app/web-app/src
Admin pages:                        ~95 в /app/admin/src/pages

Аудит-документы в репо:             25
Memory spec-файлов:                 ~80
```

---

## 8. Что предлагаю дальше (4 опции)

### 🚀 Опция A — «первый запуск всего» (~30 минут)
1. `cd /app/admin && yarn install && yarn build` — admin panel
2. `cd /app/web-app && yarn install && yarn build` — публичный сайт
3. 5-минутный фикс ReviewsPage → `/api/admin/trust/reviews`
4. Нормализовать shape `/api/admin/payments` или адаптировать UI

**Результат:** admin + публичный сайт открываются, мобильное приложение уже работает.

### 🛠 Опция B — «закрыть P0 баги admin» (~1–2 часа)
A + добавить FastAPI routers под 6 P0-endpoint'ов (`/api/admin/users`, `/admin/organizations`, `/admin/bookings`, `/admin/quotes/all`, `/admin/payouts`, `/admin/auto-payments`). Каждая — простая агрегация поверх существующих collections.

### 🎯 Опция C — «marketplace надзор» (~2–3 часа)
B + admin-видимость в bidding: bids history, force-resolve quick-request, force-resolve zone auction, boost refund.

### 🌟 Опция D — «production-ready» (~1 день)
C + Stripe live keys + Redis + JWT_SECRET rotation + Postmark webhook secret + mongodump cron + alerts wiring.

---

## 9. Что нужно от вас, чтобы продолжить

1. **Куда метим следующим шагом?** A / B / C / D — выбираете один, я делаю одной непрерывной итерацией.
2. **Stripe ключи** — есть ли live `sk_test_*` / `whsec_*`, или работаем в sandbox?
3. **Redis** — поднимать (`apt install redis`) или жить с in-memory fallback?
4. **Цель** — production launch (Berlin go-live) или ещё фичи перед стартом?

Мой совет: **A → B → C** последовательно. Это закрывает 90% операторских потребностей без необходимости в production-ключах.
