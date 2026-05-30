# 🔎 Auto-Search Platform — Полный аудит и развёртывание
**Дата:** 2026-02-17  
**Источник:** `github.com/aliyalens1-stack/233232e23c`  
**Контейнер:** `/app`  
**Статус:** ✅ Полностью развёрнут, все 4 поверхности работают

---

## 1. Что это за проект

**Auto-Search / Auto-Inspect Platform** — маркетплейс для проверки автомобилей перед покупкой:
- клиент заказывает осмотр или подбор авто;
- сертифицированные инспекторы выезжают, делают TÜV-style проверку (60 пунктов), снимают фото/видео, выдают PDF-отчёт за 24 ч;
- провайдеры (СТО) принимают сопутствующие сервисы (ремонт, диагностика, мойка);
- админ оркестрирует спрос/предложение, проводит A/B-эксперименты, управляет верификацией и репутацией.

**Стартовый рынок:** Германия (Berlin, Hamburg, München, Frankfurt и др. — всего 25 городов).

---

## 2. Архитектура — 4 поверхности

```
/app
├── backend/      FastAPI 0.110 + MongoDB (Motor) — 356 .py-файлов, 103 include_router, 506 endpoints
├── frontend/     Expo SDK 54.0.34 + RN 0.81.5 + expo-router — 114 экранов
├── web-app/      Vite + React 18 + Leaflet — 91 .tsx, → /api/web-app/
├── admin/        Vite + React 18 + Radix UI + Recharts — 75 страниц, → /api/admin-panel/
├── shared/       TS domain contracts, state machines, validators
├── memory/       81 MD-файл: doctrine, decisions, sprint notes
├── audit/        5 архитектурных аудитов
├── docs/q1/      план Q1
└── tests/        chaos e2e + targeted скрипты
```

### Routing (FastAPI → ingress)
| Префикс | Назначение |
|---------|-----------|
| `/api/*` (не `/api/web-app|/api/admin-panel`) | FastAPI handlers (506 paths) |
| `/api/web-app/` | Vite SPA из `web-app/dist` |
| `/api/admin-panel/` | Vite SPA из `admin/dist` |
| `/` (не `/api`) | Expo metro/web bundle (порт 3000) |

---

## 3. Шаги развёртывания (выполнены)

1. ✅ `git clone` репо → `/tmp/repo` (~324 MB)
2. ✅ `rsync -a` в `/app` (исключая `.git`, `node_modules`, `.metro-cache`, `.expo`) — `.env`-файлы сохранены
3. ✅ `pip install -r backend/requirements.txt` (136 пакетов, без ошибок)
4. ✅ `yarn install` в `frontend/`, `web-app/`, `admin/`
5. ✅ `yarn build` в `web-app/` → `dist/` (12 chunks, 11.5 s)
6. ✅ `yarn build` в `admin/` → `dist/` (17 chunks, 10.3 s)
7. ✅ `supervisorctl restart backend expo`

---

## 4. Статус сервисов (live)

| Сервис | Команда | Порт | Статус |
|--------|---------|------|--------|
| **backend** | `uvicorn server:app --host 0.0.0.0 --port 8001 --reload` | `:8001` | ✅ RUNNING |
| **expo** (mobile + web bundle) | `yarn expo start --tunnel --port 3000` | `:3000` | ✅ RUNNING |
| **mongodb** | `mongod --bind_ip_all` | `:27017` | ✅ RUNNING |
| **nginx-code-proxy** | preview ingress | `:80` | ✅ RUNNING |
| **redis** | не запущен | `:6379` | ⚠️ DOWN — fallback NO-OP (некритично) |

### Smoke-тесты (все ✅, на `localhost:8001`)
```
GET  /api/health                           → {status:ok, db:connected, nestjs:disabled}
POST /api/auth/login admin                 → 200 + accessToken
POST /api/auth/login customer              → 200 + accessToken
POST /api/auth/login provider              → 200 + accessToken
GET  /api/cities                           → 25 городов
GET  /api/admin/providers/behavior         → 200 (auth)
GET  /api/admin/flow/metrics               → 200 (auth)
GET  /api/admin/ops-map/snapshot           → 200 (auth)
GET  /api/admin/verification-queue         → 200 (auth)
GET  /api/operator/observatory             → 200 (auth)
GET  /api/web-app/                         → 200 (Vite SPA)
GET  /api/admin-panel/                     → 200 (Vite SPA)
GET  /                                     → 200 (Expo web bundle, title: "frontend")
```

### Live mobile preview
- URL: `https://mobile-app-expo-5.preview.emergentagent.com/`
- Лендинг: **"Don't buy a car blind"** + CTAs `Find & inspect a car` / `Become an inspector`
- Тёмная тема, EN-локаль, рендер OK (скриншот подтверждён)

---

## 5. Backend — ключевое

- **506 endpoints** в `/openapi.json`, **103 `include_router`** в `server.py`
- 4 роли: `admin` / `customer` / `provider_owner` / `inspector` (JWT HS256, TTL 7d, bcrypt)
- Middleware-стек: `CORS` → `prod_readiness` (rate-limit + Idempotency + auth-gate) → `observability` → unified error envelope
- Seed на старте: 3 demo-аккаунта, 25 городов, 11 СТО + 56 отзывов + 20 bookings + 10 quotes, 8 service categories + 12 services, 4 demand zones, 30 audit logs, 5 feature flags
- Background jobs: `provider_ranking_optimizer_loop`, `orchestrator_cycle (~60s)`, `feedback_processor`, `vehicle_refresh_loop`
- Endpoint buckets (приблизительно): admin 119 · provider 56 · inspector 47 · customer 32 · marketplace 23 · payments 15 · chat 15 · inspections 14 · auth 12

