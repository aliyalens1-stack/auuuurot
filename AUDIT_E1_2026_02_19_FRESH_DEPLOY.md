# 🔍 Полный аудит — Search Experts (A|SEARCH)

**Дата:** 2026-02-19
**Агент:** E1
**Метод:** Fresh deploy from GitHub (`https://github.com/aliyalens1-stack/675757756ff`) → install deps → start services → real HTTP probes → live Expo preview.

---

## 1. TL;DR

**Search Experts** — зрелая транзакционная платформа предпокупочной инспекции автомобилей для Германии (Berlin / Hamburg / Munich / Frankfurt + EU/Post-Soviet zones). Это **не MVP** — это operating system с 21+ заморозенными спринтами разработки (Stripe Connect, Escrow, Disputes, Trust, Auth V2, Observability, Provider Responsiveness, Inspector Analytics — все FROZEN владельцем продукта 2026-05-29).

| Слой | Стек | Что делает | Статус после деплоя |
|---|---|---|---|
| **Mobile Expo** | Expo SDK 54, expo-router 6, React 19, RN 0.81.5, i18next (RU/EN/DE), zustand 5 | Customer + Inspector + Provider mobile | ✅ Bundled 1304 modules, preview грузится |
| **Web app** (`/app/web-app`) | Vite + React + Tailwind | Публичный сайт + marketing | ✅ Built (`dist/` создан, ~6.2k modules, 20 chunks) |
| **Admin** (`/app/admin`) | CRACO + Vite + React | Operational dashboard | ✅ Built (`dist/`, 17 chunks, ~1.6 MB gzip) |
| **Backend** | FastAPI · **119 routers** · **772 endpoints** · motor/pymongo · JWT · bcrypt · Stripe · ReportLab PDF | Единый API | ✅ `/api/health` 200, БД `test_database` с 85 коллекциями |
| **Shared** | Pure TS (no React/JSX) | Behavioral truth (contracts, formatters, state machines) | ✅ 26 TS файлов |

**Все 4 поверхности развёрнуты и отвечают через ingress** (`/api/admin-panel/`, `/api/web-app/`, `/api/*` API, port 3000 Expo).

---

## 2. Что развёрнуто прямо сейчас

### 2.1 Supervisor статус
```
backend                          RUNNING   pid 189
expo                             RUNNING   pid 190
mongodb                          RUNNING   pid 192
nginx-code-proxy                 RUNNING   pid 188
```

### 2.2 Backend (FastAPI · 119 routers · 772 endpoints)
- `/api/health` → `{"status":"ok","db":"connected"}` ✅
- `/api/system/health` → orchestratorAlive ✅
- 14 background loops запущены в lifespan: ranking optimizer, orchestrator engine v2, feedback processor, strategy optimizer, demand prediction, reactivation, smart nudges, auto-money, autobid worker, и др.
- Mongo: 85 коллекций, идемпотентный seed (4 учётки, 27 bookings, 11 provider locations, 10 quotes, 5 payments, 3 disputes, 5 feature flags, 30 audit_logs, 7 provider bookings + 6 inspections для `avtomaster-pro` slug)

### 2.3 Mobile Expo App
- Metro bundler: 1304 modules, bundle за ~2.4–4.4с
- Tunnel ready (ngrok), preview URL: `https://mobile-expo-app-4.preview.emergentagent.com`
- Welcome screen рендерится: **SEARCH EXPERTS** brand, "Don't buy a car blind", 2 CTA (Find & inspect a car / Become an inspector), trust block (TÜV-style / Local inspectors / 24h reports / Photo & video proof), i18n переключатель EN/DE/RU.
- **163 файла маршрутов** в `app/` (file-based routing через expo-router 6). Покрытые домены: tabs, admin, auto-import, auto-request, booking, car-selection, chat, customer, dashboard, delivery, disputes, inspection-report, inspector, operator, organization, packages, payment, payments, profile, provider, quote, repair, request, review, selection, service-marketplace, subscription, trust, vehicles, zones.

### 2.4 Web app (Vite) — статичный сайт
- Build: 20 chunks. Top chunks: `web-public 253 kB`, `vendor-react 300 kB`, `vendor-leaflet 154 kB`.
- Mount: `/api/web-app/` → 200 ✅
- 112 TS/TSX файлов в `src/`.

### 2.5 Admin (Vite + CRACO)
- Build: 17 chunks. Top chunks: `admin-ops 566 kB`, `vendor-charts 338 kB`, `vendor-misc 166 kB`.
- Mount: `/api/admin-panel/` → 200 ✅
- 93 файла в `src/`.

---

## 3. Тестовые учётки (все логинятся, проверено)

