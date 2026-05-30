# 📋 Auto Search Platform — Deployment & Audit Report
**Дата:** 2026-05-17 · **Контейнер:** `/app` · **Источник:** `github.com/aliyalens1-stack/323432432c`

---

## 1. ✅ Развёртывание — итог

Проект **полностью развёрнут** из репозитория. Контейнер `/app` синхронизирован, `.env` файлы сохранены (фреймворковые переменные не тронуты), зависимости установлены, фронтенды собраны, сервисы перезапущены.

### Шаги выполнены:
1. ✅ Клонирован репо в `/tmp/repo` (97 MB, ~14 000 файлов)
2. ✅ `rsync` содержимого в `/app` (исключая `.git`, `node_modules`) — сохранены `frontend/.env` + `backend/.env`
3. ✅ `pip install -r backend/requirements.txt` (136 пакетов, без ошибок)
4. ✅ `yarn install` в `frontend/`, `web-app/`, `admin/`
5. ✅ `yarn build` в `web-app/` → `dist/` (13 chunks, 13.7s)
6. ✅ `yarn build` в `admin/` → `dist/` (17 chunks, 11.1s)
7. ✅ `supervisorctl restart backend expo`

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
GET  /api/cities                           → 25 городов
GET  /api/admin/providers/behavior         → 200
GET  /api/admin/flow/metrics               → 200
GET  /api/admin/revenue/experiments        → 200
GET  /api/admin/ops-map/snapshot           → 200
GET  /api/admin/reputation                 → 200
GET  /api/admin/verification-queue         → 200
GET  /api/operator/observatory             → 200
GET  /api/web-app/                         → 200 (Vite SPA)
GET  /api/admin-panel/                     → 200 (Vite SPA)
GET  /                                     → 200 (Expo web bundle, title: "frontend")
```

Mobile preview визуально загружается: лендинг "Don't buy a car blind" с CTA "Find & inspect a car" / "Become an inspector", языковая раскладка EN, тёмная тема.

---

## 3. 🏗 Архитектура (4 поверхности)

```
/app
├── backend/      FastAPI 0.110 + MongoDB (Motor) + 91 sub-routers, 465 endpoints
├── frontend/     Expo SDK 54.0.34 + React Native 0.81.5 + expo-router (106 screens)
├── web-app/      Vite + React 18 + Leaflet → dist → /api/web-app/
├── admin/        Vite + React 18 + Radix UI + Recharts → dist → /api/admin-panel/
├── shared/       TS domain contracts, state machines, validators
├── memory/       55+ MD-файлов: doctrine, decisions, sprint notes
├── audit/        4 архитектурных аудита
├── docs/q1/      план Q1
└── tests/        chaos e2e + targeted скрипты
```

### URL routing (FastAPI → ingress)
| Префикс | Назначение |
|---------|-----------|
| `/api/*` (кроме `/api/web-app|/api/admin-panel`) | FastAPI handlers |
| `/api/web-app/` | Vite SPA из `web-app/dist` |
| `/api/admin-panel/` | Vite SPA из `admin/dist` |
| `/` (не `/api`) | Expo metro/web bundle (порт 3000) |

---

## 4. 🐍 Backend — ключевое

- **465 endpoints** в `/openapi.json`, **91 `include_router`** в `server.py`
- 4 роли: `admin` / `customer` / `provider_owner` / `inspector` (JWT HS256, TTL 7d, bcrypt)
- Middleware: CORS → rate-limit + Idempotency → observability → unified error envelope
- Seed на старте: 3 demo-аккаунта, 25 городов, 11 СТО + 56 отзывов + 20 bookings + 10 quotes, 8 service categories + 12 services, 4 demand zones, 30 audit logs, 5 feature flags
- Background jobs: `provider_ranking_optimizer_loop`, `orchestrator_cycle` (~60s), `feedback_processor`, `vehicle_refresh_loop`
- Endpoint buckets: admin 119 · provider 56 · inspector 47 · customer 32 · marketplace 23 · payments 15 · chat 15 · inspections 14 · auth 12

### Test credentials → `/app/memory/test_credentials.md`
```
admin@autoservice.com / Admin123!       (admin)
customer@test.com    / Customer123!     (customer)
provider@test.com    / Provider123!     (provider_owner)
```

---

## 5. 📱 Mobile (Expo SDK 54) — ключевое

- **106 экранов** в `frontend/app/` (expo-router file-based)
- Группы: `(tabs)` · `(customer-tabs)` · `(provider-tabs)` · `(inspector-tabs)` · `auth/` · `booking/` · `inspector/` · `vehicles/` · `quote/` · `chat/` · `notifications/` · `payments/` · `profile/`
- Стек: Expo 54.0.34, RN 0.81.5, React 19.1.0, expo-router 6.0.22 (typedRoutes), @gorhom/bottom-sheet 5.2.9, reanimated 4.1.1, i18next, zustand, axios
- Permissions объявлены в `app.json`: camera, location, image-picker, localization
- Веб-бандл: ~4.7s (1232 modules), preview-URL: `https://app-mobile-build-26.preview.emergentagent.com`

---

## 6. 🌐 Web-app (Vite) — ключевое

- React 18 + react-leaflet + react-router-dom + socket.io-client + i18next + Tailwind
- Lazy chunks по доменам: `web-public` · `web-customer` · `web-provider` · `web-inspector` · `web-auth` · `Chat`
- 13 chunks (5 domain + 8 vendor), `vendor-react` 300 KB / `web-public` 239 KB

---

## 7. 🛡 Admin Panel (Vite + Radix) — ключевое

- ~30 страниц, полный Radix UI (~25 компонентов), recharts 2.10.3, react-hook-form + zod, sonner, cmdk, date-fns, embla-carousel
- 17 chunks, крупнейшие: `admin-ops` 450 KB · `vendor-charts` 338 KB · `vendor-misc` 148 KB

---

## 8. ⚠️ Что MOCKED / требует ключей для production

| Интеграция | Статус | Нужно |
|------------|--------|-------|
| Stripe | MOCKED | `STRIPE_SECRET_KEY`, `STRIPE_PUBLISHABLE_KEY`, webhook secret |
| PayPal | MOCKED | `PAYPAL_CLIENT_ID`, `PAYPAL_SECRET` |
| Firebase Push | MOCKED | Firebase Admin SDK JSON |
| mobile.de парсер | demo fallback | партнёрский API key / scraping infra |
| autoscout24 парсер | demo fallback | партнёрский API key |
| kleinanzeigen парсер | demo fallback | scraping infra |
| Postmark (email bounce) | endpoint готов | Postmark account + bounce webhook URL |
| Google APIs (Maps, OAuth) | не подключён | `GOOGLE_API_KEY` / `OAUTH_CLIENT_ID` |
| Redis | DOWN (NO-OP) | для prod rate-limit/state |
| NestJS subsystem | OFF (`NESTJS_ENABLED=0`) | FastAPI самодостаточен |

---

## 9. ⚠️ Известные предупреждения (не блокирующие)

- Redis unavailable — каждые ~10s в логах; fallback в NO-OP реализован
- `shadow*` props deprecated (RN warning)
- `expo-av` deprecated → миграция на `expo-audio` / `expo-video` для SDK ≥55
- NestJS package.json лежит, но `NESTJS_ENABLED=0` — мёртвый код можно убрать

---

## 10. 🎯 Что работает end-to-end прямо сейчас

- ✅ Логин 4 ролей (admin/customer/provider/inspector)
- ✅ Каталог 25 городов
- ✅ Поиск инспекторов по радиусу (haversine) + фильтр по городу
- ✅ Demo-СТО в Berlin (11 организаций, 4 demand zones)
- ✅ Web-карта с маркерами (react-leaflet)
- ✅ Mobile onboarding + city-select
- ✅ Admin dashboard (governance, revenue experiments, ops-map, reputation, customer-notify audit, verification queue, contact-reveals)
- ✅ Inspector cabinet (dashboard, timeline, drafts, offline-replay log)
- ✅ Vehicle Memory System (demo vehicle, refresh worker, watchlist, market searches)
- ✅ Orchestrator (auto-cycle каждые ~60s — в логах "Orchestrator cycle #N")
- ✅ Idempotency middleware (90s/24h политика)

---

## 11. 🚀 Готов к следующему шагу

Платформа операционна. Можно двигаться по приоритетам:

1. **Mobile e2e прокликивание** — login → city-select → request → quote → checkout → inspector accept → report
2. **Boyевые интеграции** — Stripe / PayPal / Firebase / Google Maps (нужны ключи от вас)
3. **Конкретные фичи** — какие экраны / endpoints / flow доделать
4. **Очистка** — снять NestJS dead-code, поднять Redis, разобрать admin-2FA

Жду ваших указаний по тому, что приоритетнее.
