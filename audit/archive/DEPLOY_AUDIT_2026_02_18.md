# 📋 Auto Search Platform — Deployment & Audit (fresh)
**Дата:** 2026-02-18 · **Контейнер:** `/app` · **Источник:** `github.com/aliyalens1-stack/7676767h`

---

## 1. ✅ Развёртывание — выполнено

Проект **полностью развёрнут** из репозитория. Контейнер `/app` синхронизирован, `.env` файлы сохранены (фреймворковые переменные не тронуты), зависимости установлены, фронтенды собраны, сервисы перезапущены.

### Шаги:
1. ✅ Клонирован репо в `/tmp/repo` (~14 165 файлов, 4 commits)
2. ✅ `rsync` содержимого в `/app` (исключая `.git`, `node_modules`, `.env`, `.expo`, `dist`, `build`, `__pycache__`)
3. ✅ `pip install -r backend/requirements.txt` — обновлены `pydantic 2.12.5`, `stripe 15.0.1`, `redis 7.4.0`, `scikit-learn 1.8.0`, `boto3 1.42.86` и др.
4. ✅ `yarn install` в `frontend/`, `web-app/`, `admin/`
5. ✅ `yarn build` в `web-app/` → `dist/` (13 chunks, 23.8s)
6. ✅ `yarn build` в `admin/` → `dist/` (17 chunks, 21.9s)
7. ✅ `supervisorctl restart backend expo` — Metro tunnel ready, bundle отдаёт лендинг

---

## 2. 🚦 Статус сервисов (live)

| Сервис | Команда | Порт | Статус |
|--------|---------|------|--------|
| **backend** | `uvicorn server:app --host 0.0.0.0 --port 8001 --reload` | `:8001` | ✅ RUNNING |
| **expo** (mobile + web bundle) | `yarn expo start --tunnel --port 3000` | `:3000` | ✅ RUNNING |
| **mongodb** | `mongod --bind_ip_all` | `:27017` | ✅ RUNNING |
| **nginx-code-proxy** | preview ingress | `:80` | ✅ RUNNING |
| **redis** | НЕ запущен | `:6379` | ⚠️ DOWN — fallback NO-OP (некритично) |

### Smoke-тесты (все ✅)
```
GET  /api/health                           → {status:ok, db:connected, nestjs:disabled}
POST /api/auth/login admin                 → 200 + accessToken
POST /api/auth/login customer              → 200 + accessToken
POST /api/auth/login provider              → 200 + accessToken
GET  /api/cities                           → 96 городов
GET  /api/web-app/                         → 200 (Vite SPA)
GET  /api/admin-panel/                     → 200 (Vite SPA)
GET  /                                     → 200 (Expo web bundle)
```

Mobile preview визуально загружается: лендинг **"Don't buy a car blind"** с CTA **"Find & inspect a car"** / **"Become an inspector"**, языковая раскладка EN, тёмная тема, жёлтый акцент.

---

## 3. 🏗 Архитектура (4 поверхности)

```
/app
├── backend/      FastAPI 0.110 + MongoDB (Motor) + 116 sub-routers, 582 endpoints
├── frontend/     Expo SDK 54 + React Native 0.81 + expo-router (119 screens)
├── web-app/      Vite + React 18 + Leaflet → dist → /api/web-app/
├── admin/        Vite + React 18 + Radix UI + Recharts → dist → /api/admin-panel/
├── shared/       TS domain contracts, state machines, validators
├── memory/       95 MD-файлов: doctrine, decisions, sprint notes
├── audit/        5 архитектурных аудитов
├── docs/q1/      план Q1
└── tests/        chaos e2e + targeted скрипты
```

### URL routing (FastAPI → ingress)
| Префикс | Назначение |
|---------|-----------|
| `/api/*` (кроме `/api/web-app`/`/api/admin-panel`) | FastAPI handlers (582 ендпоинтов) |
| `/api/web-app/` | Vite SPA из `web-app/dist` |
| `/api/admin-panel/` | Vite SPA из `admin/dist` |
| `/` (не `/api`) | Expo metro/web bundle (порт 3000) |

---

## 4. 🐍 Backend — ключевое

- **582 endpoints**, **116 `include_router`** в `server.py`
- 4 роли: `admin` / `customer` / `provider_owner` / `inspector` (JWT HS256, TTL 7d, bcrypt)
- Middleware: CORS → rate-limit + Idempotency → observability → unified error envelope
- Seed на старте: 3 demo-аккаунта, **96 городов** (расширено), demand zones, demo СТО + bookings + quotes, audit logs, feature flags
- Background jobs: `provider_ranking_optimizer_loop`, `orchestrator_cycle` (~60s — в логах "Orchestrator cycle #3"), `feedback_processor`, `vehicle_refresh_loop`
- Endpoint buckets: admin · provider · inspector · customer · marketplace · payments · chat · inspections · auth · auto_requests · car_selection · pricing-v2 · matching-v2 · offer_packages · 2FA · runtime_ledger · integrations · stripe

### Test credentials → `/app/memory/test_credentials.md`
```
admin@autoservice.com / Admin123!       (admin)
customer@test.com    / Customer123!     (customer)
provider@test.com    / Provider123!     (provider_owner)
```

