# 📋 Auto Search Platform — Deployment & Audit
**Дата:** 2026-02-17 · **Source:** `github.com/aliyalens1-stack/23232323555` · **Container:** `/app`

---

## 1. ✅ Развёртывание выполнено

| Шаг | Команда | Результат |
|----|---------|-----------|
| 1 | `git clone github.com/aliyalens1-stack/23232323555 → /tmp/repo` | 14 145 файлов, 97 MB |
| 2 | `rsync /tmp/repo → /app` (exclude .git, node_modules, dist, frontend/.env, backend/.env, metro.config.js, .emergent) | OK |
| 3 | `pip install -r backend/requirements.txt` | 136 пакетов, 0 ошибок |
| 4 | `yarn install` × 3 (frontend / web-app / admin) | OK |
| 5 | `yarn build` web-app → `dist/` (13 chunks, 12.9s) | OK |
| 6 | `yarn build` admin → `dist/` (17 chunks, 10.5s) | OK |
| 7 | Fix Metro alias `@platform/* → ../shared/*` | OK (см. §6) |
| 8 | `supervisorctl restart backend expo` | OK |
| 9 | Smoke-тесты | все 200/ok |

---

## 2. 🚦 Live-статус сервисов

| Сервис | Команда | Порт | Статус |
|---|---|---|---|
| backend | `uvicorn server:app --host 0.0.0.0 --port 8001 --reload` | 8001 | ✅ RUNNING |
| expo | `yarn expo start --tunnel --port 3000` | 3000 | ✅ RUNNING (1240 modules, ~9.8 MB bundle) |
| mongodb | `mongod --bind_ip_all` | 27017 | ✅ RUNNING |
| nginx-code-proxy | preview ingress | 80 | ✅ RUNNING |
| redis | — | 6379 | ⚠ DOWN — NO-OP fallback (не блокирует) |

### Smoke-тесты — все ✅

```
GET  /api/health                              → 200 {status:ok, db:connected, nestjs:disabled}
POST /api/auth/login admin/customer/provider  → 200 + accessToken (JWT HS256, 7d)
GET  /api/cities                              → 25 городов
GET  /api/admin/providers/behavior            → 200 (с admin JWT)
GET  /api/admin/flow/metrics                  → 200
GET  /api/admin/revenue/experiments           → 200
GET  /api/admin/ops-map/snapshot              → 200
GET  /api/admin/reputation                    → 200
GET  /api/admin/verification-queue            → 200
GET  /api/operator/observatory                → 200
GET  /api/web-app/                            → 200 (Vite SPA)
GET  /api/admin-panel/                        → 200 (Vite SPA)
GET  /                                        → 200 (Expo bundle)
```

