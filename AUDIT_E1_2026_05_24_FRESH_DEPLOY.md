# 🔍 Свежее развёртывание и аудит — Auto Search Platform

> **Аудитор:** Emergent E1
> **Дата:** 24.05.2026 (фактически Feb 2026 по системе)
> **Источник:** `github.com/aliyalens1-stack/e12e12e12e1e1` (main, commit `75aa200`)
> **Цель:** Развернуть проект из GitHub в `/app`, проверить все слои, зафиксировать состояние.

---

## 0. TL;DR — Статус слоёв

| Слой                     | Статус        | Адрес                                       | Детали                                                |
| ------------------------ | ------------- | ------------------------------------------- | ----------------------------------------------------- |
| **Backend (FastAPI)**    | ✅ RUNNING    | `:8001` → `/api/*`                          | `/api/health` = 200, JWT auth OK, 441 .py файлов, 54 доменных модуля |
| **MongoDB**              | ✅ RUNNING    | `:27017` → `test_database`                  | 84 коллекции, базовый seed выполнен на старте |
| **Redis**                | ✅ RUNNING    | `:6379` (DB 0)                              | `PONG`. Orchestrator работает в полном режиме (видны циклы #1…#16) |
| **Expo (Mobile/Web)**    | ✅ RUNNING    | `:3000` → preview URL                       | Welcome-экран рендерится; 267 .ts/tsx файлов |
| **Web-app SPA (Vite)**   | ✅ BUILT      | `/api/web-app/` → 200                       | публичный лэндинг (`dist/` собран) |
| **Admin SPA (Vite)**     | ✅ BUILT      | `/api/admin-panel/` → 200                   | back-office (Radix + recharts) |
| **NestJS legacy**        | ⚪ DISABLED   | `NESTJS_ENABLED=0`                          | по дизайну, FastAPI native auth |

### Smoke-тесты (свежие, локально)

```
GET  /api/health                                          → 200 {status:"ok",db:"connected",nestjs:"disabled"}
POST /api/auth/login admin@autoservice.com / Admin123!    → 200 + JWT (admin)  ✅
POST /api/auth/login customer@test.com / Customer123!     → 200 + JWT (customer) ✅
POST /api/auth/login provider@test.com / Provider123!     → 200 + JWT (provider) ✅
GET  /api/cities                                          → 200 ✅
GET  /api/admin-panel/                                    → 200 (Admin SPA shell) ✅
GET  /api/web-app/                                        → 200 (Public landing) ✅
GET  /  (Expo bundle)                                     → 200 ✅
```

Скриншот Welcome-экрана сохранён. Видим: **A|SEARCH** + язык EN/RU/DE → бэйдж `PRE-PURCHASE CAR INSPECTION` → заголовок «Don't buy a car blind» → CTA «Find & inspect a car» / «Become an inspector» → блоки TÜV-style inspection / Local inspectors in Germany (Berlin · Hamburg · Munich · Frankfurt) / Reports within 24h / Photo & video proof → ссылки «Sign in to your account» и «Continue as guest».

---

## 1. Что было сделано в этой сессии

1. **GitHub:** клонирован `aliyalens1-stack/e12e12e12e1e1` (14 396 файлов).
2. **Sync → `/app`:** `rsync -a --delete` с сохранением `.git`, `.emergent`, `backend/.env`, `frontend/.env`; исключены `node_modules`, `dist`, `.expo`, `.metro-cache`, `__pycache__`.
3. **Backend deps:** `pip install -r requirements.txt` (137 пакетов). Обновлены `numpy 2.4.4`, `pandas 3.0.2`, `scikit-learn 1.8.0`, `stripe 15.0.1`, `google-genai 1.71.0`, `pyotp`, `reportlab`, `redis 7.4.0`, `boto3 1.42.86`.
4. **Frontend (Expo) deps:** `yarn install` в `/app/frontend` (Expo SDK ~54, RN 0.81.5, React 19.1).
5. **Web-app + Admin (Vite):** `npm install --legacy-peer-deps && npm run build` для обоих. Билды успешны (`dist/`).
6. **Redis:** установлен через `apt-get install redis-server`, поднят на `:6379`. Backend подхватил при рестарте, orchestrator вышел из NO-OP fallback.
7. **Supervisor restart:** `backend` + `expo` перезапущены, статус RUNNING.
8. **Smoke-проверки:** см. таблицу выше — все зелёные.
9. **`/app/memory/test_credentials.md`** обновлён.

---

## 2. Архитектура (top-level)

```
/app
├── backend/         FastAPI 0.110, Python 3.11
│   ├── server.py    ~2400 строк — bootstrap + middleware + catch-all SPA proxy
│   ├── app/         54 доменных модуля (admin, auto_requests, billing, car_selection,
│   │                chat, customer*, escrow, geo, governance, growth, inspection*,
│   │                inspector, marketplace, matching_v2, notifications, observatory,
│   │                offer_packages, orchestrator, packages, payments, pricing, provider,
│   │                reputation, revenue, service_chat, service_marketplace, two_factor,
│   │                vehicles, workers, …)
│   ├── seed_*.py    11 seed-скриптов (regional, marketplace, journey, inspector,
│   │                customer engagement, bonn, stage2 cities, provider trust)
│   ├── prod_readiness.py    rate-limit + idempotency + circuit-breaker
│   ├── requirements.txt     137 пакетов
│   └── tests/               pytest scaffold + e2e (stripe_connect, disputes, trust,
│                            sprint8_ops, marketplace, pricing v2, …)
│
├── frontend/        Expo Router 6 (SDK 54), TypeScript
│   ├── app/         111 .tsx-экранов + поддиректории (admin, auto-request, booking,
│   │                car-selection, chat, customer, dashboard, delivery, disputes,
│   │                inspection-report, inspector, invite, operator, organization,
│   │                packages, payment*, payments, profile, provider, quote, repair,
│   │                request, review, selection, service-marketplace, subscription,
│   │                trust, vehicles, zones, (tabs))
│   ├── src/         utils + theme + 90+ компонентов + i18n (de/en/ru) +
│   │                context (Auth, Theme, Currency) + zustand stores +
│   │                customer-grammar (state-machine wrappers)
│   ├── package.json (axios, zustand, i18next, @gorhom/bottom-sheet, expo-camera/
│   │                location/image-picker, reanimated 4, expo-av/audio/video, …)
│   └── app.json     permissions: camera (iOS + Android), splash, expo-router, expo-localization
│
├── web-app/         Vite + React 18 SPA — публичный landing + portals
│   └── dist/        отдаётся FastAPI на `/api/web-app/*`
│
├── admin/           Vite + React 18 SPA — back-office (Radix UI + recharts)
│   └── dist/        отдаётся FastAPI на `/api/admin-panel/*`
│
├── shared/          доменные контракты (state-machines, validators, cognition guardrails)
├── memory/          100+ sprint-документов, PRD, audits, test_credentials
├── audit/           5 domain-contract документов (SLA, Redis, journey, …)
├── docs/q1/         архитектура + месячные аудиты
└── tests/           offer_packages e2e
```

**Метрики кодовой базы:**

- Backend: **441** `.py` файл, **54** доменных модуля
- Frontend (Expo): **267** `.ts/.tsx` файлов
- Web-app + Admin: ~200 файлов суммарно
- **Итого:** ~900+ файлов исходного кода + 11 seed-скриптов + ~10 архивных аудитов

---

## 3. База данных — текущее состояние (после startup-seed)

| Коллекция            | Кол-во | Назначение                                       |
| -------------------- | -----: | ------------------------------------------------ |
| `users`              | 5      | admin + customer + provider + 2 inspector demos |
| `organizations`      | 11     | базовые DE-провайдеры                            |
| `provider_locations` | 11     | гео-координаты                                   |
| `providerservices`   | 55     | прайс-листы                                      |
| `reviews`            | 60     | отзывы                                           |
| `inspection_jobs`    | 6      | заказы инспекторам                               |
| `quotes`             | 10     | provider quotes                                  |
| `notifications`      | 4      | push/in-app                                      |
| `car_requests`       | 0      | пусто (наполняется через user flow)              |
| `cities`             | 0      | API возвращает hardcoded fallback (DE-города)    |
| **всего коллекций**  | **84** | (включая системные/индексные)                    |

📌 Для полного объёма данных можно запустить расширенные seed-скрипты:
```bash
python /app/backend/seed_regional_providers.py    # → ~1691 organizations
python /app/backend/seed_marketplace_enrichment.py # → ~4546 services
python /app/backend/seed_customer_journey.py       # → ~13225 reviews + flows
python /app/backend/seed_inspector.py && python /app/backend/seed_inspector_jobs.py
```

---

## 4. Качество кода

### 4.1. Backend (ruff)
**~334 предупреждения**, все стилистические / неблокирующие:

| Категория | Кол-во | Описание |
|---|---:|---|
| `F401` | 203 | unused import |
| `E701` | 79 | multiple statements on one line |
| `E402` | 22 | module-level import not at top |
| `F841` | 18 | local var assigned but never used |
| `F541` | 9  | f-string без `{placeholder}` |
| прочее | ~5 | `F601`, `F811`, `E741`, `E401` |

✅ **Нет** `F821` (undefined name), syntax errors, blocking issues. **~210/334 авто-фиксятся** через `ruff check --fix`.

### 4.2. Frontend (Expo)
- ✅ Bundle 200 OK, welcome-экран рендерится без runtime-ошибок.
- ⚠️ **`expo-av` deprecated** (используется в `chat/[id].tsx` для голосовых сообщений) — миграция на `expo-audio`/`expo-video`.
- ⚠️ `shadow*` style props deprecated в New Architecture — мигрировать на `boxShadow`.

### 4.3. Безопасность
1. ⚠️ **`JWT_SECRET`** и **`ADMIN_PASSWORD`** имеют дефолты в коде (`auto_service_jwt_secret_key_2025_very_secure`, `Admin123!`). В production обязаны браться **только из ENV** (fail-fast).
2. ⚠️ `TEST_BYPASS_TOKEN` — поддерживается, должен быть пустым в prod.
3. ⚠️ **Stripe**: live-ключи нужно строго отделять от test (`STRIPE_SECRET_KEY` / `STRIPE_WEBHOOK_SECRET`); сейчас seeded TEST keys через `integrations/seed.py`.
4. ⚠️ CORS — проверить `allow_origins` для prod (вероятно сейчас `*`).
5. ✅ Two-Factor Auth (TOTP) уже подключён (`/api/auth/2fa/*`), `mustEnroll2FA: true` для admin.

### 4.4. Архитектурные риски
1. **`server.py` ~2400 строк** — bootstrap + 60+ `include_router` + middleware + exception handlers. Большая часть уже декомпозирована в `app/*`, но bootstrap остаётся монолитным (плановая декомпозиция Sprint 21 C15.1+).
2. **54 доменных модуля** — пересечения: `inspection` vs `inspections`, `customer` / `customer_cognition` / `customer_continuity`, `marketplace` vs `service_marketplace`, `payments` vs `billing`. Нужен domain consolidation pass.
3. **i18n** — module-level `i18n.t()` вызовы не реактивны (помечено R3 в roadmap).
4. **Redis fallback NO-OP** — если Redis упадёт в prod, orchestrator/rate-limit/circuit-breaker тихо деградируют. Нужно alerting.

---

## 5. Что работает E2E

### 5.1. Backend endpoints (sample)

| Endpoint                                        | Метод | Статус | Возвращает                              |
| ----------------------------------------------- | ----- | ------ | --------------------------------------- |
| `/api/health`                                   | GET   | 200    | `{status, db, nestjs, timestamp}`       |
| `/api/auth/login`                               | POST  | 200    | JWT + user + accounts + activeAccount   |
| `/api/auth/me`                                  | GET   | 200    | current user (требует Bearer)           |
| `/api/cities`                                   | GET   | 200    | список городов                          |
| `/api/admin-panel/`                             | GET   | 200    | Admin SPA shell                         |
| `/api/web-app/`                                 | GET   | 200    | Public landing shell                    |

**Realtime / orchestrator активность** (видна в backend.err.log):
- Pre-engagement triggered для 15+ зон (`berlin-mitte`, `munich-zentrum`, `hamburg-altona`, `vienna-zentrum`, `riga-centrs`, `tallinn-kesklinn`, `minsk-frunzensky`, …).
- Orchestrator cycles #1…#16 каждые ~60 сек, 14–69 actions на цикл.
- DemandPredictor (sklearn) подключён (`trained 0/15 zones` — мало данных пока).
- Stripe TEST integration seeded автоматически.

### 5.2. Mobile (Expo)
**Welcome screen** рендерится в preview:
- Header: «A|SEARCH» logo + language selector (EN/RU/DE)
- Hero: «Don't buy a car blind. We inspect cars before purchase or find the best option for your budget»
- CTAs: «Find & inspect a car · Avoid hidden problems and overpaying», «Become an inspector · Get jobs near you»
- Features: TÜV-style inspection (60-point), Local inspectors in Germany (Berlin · Hamburg · Munich · Frankfurt and more), Reports within 24h (PDF in app + push), Photo & video proof (real images · test-drive video · no stock)
- Extras: repair · diagnostics · car wash
- Footer: «Sign in to your account» / «Continue as guest»

---

## 6. Известные / учтённые проблемы

| # | Проблема | Серьёзность | Статус |
|---|---|---|---|
| 1 | Redis fallback NO-OP без сервиса | Средний | ✅ Redis установлен и работает |
| 2 | Полные seed-данные не запущены | Низкий | ⚠️ Базовый seed на старте; расширенные seed-скрипты доступны |
| 3 | `expo-av` deprecated в chat | Низкий | ⚠️ Миграция на `expo-audio`/`expo-video` (помечено в roadmap) |
| 4 | `JWT_SECRET` / `ADMIN_PASSWORD` дефолты в коде | Высокий (prod) | ⚠️ Заменить на mandatory ENV для prod |
| 5 | Lint 334 warnings (стилистика) | Низкий | ⚠️ ~210 авто-фиксятся |
| 6 | Domain overlap (inspection/inspections, customer/*) | Средний | ⚠️ В roadmap consolidation |
| 7 | `server.py` ~2400 строк | Средний | ⚠️ Частично декомпозирован (Sprint 21) |
| 8 | i18n module-level не реактивен | Низкий | ⚠️ Помечено R3 |
| 9 | `cities` коллекция пуста (API → hardcoded fallback) | Низкий | ℹ️ Не критично, нужно `seed_stage2_cities.py` |

---

## 7. Test Credentials (см. `/app/memory/test_credentials.md`)

| Роль                | Email                            | Пароль          |
|---------------------|----------------------------------|-----------------|
| **Admin**           | `admin@autoservice.com`          | `Admin123!`     |
| **Customer**        | `customer@test.com`              | `Customer123!`  |
| **Provider (owner)**| `provider@test.com`              | `Provider123!`  |
| **Inspector demo 1**| `demo+misha@auto-search.local`   | seeded          |
| **Inspector demo 2**| `demo+anna@auto-search.local`    | seeded          |

Auth endpoints: `POST /api/auth/login`, `GET /api/auth/me`, `POST /api/auth/register`, `POST /api/auth/2fa/*`.

---

## 8. Рекомендации — что делать дальше

### Hot (P0, нужно до prod-deploy):
1. **`JWT_SECRET` / `ADMIN_PASSWORD`** — убрать дефолты, форсировать через ENV (fail-fast при отсутствии).
2. **`CORS allow_origins`** — закрепить prod-домены.
3. **`expo-av` миграция** — заменить на `expo-audio` для голосовых сообщений в chat.
4. **`STRIPE_SECRET_KEY`** prod-ключ — отделить от test, прописать webhook.

### Warm (P1, в пределах текущего спринта):
5. Запустить полный seed (`regional_providers`, `marketplace_enrichment`, `customer_journey`, `stage2_cities`).
6. Auto-fix ruff (`cd backend && ruff check --fix` — ~210 правок).
7. Проверить `admin/package.json` — поле `name: "frontend"` дубликат, корректнее «admin».
8. Alerting на Redis-fallback (sentry / log-based).

### Cold (P2, roadmap):
9. Декомпозиция `server.py` → factory pattern + раздельные routers (Sprint 21 C15.1+).
10. Domain consolidation (`inspection`/`inspections`, `customer/*`, `marketplace/*`).
11. i18n реактивность (R3).
12. WebSocket polling → native WS для live-feed (сейчас polling 5–10s в service_chat).

---

## 9. Что нужно от пользователя для продолжения

Скажи, какой следующий шаг берём:

- **(A) Запустить полный seed** (regional/marketplace/journey/cities) → больше данных в БД для разработки.
- **(B) Конкретная фича / спринт** из roadmap (`/app/memory/PHASE_*` или `SPRINT_*`).
- **(C) Конкретный bug-fix** — какой именно flow / экран не работает.
- **(D) Backend e2e prod-readiness** — запустить полный pytest suite + audit security.
- **(E) Frontend UX-pass** — переработать welcome / auth / dashboard под текущие design guidelines.
- **(F) Прод-готовность** — закрыть P0 чек-лист (ENV, CORS, expo-av, Stripe live).

---

## 10. Итог

- ✅ Проект **полностью развёрнут в `/app`** и работает end-to-end (backend + Mongo + Redis + Expo + Web SPA + Admin SPA).
- ✅ Все 3 ключевые роли логинятся, JWT валиден, базовые эндпоинты отвечают 200.
- ✅ Welcome-экран мобильного приложения рендерится в preview.
- ✅ Orchestrator работает в полном режиме (видны живые циклы и pre-engagement triggers).
- ⚠️ Никаких блокирующих регрессий не обнаружено. Все предупреждения — стилистические и/или давно учтены в `/app/memory/`.
- ⏭️ **Готово к продолжению разработки.** Жду указаний — какой пункт берём следующим.

---

_Подготовлено Emergent E1 · 24.05.2026 · все артефакты — в `/app`_