| Роль | Email | Password | HTTP /api/auth/login |
|---|---|---|---|
| Admin     | `admin@autoservice.com`      | `Admin123!`     | 200 ✅ |
| Customer  | `customer@test.com`          | `Customer123!`  | 200 ✅ |
| Provider  | `provider@test.com`          | `Provider123!`  | 200 ✅ |
| Inspector | `inspector@autoservice.com`  | `Inspector123!` | 200 ✅ (после `seed_inspector.py`) |

Сохранены в `/app/memory/test_credentials.md`.

---

## 4. P0 endpoints — реальные HTTP-вызовы

| Endpoint | Status |
|---|---|
| `GET /api/health` | 200 ✅ |
| `GET /api/system/health` | 200 ✅ |
| `GET /api/admin/dashboard` | 200 ✅ |
| `GET /api/admin/users` | 200 ✅ |
| `GET /api/admin/organizations` | 200 ✅ |
| `GET /api/admin/bookings` | 200 ✅ |
| `GET /api/admin/payments` | 200 ✅ |
| `GET /api/admin/payouts` | 200 ✅ |
| `GET /api/admin/disputes` | 200 ✅ |
| `GET /api/admin/trust/reviews` | 200 ✅ |
| `GET /api/inspector/analytics/me` (inspector token) | 200 ✅ |
| `GET /api/marketplace/feed?city=Berlin` | 200 ✅ |
| `GET /api/cities` | 200 ✅ (Berlin, Hamburg, München, Frankfurt seeded) |
| `GET /api/admin-panel/` | 200 ✅ SPA mount |
| `GET /api/web-app/` | 200 ✅ SPA mount |

**Zero broken P0 admin pages** — в отличие от старого `AUDIT_E2_ADMIN_2026_05_28.md`, текущие админ-страницы уже починены последними спринтами (M11/M12/G2/Wave 1).

---

## 5. Архитектура (карта доменов backend, 772 endpoints)

| Слой | Модули | Что делает |
|---|---|---|
| **Core** | `system/{auth,health,realtime,telemetry,compat,support_tickets}`, `two_factor/` | JWT, 2FA (pyotp+QR), healthchecks, system logs |
| **Marketplace** | `marketplace/{providers,matching,zones,quick_request,cities,partner_register,auction,clusters}` | Public feed, quick-request, zone resolve, density-aware matching, auction per-zone |
| **Auto Requests** | `auto_requests/{customer,inspector,admin,marketplace,media,candidates,job_media,inspector_stats,inspector_profile}` | Customer car_requests → N inspection_jobs (по городам), media uploads, candidates |
| **Auto Import** | `auto_import/{customer,admin,service}` | Concierge EU → Post-Soviet car import (отдельный domain) |
| **Inspector Cabinet** | `inspector/{cabinet,timeline,contact,offline_replay,journey_analytics,reputation}` | Dashboard, archive, timeline, contact unlock, offline R2 audit, funnel |
| **Inspections v2** | `inspections/{v2,timeline,report}` | Section-based reports + per-item media + PDF (ReportLab, photo grid ≤4/item, 36mm thumbs, i18n RU/EN/DE) |
| **Car Selection** | `car_selection/{customer,admin,provider}` + `car_selection_thread/*` + `offer_packages/*` | Advisory подбор, thread, immutable offer packages |
| **Pricing** | `pricing/{router,projection_router,projection_v2_router,customer_quote_router}` | Dynamic pricing, distance tier surcharge, density-aware v2, customer quote freeze |
| **Payments** | `payments/{router,checkout_simple,snapshot_checkout,router_paypal}` | Stripe Checkout, snapshot-bound checkout, PayPal credits |
| **Stripe Connect** | `integrations/{router_connect,router_stripe,router_admin_integrations,stripe_connect_service,credentials_service}` | Express onboarding, escrow PaymentIntent → Transfer, refunds, webhooks. Ключи в Mongo (Fernet-encrypted), не в .env |
| **Escrow / Service Marketplace** | `escrow/*`, `service_marketplace/*`, `service_chat/*` | service_payments, subscriptions, 9-category exchange, real-time chat |
| **Trust + Disputes** | `provider_trust/*`, `disputes/*` | Blind-reveal reviews, reputation, dispute timeline + arbitration |
| **Notifications** | `notifications/{projector,customer_pipeline,webhooks/postmark}`, `push.py` | Polling, Postmark bounce, Expo push devices |
| **Orchestrator** | `orchestrator/{cycle,pre_engagement,feedback,actions,cooldown,router,runner}` | Auto-reaction engine v2, strategy optimizer, feedback loop, ML hydration |
| **Governance** | `governance/*` (37 endpoints) | Demand push, provider behaviour, flow control, action chains, A/B experiments, monetization, zone admin |
| **Vehicles Memory** | `vehicles/{router,public_memory,ingest,refresh,watchlist,market_searches}` | VIN decode, listing ingest, temporal snapshots, saved searches |
| **Intelligence/ML** | `ml/predictor`, `intelligence/router` | Demand prediction (sklearn), draft intelligence engine |
| **Growth** | `growth/{reactivation,nudges,auto_money}`, `retention.py`, `referrals.py` | Reactivation, smart nudges, auto-money mode, referrals |
| **Revenue/A/B** | `revenue/*`, `marketplace/auction`, `billing/*` | Zone auctions, revenue dashboard, billing catalog, boost packages |
| **Geo** | `geo/{router,topology,coverage_projection}` | Countries, cities, inspector topology, coverage density |
| **Static** | `static/router.py` | Mount admin/dist + web-app/dist через FastAPI |