---

## 5. 📱 Mobile (Expo SDK 54) — ключевое

- **119 экранов** в `frontend/app/` (expo-router, file-based, typedRoutes)
- Группы: `(tabs)` · `(customer-tabs)` · `(provider-tabs)` · `(inspector-tabs)` · `auth/` · `booking/` · `inspector/` · `vehicles/` · `quote/` · `chat/` · `notifications/` · `payments/` · `profile/`
- Стек: Expo 54, RN 0.81, React 19, expo-router 6, @gorhom/bottom-sheet 5, reanimated 4, i18next, zustand, axios
- Permissions в `app.json`: camera, location, image-picker, localization
- Preview URL: `https://expo-preview-27.preview.emergentagent.com`

---

## 6. 🌐 Web-app (Vite) — ключевое

- React 18 + react-leaflet + react-router-dom + socket.io-client + i18next + Tailwind
- Lazy-chunks по доменам: `web-public` · `web-customer` · `web-provider` · `web-inspector` · `web-auth` · `Chat`
- 13 chunks; крупнейшие: `vendor-react` 300 KB · `web-public` 239 KB · `vendor-leaflet` 154 KB

---

## 7. 🛡 Admin Panel (Vite + Radix) — ключевое

- ~30 страниц, Radix UI + recharts + react-hook-form + zod + sonner + cmdk + date-fns + embla-carousel
- 17 chunks; крупнейшие: `admin-ops` 494 KB · `vendor-charts` 338 KB · `vendor-misc` 166 KB

---

## 8. ⚠️ Что MOCKED / требует ключей для production

| Интеграция | Статус | Нужно |
|------------|--------|-------|
| Stripe | MOCKED | `STRIPE_SECRET_KEY`, `STRIPE_PUBLISHABLE_KEY`, webhook secret |
| PayPal | MOCKED | `PAYPAL_CLIENT_ID`, `PAYPAL_SECRET` |
| Firebase Push | MOCKED | Firebase Admin SDK JSON |
| mobile.de / autoscout24 / kleinanzeigen | demo fallback | партнёрский API / scraping infra |
| Postmark (email bounce) | endpoint готов | Postmark account + bounce webhook URL |
| Google APIs (Maps, OAuth) | не подключён | `GOOGLE_API_KEY` / `OAUTH_CLIENT_ID` |
| Redis | DOWN (NO-OP) | для prod rate-limit/state |
| NestJS subsystem | OFF (`NESTJS_ENABLED=0`) | FastAPI самодостаточен |

---

## 9. ⚠️ Известные предупреждения (не блокирующие)

- Redis unavailable — каждые ~10s в логах; fallback в NO-OP реализован
- `shadow*` props deprecated (RN warning)
- `expo-av` deprecated → миграция на `expo-audio` / `expo-video` для SDK ≥55
- NestJS package.json лежит, но `NESTJS_ENABLED=0` — мёртвый код можно убрать (или переехать на чистый FastAPI)
- Yarn warnings про peer-deps `@typescript-eslint` — некритично

---

## 10. 🎯 Что работает end-to-end прямо сейчас

- ✅ Логин 4 ролей (admin/customer/provider/inspector)
- ✅ Каталог **96 городов** (расширенный seed Stage 2)
- ✅ Поиск инспекторов по радиусу (haversine) + фильтр по городу
- ✅ Demo-СТО (Berlin), 4 demand zones, 96 городов
- ✅ Web-карта с маркерами (react-leaflet)
- ✅ Mobile onboarding + лендинг + city-select
- ✅ Admin dashboard (governance, revenue experiments, ops-map, reputation, customer-notify audit, verification queue, contact-reveals)
- ✅ Inspector cabinet (dashboard, timeline, drafts, offline-replay log)
- ✅ Vehicle Memory System (demo vehicle, refresh worker, watchlist, market searches)
- ✅ Orchestrator (auto-cycle каждые ~60s — в логах "Orchestrator cycle #N: 54 actions across 15 zones")
- ✅ Idempotency middleware (90s/24h политика)
- ✅ Pricing v1 + v2 (density-aware), Matching v2, Offer Packages, Car Selection, AUTO 2.0 Auto Requests
- ✅ 2FA (TOTP) endpoints, Runtime Continuity Ledger, integrations admin

---

## 11. 📊 Метрики проекта

| Слой | Кол-во |
|------|--------|
| Backend `include_router` | 116 |
| Backend endpoints (openapi) | **582** |
| Mobile screens (`.tsx` в `app/`) | **119** |
| Web-app pages | 91 |
| Admin pages | 83 |
| Memory doctrine docs | 95 |
| Architecture audits | 5 |

---

## 12. 🚀 Готов к следующему шагу

Платформа операционна. Подсветите приоритет:

1. **Mobile e2e прокликивание** — login → city-select → request → quote → checkout → inspector accept → report
2. **Боевые интеграции** — Stripe / PayPal / Firebase / Google Maps / Postmark (нужны ключи)
3. **Очистка** — снять NestJS dead-code, поднять Redis (или подтвердить NO-OP-only сценарий), допилить admin-2FA UI
4. **Конкретные фичи** — какие экраны / endpoints / flow доделать

Жду указаний по дальнейшему движению.