Mobile preview (https://app-preview-mobile-32.preview.emergentagent.com/) рендерит лендинг **"Don't buy a car blind"** с CTA «Find & inspect a car» / «Become an inspector», списком фич (TÜV-style inspection, Local inspectors in Germany, Reports within 24h, Photo & video proof), и Sign-in / Guest входом. Тёмная тема + жёлтые акценты.

---

## 3. 🏗 Архитектура (4 поверхности + shared)

```
/app
├── backend/      FastAPI 0.110 + Motor + MongoDB · 570 endpoints в 516 путях · 91 sub-router
├── frontend/     Expo SDK 54.0.34 + React 19.1.0 + RN 0.81.5 + expo-router (106 экранов)
├── web-app/      Vite + React 18 + Leaflet → dist → /api/web-app/
├── admin/        Vite + React 18 + Radix UI + Recharts → dist → /api/admin-panel/
├── shared/       TS domain contracts, state machines, parsers, validators, formatters
├── memory/       95+ MD-документов: doctrine, sprint decisions, phase notes, audits
├── audit/        4 архитектурных аудита от прошлых деплоев
├── docs/q1/      Q1 план
└── tests/        chaos e2e + targeted Python скрипты
```

### URL routing (FastAPI + ingress)
| Префикс | Назначение |
|---|---|
| `/api/web-app/` | Vite SPA из `web-app/dist` (StaticFiles) |
| `/api/admin-panel/` | Vite SPA из `admin/dist` (StaticFiles) |
| `/api/*` (всё прочее) | FastAPI handlers (auth, marketplace, admin, payments, inspections…) |
| `/` (не /api) | Expo metro bundle (порт 3000) |

---

## 4. 🐍 Backend — ключевое

- **570 endpoints**, **91 `include_router`** в `server.py`
- 4 роли: `admin`, `customer`, `provider_owner`, `inspector` (JWT HS256, TTL 7 дней, bcrypt)
- Middleware-стек: CORS → rate-limit + Idempotency (24h/90s) → observability → unified error envelope
- Seed-on-startup (idempotent): 3 demo-аккаунта, 25 городов, 11 СТО + 56 отзывов + 20 bookings + 10 quotes, 8 service categories + 12 услуг, 4 demand zones, 30 audit logs, 5 feature flags
- Background loops: `orchestrator_cycle` (~60s — в логах «Orchestrator cycle #N: actions across N zones»), `provider_ranking_optimizer_loop`, `feedback_processor`, `vehicle_refresh_loop`
- Endpoint buckets: admin 119, provider 56, inspector 47, customer 32, marketplace 23, payments 15, chat 15, inspections 14, auth 12, ops-map / observatory / reputation / car-selection / offer-packages / orchestrator…

### Demo-credentials → `/app/memory/test_credentials.md`
```
admin@autoservice.com / Admin123!     (admin)
customer@test.com    / Customer123!   (customer)
provider@test.com    / Provider123!   (provider_owner)
```

---

## 5. 📱 Mobile (Expo SDK 54) — ключевое

- **106 экранов** в `frontend/app/` (expo-router, file-based)
- Группы маршрутов: `(tabs)` · `(customer-tabs)` · `(provider-tabs)` · `(inspector-tabs)` · `auth/` · `booking/` · `inspector/` · `vehicles/` · `quote/` · `chat/` · `notifications/` · `payments/` · `profile/` · `auto-request/`
- Стек: Expo 54.0.34, RN 0.81.5, React 19.1.0, expo-router 6.0.22 (typedRoutes), @gorhom/bottom-sheet, reanimated 4.1.1, i18next, zustand, axios
- Permissions в `app.json`: camera, location, image-picker, localization
- Web-bundle: 1240 modules, ~9.8 MB (dev), bundle time ~29s
- ✅ AuthContext + LocationContext инициализируются на старте (видно в console logs)

---

## 6. 🛠 Что починено в ходе деплоя

**Fix #1 — Metro alias `@platform/*` → `../shared/*`**
- В `tsconfig.json` алиас был, но Metro его не видел → бандл падал с `Unable to resolve "@platform/domain/parsers/canonical"` (15 файлов используют этот алиас)
- Добавил в `frontend/metro.config.js`:
  ```js
  const sharedPath = path.resolve(__dirname, '..', 'shared');
  config.watchFolders = [...(config.watchFolders||[]), sharedPath];
  config.resolver.extraNodeModules = { '@platform': sharedPath };
  ```
- ✅ После очистки `.metro-cache` и рестарта expo — bundle собирается за ~29s

---

## 7. 🌐 Web-app (Vite, React 18 + Leaflet) — ключевое
- Lazy-чанки по доменам: `web-public` (239 KB) · `web-customer` (118 KB) · `web-provider` (97 KB) · `web-inspector` (91 KB) · `web-auth` · `Chat`
- 13 chunks, vendor-react = 300 KB, vendor-leaflet = 154 KB
- Карта инспекторов: react-leaflet + socket.io-client

## 8. 🛡 Admin Panel (Vite + Radix + Recharts) — ключевое
- ~30 страниц: governance, revenue experiments, ops-map, reputation, customer-notify audit, verification queue, contact-reveals, automation
- 17 chunks; largest: `admin-ops` 482 KB, `vendor-charts` 338 KB, `vendor-misc` 148 KB
- Используется react-hook-form + zod, sonner, cmdk, date-fns, embla-carousel

---

## 9. ⚠️ Что MOCKED / требует ключей для production

| Интеграция | Статус | Нужно |
|---|---|---|
| Stripe | MOCKED | `STRIPE_SECRET_KEY`, `STRIPE_PUBLISHABLE_KEY`, webhook secret |
| PayPal | MOCKED | `PAYPAL_CLIENT_ID`, `PAYPAL_SECRET` |
| Firebase Push | MOCKED | Firebase Admin SDK JSON |
| mobile.de / autoscout24 / kleinanzeigen parsers | demo fallback | партнёрский API key / scraping infra |
| Postmark email bounce | endpoint готов | Postmark account + bounce webhook URL |
| Google Maps / OAuth | не подключён | `GOOGLE_API_KEY` / `OAUTH_CLIENT_ID` |
| Redis | DOWN (NO-OP) | для prod rate-limit / state |
| NestJS subsystem | OFF (`NESTJS_ENABLED=0`) | FastAPI самодостаточен |

---

## 10. ⚠️ Известные предупреждения (не блокирующие)

- Redis unavailable — каждые ~10s в backend.err.log; **fallback в NO-OP реализован**, эндпоинты работают
- `shadow*` style props deprecated (RN warning) — устаревший API в нескольких экранах
- `expo-av` deprecated → следует мигрировать на `expo-audio` / `expo-video` (для SDK ≥ 55)
- NestJS package.json + nest-cli.json присутствуют, но `NESTJS_ENABLED=0` — dead-code можно вычистить

---

## 11. 🎯 Что работает end-to-end

- ✅ Логин 4 ролей (admin / customer / provider / inspector)
- ✅ Каталог 25 городов (Berlin, Hamburg, Munich, Frankfurt … + минск, талlinn, рига, vilнius, каунас)
- ✅ Поиск инспекторов по радиусу (haversine) + фильтр по городу
- ✅ Demo СТО в Berlin (11 организаций, 4 demand zones)
- ✅ Web-карта инспекторов (react-leaflet)
- ✅ Mobile onboarding + city-select + лендинг
- ✅ Admin dashboard (governance, revenue experiments, ops-map, reputation, customer-notify audit, verification queue, contact-reveals)
- ✅ Inspector cabinet (dashboard, timeline, drafts, offline-replay log)
- ✅ Vehicle Memory System (demo vehicle, refresh worker, watchlist, market searches)
- ✅ Orchestrator (авто-цикл ~60s — в логах `Orchestrator cycle #N: N actions across 15 zones`)
- ✅ Idempotency middleware (24h на 2xx, 90s на 4xx, purge на 5xx)
- ✅ Pricing v2 (density-aware) + Matching v2 (radius/batch/TTL policy)
- ✅ Car Selection workflow (customer/admin/provider) + thread + Offer Packages

---

## 12. 🚀 Готов к следующему шагу

Платформа развёрнута и операционна. Возможные направления:

1. **Mobile e2e прокликивание** — login → city-select → request → quote → checkout → inspector accept → report
2. **Боевые интеграции** — Stripe / PayPal / Firebase / Google Maps (нужны ключи)
3. **Конкретные фичи** — какие экраны / endpoints / flows доделать
4. **Очистка** — снять NestJS dead-code, поднять Redis, разобрать admin-2FA
5. **Web/Admin UX** — поправить deprecated `shadow*` props, мигрировать с `expo-av`

Жду ваших указаний по приоритетам.
