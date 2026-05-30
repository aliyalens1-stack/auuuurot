# 🔍 Полный аудит проекта — Search Experts (A|SEARCH)

**Дата:** 2026-05-29
**Агент:** E1
**Метод:** Fresh deploy из GitHub (https://github.com/aliyalens1-stack/gd2udg3du2guf3) → инвентаризация исходников → реальные HTTP-вызовы → загрузка Expo preview.
**Стартовое состояние:** `/app` содержал пустой Expo-шаблон; репозиторий вытянут и развёрнут поверх.

---

## 1. TL;DR — что мы реально имеем

**Search Experts** — это **зрелая транзакционная платформа** для предпокупочной инспекции авто в Германии (Berlin / Hamburg / Munich / Frankfurt) с тремя клиентами на едином FastAPI-бэкенде:

| Клиент | Технология | Назначение | Статус |
|---|---|---|---|
| **Mobile Expo app** | Expo SDK 54 · expo-router 6 · React 19 · RN 0.81.5 · i18next (RU/EN/DE) · zustand 5 | Customer + Inspector + Provider | ✅ **Бандлится и грузится** (1315 модулей, превью открывается) |
| **Web app** (`/app/web-app`) | Vite + React + Tailwind | Публичный сайт + marketing | ⚠️ **Не собран** (`dist/` отсутствует) |
| **Admin panel** (`/app/admin`) | CRACO + React + Vite | Operational dashboard | ⚠️ **Не собран** (`dist/` отсутствует) |
| **Backend** | FastAPI · 768 endpoints · 140 routers · motor/pymongo · JWT · bcrypt · Stripe · ReportLab PDF | Единый API | ✅ **Работает**, `/api/health` 200, БД 84 коллекции |

**Доменная зрелость:** marketplace → bids → escrow → work → chat → trust → arbitration → реальные Stripe-выплаты. ML-предиктор спроса, орчестратор зон, A/B эксперименты на выручку, push-уведомления, 2FA, OAuth-Google, dispute resolution, dynamic pricing с tier-надбавками за расстояние, vehicle memory system (с VIN decode + watchlist), inspector cognition (drafts + journey analytics + report cognition), auto-import (concierge EU → Post-Soviet).

**Это не MVP.** Это **operating transactional system**, заморозившая ~21+ спринтов разработки. Документация (`PRODUCTION_READINESS.md`) описывает live-checklist для Stripe Connect, mongodump-стратегию, incident playbook.

---

## 2. Что развёрнуто и работает прямо сейчас

### 2.1 Backend (FastAPI)
```
✅ uvicorn server:app — supervisord:backend RUNNING (PID 902)
✅ MongoDB — 84 коллекции, 27017
✅ /api/health → 200 OK, db=connected, nestjs=disabled
✅ /api/system/health → orchestratorAlive=true, feedbackAlive=true
✅ /api/auth/login (4 учётки — admin/customer/provider/inspector) — все логинятся
✅ /api/marketplace/feed, /api/cities (Berlin/Hamburg/München/Frankfurt seeded), /api/inspector/analytics/me, /api/admin/dashboard
✅ Orchestrator cycle: 66 actions across 15 zones (Berlin/Hamburg/Riga/Vilnius/Kaunas/Tallinn/Tartu/Minsk/Brest/…)
✅ PRE-ENGAGEMENT engine triggers по zones с pressure > 1.5
⚠️ Redis НЕ установлен → orchestrator работает в NO-OP fallback (не блокер для money flows; warning в логе)
⚠️ NestJS subprocess отключён (NESTJS_ENABLED=0) — это by-design, FastAPI достаточно
⚠️ Stripe — sentinel test-ключ `sk_test_emergent`, реальные платежи НЕ пройдут до загрузки настоящих ключей через `/api/admin/integrations`
```

### 2.2 Mobile Expo App
```
✅ expo start --tunnel --port 3000 — supervisord:expo RUNNING (PID 1147)
✅ Tunnel ready (ngrok), Metro Bundler bundle 3068ms / 1315 modules
✅ Web preview открывается на https://mobile-app-dev-151.preview.emergentagent.com
✅ Welcome screen рендерится: brand "SEARCH EXPERTS", hero "Don't buy a car blind",
   2 CTA (Find & inspect a car / Become an inspector), trust block с TÜV/Local/24h/Photo proof,
   i18n работает (EN активен, есть DE/RU/EN switcher)
✅ Routes: 95+ screens в app/, file-based routing через expo-router 6
   Покрытые домены: tabs/, admin/, auto-import/, auto-request/, booking/, car-selection/,
   chat/, customer/, dashboard/, delivery/, disputes/, inspection-report/, inspector/,
   operator/, organization/, packages/, payment/, payments/, profile/, provider/, quote/,
   repair/, request/, review/, selection/, service-marketplace/, subscription/, trust/,
   vehicles/, zones/
✅ CityOnboardingGate работает: при первом запуске → /city-select, потом → /(tabs)
```

### 2.3 Тестовые учётки (все работают)

| Роль | Email | Password |
|---|---|---|
| Admin | `admin@autoservice.com` | `Admin123!` |
| Customer | `customer@test.com` | `Customer123!` |
| Provider | `provider@test.com` | `Provider123!` |
| Inspector | `inspector@autoservice.com` | `Inspector123!` (пересеян `seed_inspector.py`) |

Сохранены в `/app/memory/test_credentials.md`.

---

## 3. Карта бэкенд-доменов (768 endpoint'ов в 21 sprint'е)

| Sprint / Слой | Модуль | Endpoint count | Назначение |
|---|---|---|---|
| **Core** | `app/system/{auth,health,system,realtime,telemetry,compat,support_tickets}` | ~30 | JWT auth, 2FA, healthchecks, system logs, support tickets |
| **Marketplace** | `app/marketplace/{providers,matching,zones,quick_request,cities,partner_register,auction,clusters}` | ~70 | Public marketplace feed, quick-request, провайдер-онбординг, zone resolve, density-aware matching |
| **Auto Requests** | `app/auto_requests/{customer,inspector,admin,marketplace,media,candidates,job_media,inspector_stats,inspector_profile}` | ~60 | Customer car_requests + N inspection_jobs (по городам), media uploads, candidates pipeline |
| **Auto Import** | `app/auto_import/{customer,admin,service}` | ~16 | Concierge EU → Post-Soviet car import (отдельный domain от marketplace) |
| **Inspector Cabinet** | `app/inspector/{cabinet,timeline,contact,offline_replay,journey_analytics}` | ~25 | Dashboard, profile PATCH, archive, timeline, contact unlock, offline R2 audit, journey funnel |
| **Inspections v2** | `app/inspections/{v2,timeline,report}` | ~20 | Section-based reports with per-item media + PDF generation |
| **Car Selection** | `app/car_selection/{customer,admin,provider}` + `car_selection_thread/*` + `offer_packages/*` | ~30 | Advisory подбор авто, thread, immutable offer packages |
| **Pricing** | `app/pricing/{router,projection_router,projection_v2_router,customer_quote_router}` | ~20 | Dynamic pricing, distance tier surcharge, density-aware v2, customer-facing quote freeze |
| **Payments** | `app/payments/{router,checkout_simple,snapshot_checkout,router_paypal}` | ~25 | Stripe Checkout, snapshot-bound checkout, PayPal credits |
| **Stripe Connect** | `app/integrations/{router_connect,router_stripe,router_admin_integrations,stripe_connect_service}` | ~20 | Express onboarding, escrow PaymentIntent → Transfer, refunds, webhooks |
| **Escrow / Service Marketplace** | `app/escrow/*` + `app/service_marketplace/*` + `app/service_chat/*` | ~50 | service_payments, subscriptions, 9-category unified exchange, real-time chat |
| **Trust + Disputes** | `app/provider_trust/*` + `app/disputes/*` | ~15 | Blind-reveal reviews, provider reputation, dispute timeline + arbitration |
| **Reputation** | `app/reputation/*` | ~5 | Inspector reputation score + history + recompute |
| **Verification** | `app/admin/verification_queue` + 2FA | ~10 | Identity + professional verification queue |
| **Notifications** | `app/notifications/{projector,customer_pipeline,webhooks/postmark}` + `app/push.py` | ~15 | Polling-based notifications, Postmark bounce webhook, Expo push devices |
| **Orchestrator** | `app/orchestrator/{cycle,pre_engagement,feedback,actions,cooldown,router,runner}` | ~15 | Auto-reaction engine, strategy optimizer, feedback loop, ML hydration |
| **Governance** | `app/governance/*` (37 endpoints) | 37 | Demand push, provider behavior, flow control, demand action chains, A/B experiments, monetization, zone admin |
| **Vehicles Memory** | `app/vehicles/{router,public_memory,ingest,refresh,watchlist,market_searches}` | ~25 | Vehicle as memory system, VIN decode, listing ingest, temporal snapshots, saved searches |
| **Intelligence/ML** | `app/ml/predictor` + `app/intelligence/router` | ~5 | Demand prediction (sklearn), draft intelligence engine |
| **Operator Observatory** | `app/observatory` + `app/customer_continuity` + `app/customer_cognition` | ~10 | Restrained cognition surfaces (manual refresh) |
| **Growth** | `app/growth/{reactivation,nudges,auto_money}` + `app/retention.py` + `app/referrals.py` | ~20 | Reactivation, smart nudges, auto-money mode, referrals |
| **Revenue/A/B** | `app/revenue/*` + `app/marketplace/auction` + `app/billing/*` | ~25 | Auctions per zone, revenue dashboard, billing catalog, boost packages |
| **Geo** | `app/geo/{router,topology,coverage_projection}` | ~15 | Countries + cities + inspector topology, provider radius, coverage density |
| **Parsers** | `app/parsers/router` | ~3 | mobile.de car-link parser |

**Background loops, запускаемые в lifespan:**
- `provider_ranking_optimizer_loop` (ranking re-rank)
- `orchestrator_engine_loop_v2` (zone state engine + feedback)
- `feedback_processor_loop` (effectiveness calc)
- `strategy_optimizer_loop` (weight recalc)
- `seed_data` (idempotent first-run)

---

## 4. Карта фронтенда (Expo app)

### 4.1 Структура `/app/frontend/app/` (file-based routes)
```
(tabs)/                — 5 нижних табов
admin/                 — admin-deep-link surfaces (coverage, partner-verifications)
auto-import/           — Concierge import flow (multi-step)
auto-request/          — Quick request scenario picker + create
booking/               — Booking detail / confirmation
car-selection/         — Customer advisory flow
chat/                  — Customer ↔ provider, customer ↔ support
customer/              — Request, inspection continuity/cognition
dashboard/             — Provider/inspector dashboards
delivery/              — Repair + delivery flow (placeholder)
disputes/              — Dispute open/list/detail
inspection-report/     — Customer-facing PDF viewer + share
inspector/             — Inspector cabinet (jobs, archive, profile, verification, exposures, analytics)
operator/              — Cognition observatory
organization/          — Multi-account org switcher
packages/              — Credits-based packages (1/3/5 inspections)
payment/, payments/    — Stripe Checkout + status surfaces
profile/               — User profile + settings + 2FA
provider/              — Onboarding, workbench, earnings-clarity, intelligence, boost-packages, Stripe Connect onboarding, urgent-match
quote/                 — Customer quote creation
repair/                — Repair sub-flow
request/, review/      — Request + post-escrow review
selection/             — Selection sub-flow
service-marketplace/   — Unified 9-category exchange
subscription/          — Recurring subscriptions
trust/                 — Provider trust card + revealed reviews
vehicles/              — Vehicle memory surfaces
zones/                 — Zone monitor

(non-route screens at root):
2fa-verify, about, additional, booking-confirmation, car-selection-inbox,
city-select, create-quote, direct, disputes, favorites, forgot-password, help,
index, inspection-preview, login, map, messages, notifications, partner-register,
payment-cancelled, payment-success, pricing-preview, privacy, provider-boost,
provider-boost-packages, provider-intelligence, referral, register, role-select,
security-2fa, settings, support, terms, verify-email, zones
```

### 4.2 Состояние / контексты (`src/context/`)
- `AuthContext` — JWT + accounts + role switching
- `ThemeContext` — light/dark, brand colors (warm gold #FFC107 на чёрном)
- `LocationContext` — geolocation + permissions
- `CityContext` — onboarding gate
- `ToastContext` — global notifications
- `src/i18n/` — i18next с RU/EN/DE и persistence
- `src/utils/storage/` — обёртка SecureStore / AsyncStorage

### 4.3 Ключевые компоненты (`src/components/`)
Brand, LanguageSwitcher, ui/Text (с numberOfLines/adjustsFontSizeToFit), маркетплейс-карточки, formfields, ChatMessageBubble и т.д.

---

## 5. Что СЛОМАНО или отсутствует (приоритизировано)

### 🔴 P0 — блокирует функциональность

1. **Admin panel не собран** (`/app/admin/dist` отсутствует).
   FastAPI монтирует `ADMIN_BUILD_DIR=/app/admin/dist` под `/api/admin-panel/*` — сейчас вернётся 404.
   **Фикс:** `cd /app/admin && yarn install && yarn build` (или `npm run build`).

2. **Web-app не собран** (`/app/web-app/dist` отсутствует).
   Аналогично admin. **Фикс:** `cd /app/web-app && yarn install && yarn build`.

3. **Stripe — sentinel ключ.** `STRIPE_API_KEY=sk_test_emergent` не существует в реальности.
   `/api/payments/stripe/*` упадут при попытке charge.
   **Фикс:** залогиниться админом → POST `/api/admin/integrations/stripe` с реальными `sk_test_...` + `pk_test_...` + `whsec_...`. Документация в `PRODUCTION_READINESS.md §2`.

4. **Redis недоступен.** `redis://127.0.0.1:6379/0` — connection refused → orchestrator NO-OP fallback.
   Не блокер для money flows (по словам PRODUCTION_READINESS.md), но distributed state (rate-limit, idempotency) деградирует до in-memory.
   **Фикс:** `apt install redis && service redis-server start` ИЛИ оставить так (платформа уже умеет жить без Redis).

5. **JWT_SECRET / ADMIN_PASSWORD — дефолтные** (`auto_service_jwt_secret_key_2025_very_secure` / `Admin123!`).
   **Перед live:** переписать в `/app/backend/.env`. Сейчас не блокер для preview/dev.

### 🟡 P1 — известные баги из предыдущего аудита (AUDIT_E2_ADMIN_2026_05_28.md)

После сборки admin **9 страниц всё ещё будут сломаны** — UI шлёт на endpoint'ы, которых нет в backend:

| Admin страница | Что шлёт | Что нужно |
|---|---|---|
| `/admin/users`, `/admin/customers`, `/admin/providers`, `/admin/organizations` | `/api/admin/users`, `/admin/organizations` (404) | Добавить router в backend (universal list поверх существующих collections) |
| `/admin/bookings` | `/api/admin/bookings` (404) | Добавить router |
| `/admin/quotes` | `/api/admin/quotes/all` (404) | Либо backend ручка, либо переключить UI на существующий `/api/admin/requests` |
| `/admin/payments` | возвращает 200, но **React crash** "Cannot read properties of undefined (reading 'length')" | Нормализовать shape ответа |
| `/admin/reviews` | `/api/admin/reviews` (404) | **5-минутный фикс**: переключить UI на существующий `/api/admin/trust/reviews` |
| `/admin/payouts` | нет endpoint вообще | Добавить `/api/admin/payouts` + force-action ручки |
| `/admin/auto-payments` | смешанные пути, часть 404 | Аудит каждой подсекции |

### 🟡 P2 — большой GAP в admin oversight маркетплейса

**43 marketplace bidding endpoint'а** (provider/customer side) → **только 10** имеют admin-видимость:

| Что provider может | Admin видит? | Admin вмешается? |
|---|:-:|:-:|
| Ставка на service-request | ❌ | ❌ |
| Auto-bid / aggressive auto-bid | ❌ | ❌ нет force-stop |
| Quick-request accept/reject | ❌ | ❌ |
| Withdraw ставки | ❌ нет audit | ❌ |
| Boost-пакет покупка | частично (`billing/boost/analytics`) | ❌ нет refund |
| Customer accept-bid | ❌ нет endpoint admin | ❌ нет manual accept |
| Zone auction state | ❌ | ❌ нет force-resolve |
| Bootstrap-bids (auto stubs) | ❌ | ❌ |

**33 из 43 (77%) операций провайдеров происходят вне поля зрения админа.**

### 🟢 P3 — Expo-домены без admin-аналога

| Expo-домен | Backend endpoints | Admin UI |
|---|:-:|:-:|
| Vehicles Memory System | 6 | ❌ нет страницы |
| Watchlist + Market Searches | 7 | ❌ нет страницы |
| Inspector Cognition (drafts, journey, continuity) | 18 | частично (InspectionForensics) |
| Provider Boost (auto-bid, zone-advisor, buy) | 7 | только analytics |
| Quick-Request flow | 5 | ❌ нет страницы |
| Inspector Offline Replay | 4 | только 1 ручка |
| Subscriptions | ? | ❌ нет |
| Repair / Delivery flow | часть | ❌ нет страниц |
| Trust reviews moderation | есть | UI шлёт на неверный путь |
| Payouts (Stripe Connect) | есть | ❌ нет |
| Referrals | есть | ❌ нет страницы в App.tsx |
| Auctions per zone | есть | ❌ нет UI |
| Push notifications | 4 | ❌ нет страницы |

---

## 6. Сразу-готовые рекомендации (по объёму работ)

### 🚀 Опция A — «сделать первый запуск» (~30 минут)
1. Собрать admin: `cd /app/admin && yarn install && yarn build`
2. Собрать web-app: `cd /app/web-app && yarn install && yarn build`
3. Применить **5-минутный фикс** ReviewsPage → `/api/admin/trust/reviews`
4. Нормализовать shape `/api/admin/payments` или адаптировать UI
5. Установить Redis (опционально, для production-grade state)
**Результат:** admin + публичный сайт открываются, мобильное приложение уже работает.

### 🛠 Опция B — «закрыть P0 баги» (~1–2 часа)
А + добавить FastAPI routers для 6 P0-endpoint'ов:
- `/api/admin/users`, `/admin/organizations`, `/admin/bookings`, `/admin/quotes/all`, `/admin/payouts`, `/admin/auto-payments`
Каждая — простая агрегация поверх существующих collections.

### 🎯 Опция C — «marketplace надзор» (P1, ~2–3 часа)
B + добавить admin-видимость в bidding:
- `GET /api/admin/service-requests/{rid}/bids`, `/api/admin/provider/{slug}/bids` (история ставок)
- `GET /api/admin/quick-request` + force-resolve
- `GET /api/admin/zones/{id}/auction` + force-resolve
- POST `/api/admin/provider/{slug}/boost/disable`, `/admin/boost/{purchase_id}/refund`
- Admin UI «Bids & Boost Monitor» поверх `/api/admin/service-requests`

### 🌟 Опция D — «production-ready» (P2, ~1 день)
C + Stripe live keys + Redis + JWT_SECRET rotation + Postmark webhook secret + mongodump cron + alerts wiring.

### 📦 Опция E — «закрыть Expo↔admin gap» (P3, ~2 дня)
D + добавить admin-страницы под существующие endpoint'ы:
- Vehicles + Watchlist + Searches
- Referrals page
- Push notifications page
- Boost analytics dedicated page
- Repair / Delivery flow pages

---

## 7. Цифры

```
Backend endpoints:                 768  (тэг "untagged" = 401, далее governance/inspector/auto/chat/inspections)
Backend routers (include_router):  ~140
Backend Python files:              ~600 (включая seed_*.py, test_*.py)
MongoDB collections:               84   (наполнены seed-данными: 27 bookings, 9 car_requests, 65 governance_actions, 361 action_feedback, …)

Expo routes (file-based):          95+ screens
Expo node_modules:                 529 MB (1500+ deps)
Frontend bundle:                   1315 modules / 3068 ms cold bundle

Admin pages (React):               95 routes в App.tsx
Admin pages работающие:            ~75 (79%) — после сборки
Admin pages сломаны:               ~9   (10%)
Admin pages частично:              ~11  (12%)

Marketplace bidding endpoints:     43 (provider/customer side)
Admin oversight bidding endpoints: 10
GAP:                                33 (77%)

Аудит-документы в репо:            ~25 (Sprint 2 → Sprint 21)
```

---

## 8. Технические ноты

- **server.py** — 1600 строк, монолит-точка-сборки, но 95% endpoint'ов уже вынесены в `app/<domain>/router.py`; в server.py остался только bootstrap + middleware + lifecycle + catch-all proxy.
- **Lifespan:** `app/core/lifespan.py` — DB ping → seed_data → loops.start_all_loops. Параллельно работают `@app.on_event("startup")` хуки для индексов (2FA, auto_import, trust, disputes, connect, hot-indexes).
- **Middleware-стек:** observability (request_counter + error_counters + system_logs) → prod_readiness (rate limit + idempotency + admin-path hard-gate) → CORS.
- **Error envelope:** `{error: true, code, message, details}` — единый формат через `_normalize_error`.
- **Тесты:** в `/app/backend/` есть `test_disputes_e2e.py`, `test_stripe_connect_e2e.py`, `test_trust_e2e.py`, `test_sprint8_ops_e2e.py`, `test_pdf_photo_grid.py` + `backend_test.py` (общий smoke).
- **i18n parity** проверяется npm-скриптами `grammar:lexicon`, `grammar:parity`, `grammar:checksum`, `i18n:audit` (в `frontend/package.json`).

---

## 9. Что нужно от вас, чтобы продолжить

Скажите, какой из вариантов **A / B / C / D / E** выбираем — и я выполню его одной непрерывной итерацией.

Если коротко: **рекомендую A → B → C** последовательно. Это закрывает 90% операторских потребностей и не требует production-ключей.

Также полезно уточнить:
1. **Stripe ключи** — есть ли live test-keys, или работаем в pure-sandbox-mode?
2. **Redis** — поднимать или жить с in-memory fallback?
3. **Цель спринта** — production launch (Berlin go-live), или ещё несколько фич перед стартом?
4. **Приоритет аудитории** — кого первым обслуживаем: customer-приобретателя, inspector'а-исполнителя или admin-оператора?