---

## 6. Что собрано / зашиплено в этой развёртке

1. ✅ Repo склонирован поверх стартового шаблона (`.git`, `.emergent` сохранены, защищённые `EXPO_PACKAGER_*` и `MONGO_URL` не тронуты).
2. ✅ `pip install -r backend/requirements.txt` — установлены 70+ зависимостей (pyotp, stripe, redis, reportlab, scikit-learn, motor, fastapi, и др.).
3. ✅ `yarn install` для всех 3 surfaces (frontend, admin, web-app).
4. ✅ `yarn build` для admin и web-app → оба `dist/` собраны.
5. ✅ `/app/backend/.env` дополнен: `JWT_SECRET`, `ADMIN_EMAIL/PASSWORD`, `EMERGENT_LLM_KEY`, `NESTJS_ENABLED=0`, `STRIPE_API_KEY=sk_test_emergent` (placeholder), `ADMIN_BUILD_DIR`, `WEBAPP_BUILD_DIR`. Защищённый `MONGO_URL` и `DB_NAME` сохранены.
6. ✅ Supervisor `backend` + `expo` перезапущены, оба RUNNING.
7. ✅ `seed_inspector.py` + `seed_inspector_jobs.py` — inspector аккаунт + 4 jobs + events + quotes для real-shaped funnel.
8. ✅ `/app/memory/test_credentials.md` обновлён с правильными учётками.

---

## 7. Известные не-блокеры

| Что | Влияние | Действие |
|---|---|---|
| **Redis не установлен** | Orchestrator работает в NO-OP fallback (warning в логе), background loops живы. Money flows не страдают. | `apt install redis-server && service redis-server start` — или оставить как есть (платформа умеет жить без). |
| **Stripe live keys** | Sentinel `sk_test_emergent`, реальные платежи через UI Stripe Connect не пройдут. Mock через `PAYMENTS_FORCE_MOCK=1` работает. | Перед live — загрузить ключи через `/api/admin-panel/` → Integrations (Fernet-encrypted Mongo). |
| **NestJS subprocess** | `NESTJS_ENABLED=0` — by-design, FastAPI достаточно. `/api/health` показывает `"nestjs":"disabled"`. | Не блокер. |
| **JWT_SECRET / ADMIN_PASSWORD дефолтные** | Подходит для preview/dev. | Перед live — ротировать в `.env`. |
| **Stale ошибки в `/var/log/supervisor/expo.err.log`** | Это первые попытки запуска ДО `yarn install`. После rsync репо node_modules были устаревшими; после install — bundle 1304 modules ✅. | Cosmetic, нужно `truncate` log при необходимости. |

---

## 8. Цифры

```
Mongo collections     : 85
Backend routers       : 119
Backend endpoints     : 772
Background loops      : 14
Expo route files      : 163
Web-app TS files      : 112
Admin TS files        : 93
Shared TS files       : 26
i18n languages        : 3 (RU/EN/DE)
Cities seeded         : 4 (Berlin, Hamburg, Munich, Frankfurt)
Test accounts         : 4 (Admin/Customer/Provider/Inspector)
Bundle modules        : 1304 (Expo mobile)
Admin build chunks    : 17 (~1.6 MB gzip)
Web-app build chunks  : 20 (~6.2k modules)
```

---

## 9. Готовность к продолжению разработки

**Платформа развёрнута и работает end-to-end.** Все 4 поверхности отвечают через ingress, MongoDB seeded, тестовые учётки логинятся, Expo preview рендерится, admin/web SPA примонтированы.

Что выбрать дальше — на ваше решение. Возможные направления (из roadmap владельца продукта в `memory/PRD.md`):

- ✅ Wave 1 — Admin/Web Build (готово)
- ✅ Wave 2 — Marketplace Supervision (готово в репо)
- ✅ Wave 3 — Provider Operations Center (готово в репо)
- 🟡 **Wave 4 — Production Hardening** (Stripe Live, Redis, Backup cron, JWT rotation, domain reputation monitoring)
- 🆕 **Новые фичи / экраны** — что добавить в Expo (customer onboarding, inspector workflow, etc.)?
- 🐛 **Bug fixes / refinements** — есть ли уже найденные дефекты?

**Скажите, что приоритет №1** — продолжу с этого направления.