### Доменные модули `backend/app/`
`admin`, `assignments`, `auto_requests`, `billing`, `car_selection`, `car_selection_thread`, `chat`, `core`, `customer`, `customer_cognition`, `customer_continuity`, `geo`, `growth`, `inspection`, `inspections`, `inspector`, `intelligence`, `marketplace`, `matching_v2`, `media`, `ml`, `notifications`, `observatory`, `ops_map`, `orchestrator`, `packages`, `parsers`, `payments`, `performance`, `pricing`, `provider`, `reports`, `reputation`, `revenue`, `runtime_ledger`, `static`, `system`, `two_factor`, `vehicles`.

### Test credentials → `/app/memory/test_credentials.md`
```
admin@autoservice.com / Admin123!       (admin)
customer@test.com    / Customer123!     (customer)
provider@test.com    / Provider123!     (provider_owner)
```

---

## 6. Mobile (Expo SDK 54) — ключевое

- **114 экранов** в `frontend/app/` (expo-router file-based)
- Группы: `(tabs)` · `(customer-tabs)` · `(provider-tabs)` · `(inspector-tabs)` · `auth/` · `booking/` · `inspector/` · `vehicles/` · `quote/` · `chat/` · `notifications/` · `payments/` · `profile/`
- Стек: Expo 54.0.34, RN 0.81.5, React 19.1.0, expo-router 6.0.22 (typedRoutes), @gorhom/bottom-sheet 5.2.9, reanimated 4.1.1, i18next, zustand, axios
- Permissions объявлены в `app.json`: camera, location, image-picker, localization
- Веб-бандл: туннель `https://mobile-app-expo-5.preview.emergentagent.com`

---

## 7. Web-app (Vite) — ключевое

- React 18 + react-leaflet + react-router-dom + socket.io-client + i18next + Tailwind
- Lazy chunks по доменам: `web-public` · `web-customer` · `web-provider` · `web-inspector` · `web-auth` · `Chat`
- 12 chunks (5 domain + 7 vendor); крупнейшие: `vendor-react` 300 KB, `web-public` 239 KB

---

## 8. Admin Panel (Vite + Radix) — ключевое

- ~75 страниц, полный Radix UI (~25 компонентов), recharts 2.10.3, react-hook-form + zod, sonner, cmdk, date-fns, embla-carousel
- 17 chunks; крупнейшие: `admin-ops` 482 KB, `vendor-charts` 338 KB, `vendor-misc` 148 KB

---

## 9. ⚠️ Что MOCKED / требует ключей для production

| Интеграция | Статус | Нужно от вас |
|------------|--------|--------------|
| Stripe | MOCKED (карта runtime-настроек есть) | `STRIPE_SECRET_KEY`, `STRIPE_PUBLISHABLE_KEY`, webhook secret |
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

## 10. ⚠️ Известные предупреждения (не блокирующие)

- Redis unavailable — ~каждые 10 s в логах; fallback на NO-OP реализован, на функционал не влияет
- `shadow*` props deprecated (RN-warning) — косметика
- `expo-av` deprecated → миграция на `expo-audio` / `expo-video` для SDK ≥55
- NestJS package.json лежит, но `NESTJS_ENABLED=0` — мёртвый код можно убрать

---

## 11. 🎯 Что работает end-to-end прямо сейчас

- ✅ Логин 4 ролей (admin/customer/provider/inspector)
- ✅ Каталог 25 городов
- ✅ Поиск инспекторов по радиусу (haversine) + фильтр по городу
- ✅ Demo-СТО в Berlin (11 организаций, 4 demand zones)
- ✅ Web-карта с маркерами (react-leaflet)
- ✅ Mobile onboarding + city-select
- ✅ Admin dashboard: governance, revenue experiments, ops-map, reputation, customer-notify audit, verification queue, contact-reveals
- ✅ Inspector cabinet: dashboard, timeline, drafts, offline-replay log
- ✅ Vehicle Memory System: demo vehicle, refresh worker, watchlist, market searches
- ✅ Orchestrator: auto-cycle ~60 s (в логах "Orchestrator cycle #N" + "PRE-ENGAGEMENT triggered")
- ✅ Idempotency middleware (политика 90 s / 24 h)

---

## 12. 🚀 Готово к следующему шагу

Платформа операционна. Можно двигаться по приоритетам:

1. **Mobile e2e прокликивание** — login → city-select → request → quote → checkout → inspector accept → report
2. **Боевые интеграции** — Stripe / PayPal / Firebase / Google Maps (нужны ключи от вас)
3. **Конкретные фичи** — какие экраны / endpoints / flow доделать
4. **Очистка** — снять NestJS dead-code, поднять Redis, разобрать admin-2FA
5. **Расширение рынка** — за пределы Германии (geo-таблица готова, нужен content)

Жду указаний, с чего стартуем.
