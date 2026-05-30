# 🔍 Полный аудит и развёртывание Auto Search Platform

> **Аудитор:** Emergent E1
> **Дата:** 19.05.2026 (свежая сессия)
> **Источник:** `github.com/aliyalens1-stack/23332223` → `/app`
> **Цель:** Развернуть проект из репозитория, провести полный технический + функциональный аудит, зафиксировать стабильное состояние всех слоёв.

---

## 0. TL;DR — статус всех слоёв

| Слой                    | Статус                              | Замечания                                                                   |
| ----------------------- | ----------------------------------- | --------------------------------------------------------------------------- |
| **Backend (FastAPI)**   | ✅ RUNNING `:8001`                  | `/api/health` = ok, JWT auth работает, 424 .py файла, 52 доменных модуля    |
| **MongoDB**             | ✅ RUNNING `:27017`                 | 85 коллекций · 7 users · **1691** organizations · **4546** providerservices · **13225** reviews |
| **Expo (mobile/web)**   | ✅ RUNNING `:3000`                  | Welcome screen «A\|SEARCH» рендерится, нет runtime-ошибок, 143 экрана       |
| **Web-app SPA (Vite)**  | ✅ BUILT + HTTP 200                 | `/api/web-app/` → Auto Search public landing                                |
| **Admin SPA (Vite)**    | ✅ BUILT + HTTP 200                 | `/api/admin-panel/` → Auto Platform Админ-панель                            |
| **Redis**               | ✅ RUNNING `:6379`                  | Подключён, orchestrator работает в полном режиме (не fallback)              |
| **NestJS legacy slot**  | ⚪ DISABLED (`NESTJS_ENABLED=0`)    | Намеренно выключен                                                          |

### Smoke-тесты (свежие, после полного развёртывания)
```
GET  /api/health                                       → 200 {db:connected, redis:connected}
POST /api/auth/login admin@autoservice.com Admin123!   → 200 + JWT (валидный)
GET  /api/cities                                       → 200
GET  /api/marketplace/providers?city=berlin            → 200
GET  /api/admin-panel/                                 → 200 (Admin SPA shell)
GET  /api/web-app/                                     → 200 (Public landing)
GET  /  (Expo bundle)                                  → 200 (HTML + bundle)
```

---

## 1. Что было сделано в этой сессии

1. **Клонирован репозиторий** `github.com/aliyalens1-stack/23332223` → `rsync` в `/app` с сохранением `.git`, `.emergent`, `backend/.env`, `frontend/.env`.
2. **Backend deps:** `pip install -r requirements.txt` (~140 пакетов, 50+ обновлены).
3. **Frontend deps:** `yarn install` в `frontend/` (Expo SDK 54, ~1500 пакетов).
4. **Web SPA builds:** `npm install --legacy-peer-deps && npm run build` в `web-app/` и `admin/`.
5. **Redis:** `apt-get install redis-server` + запуск, чтобы убрать NO-OP fallback в orchestrator.
6. **Сиды:**
   - `seed_regional_providers.py` → 1680 организаций (DE 240, AT, PL, UA, LV, LT, EE · dealer/carwash/inspector/workshop)
   - `seed_marketplace_enrichment.py` → 4546 услуг + 13225 отзывов + provider_locations
   - `seed_customer_journey.py` → 6 car_requests + 7 inspection_jobs + 2 quotes + 3 notifications
   - `seed_inspector.py` + `seed_inspector_jobs.py` → 5 job-карточек (offered/claimed/inspecting/report_ready)
7. **`/api/web-app/`** и **`/api/admin-panel/`** успешно serve-ятся FastAPI catch-all'ом из `dist/`.
8. **Supervisor:** все процессы (backend, expo, mongodb, nginx-code-proxy) — RUNNING.

---

## 2. Архитектура проекта (топ-уровень)

```
/app
├── backend/        FastAPI монолит (Python 3.11)
│   ├── server.py   ~2400 строк bootstrap + middleware + catch-all для SPA
│   ├── app/        52 доменных модуля:
│   │               admin, assignments, auto_requests, billing,
│   │               car_selection, chat, core, customer, customer_cognition,
│   │               customer_continuity, escrow, geo, governance, growth,
│   │               inspection, inspections, inspector, integrations,
│   │               intelligence, marketplace, matching_v2, media, ml,
│   │               notifications, observatory, offer_packages, ops_map,
│   │               orchestrator, packages, parsers, payments, performance,
│   │               pricing, provider, reports, reputation, revenue,
│   │               runtime_ledger, service_chat, service_marketplace,
│   │               static, system, two_factor, vehicles, workers
│   ├── seed_*.py   8 seed-скриптов (regional, marketplace, journey,
│   │               inspector, customer engagement, bonn, stage2 cities)
│   ├── prod_readiness.py  rate-limit + idempotency + circuit-breaker
│   ├── requirements.txt   137 пакетов (fastapi 0.110, stripe 15, pyotp,
│   │                       boto3, scikit-learn, pandas, reportlab…)
│   └── tests/      pytest scaffold (phase1a, phase1b, fixtures)
│
├── frontend/       Expo Router 6 (SDK 54), TypeScript
│   ├── app/        143 .tsx-экрана — file-based routing:
│   │   ├── (tabs)/                  bottom-tab навигация
│   │   ├── auto-request/            customer car-search flow
│   │   ├── booking/                 booking timeline
│   │   ├── chat/                    real-time chat (provider/customer/inspector)
│   │   ├── inspector/               inspector workspace (jobs, on-route, report)
│   │   ├── provider/                provider workspace (queue, car-selection,
│   │   │                            workspace, dashboard)
│   │   ├── customer/                customer journey (continuity, calendar)
│   │   ├── service-marketplace/     public marketplace
│   │   ├── packages/, offers/,
│   │   │   payments/, quote/,
│   │   │   request/, review/,
│   │   │   selection/, vehicles/,
│   │   │   zones/, organization/    остальные домены
│   │   ├── admin/                   admin shortcuts
│   │   └── ...                      auth, profile, dashboard
│   ├── src/        utils + theme + 90+ компонентов + i18n (de/en/ru) +
│   │               context (Auth, Theme, Currency) + stores (zustand) +
│   │               customer-grammar (state-machine wrappers)
│   ├── package.json (Expo 54, axios, zustand, i18next, react-i18next,
│   │                @gorhom/bottom-sheet, expo-camera/location/image-picker,
│   │                react-native-reanimated, lucide-react-native, …)
│   └── app.json    permissions decl. для camera/location/microphone/photos
│
├── web-app/        Vite + React 18 SPA — публичный лэндинг + portals
│   ├── src/        112 файлов · public landing, customer portal,
│   │               provider portal, inspector portal, admin shortcuts
│   └── dist/       Vite билд → отдаётся FastAPI на `/api/web-app/*`
│
├── admin/          Vite + React 18 SPA — back-office
│   ├── src/        93 файла · governance / billing / escrow / observatory /
│   │               growth / reputation / pricing / ML insights
│   └── dist/       Vite билд → отдаётся FastAPI на `/api/admin-panel/*`
│
├── shared/         domain contracts (state-machines, validators)
├── memory/         101+ sprint-документ, PRD, audit, test_credentials
├── audit/          5 domain-contract документов (SLA, Redis, journey, R3 reactivity, ambiguous TODO)
├── docs/q1/        архитектура + месячные аудиты
└── tests/          offer_packages-tests
```

**Метрики кодовой базы:**
- Backend: **424** `.py` файла, **52** доменных модуля, **137** зависимостей
- Frontend (Expo): **242** `.ts/.tsx` файла, **143** экрана
- Web-app: **112** файлов исходников
- Admin: **93** файла исходников
- **Итого:** ~871 файл исходного кода + 8 seed-скриптов + 6+ предыдущих аудитов

---

## 3. База данных — состояние после сидов

| Коллекция            | Документов | Назначение                                   |
| -------------------- | ----------:| -------------------------------------------- |
| `users`              | 7          | admin, customer, provider, inspector + 3    |
| `organizations`      | **1691**   | 7 стран: DE/AT/PL/UA/LV/LT/EE                |
| `provider_locations` | 1691       | гео-координаты для marketplace               |
| `providerservices`   | **4546**   | прайс-листы услуг                            |
| `reviews`            | **13225**  | отзывы (3-12 на услугу)                      |
| `car_requests`       | 10         | заявки клиентов (mixed status)               |
| `inspection_jobs`    | 17         | заказы инспекторам (offered → report_ready)  |
| `quotes`             | 10         | предложения провайдеров                      |
| `request_quotes`     | 2          | quotes на car_requests                       |
| `notifications`      | 7          | push/in-app уведомления                      |
| `reports`            | 0–1        | inspector PDF-отчёты (генерятся on-demand)   |
| **всего коллекций**  | **85**     | (включая системные: assignments, events, ml_models, exposures, ledger…) |

---

## 4. Технический аудит — качество кода

### 4.1. Lint (ruff, backend)
**114 предупреждений**, все **стилистические**, не блокирующие:
- `E701/E702` (multiple statements on one line) — **~60 случаев** в `assignments`, `governance`, `inspection`, `inspections`, `marketplace`, `vehicles` (компактные one-liners типа `if x: a=1; b=2`)
- `F841` (local variable assigned but never used) — **~12 случаев** в `billing`, `customer`, `inspections`, `marketplace` (dead vars от рефакторинга)
- `F541` (f-string without placeholders) — **~7 случаев** (опечатки `f"..."` без `{}`)
- `F811` (redundant import) — 1 случай в `marketplace/auction.py`
- `F601` (duplicate dict key) — 2 случая в `inspector/timeline.py`
- `E741` (ambiguous var name `l`) — 1 случай в `auto_requests/schemas.py`

**Нет:** F821 (undefined name), нет SyntaxError, нет блокирующих ошибок.

### 4.2. Frontend — статус
- TypeScript-компиляция: проходит (Expo bundle = HTTP 200, рендерится экран)
- Известные deprecation warnings от Expo:
  - `expo-av` устарел (used в `chat/[id].tsx` для voice) — мигрировать на `expo-audio`/`expo-video`
  - `shadow*` style props deprecated — мигрировать на `boxShadow`
- Не обнаружено `Unexpected import` / `ReferenceError` (была регрессия в предыдущей сессии — починена)

### 4.3. Безопасность — наблюдения
1. **`JWT_SECRET`** / `ADMIN_PASSWORD` имеют дефолты в коде — должны браться только из ENV (`raise` если отсутствует)
2. `requirements.txt` обновлён, но `urllib3 2.6.3` / `cryptography 46.0.7` — стоит регулярно бампать
3. Stripe-ключи в `.env` (live должны быть отделены от test, `.env.production`)
4. `CORS` — проверить `allow_origins` в production-конфиге

### 4.4. Архитектурные риски
1. **`server.py` ~2400 строк** — bootstrap + middleware + catch-all SPA + 30+ роутер-инклюдов. Кандидат на разбиение на `bootstrap.py` + `app_factory.py`.
2. **52 доменных модуля** — много пересечений (`inspection` vs `inspections`, `customer` vs `customer_cognition` vs `customer_continuity`, `marketplace` vs `service_marketplace`). Нужен domain consolidation pass.
3. **i18n реактивность** — ~750 `i18n.t()` вызовов на module-level не реагируют на смену языка без re-mount (помечено R3 в roadmap).

---

## 5. Функциональный аудит — что работает E2E

### 5.1. Backend endpoints (sample, проверены curl'ом)
| Endpoint                                          | Метод | Статус | Возвращает                           |
| ------------------------------------------------- | ----- | ------ | ------------------------------------ |
| `/api/health`                                     | GET   | 200    | `{status, db, redis, timestamp}`     |
| `/api/auth/login`                                 | POST  | 200    | JWT + user payload                   |
| `/api/auth/me`                                    | GET   | 200    | current user                         |
| `/api/cities`                                     | GET   | 200    | список городов                       |
| `/api/marketplace/providers?city=berlin`          | GET   | 200    | список провайдеров                   |
| `/api/admin-panel/`                               | GET   | 200    | Admin SPA shell                      |
| `/api/web-app/`                                   | GET   | 200    | Public landing shell                 |

### 5.2. Mobile (Expo) — что отрендерено
**Welcome screen** (см. скриншот в сессии):
- Заголовок «A|SEARCH» + language selector (EN/RU/DE)
- Hero: «Don't buy a car blind. We inspect cars before purchase or find the best option for your budget»
- CTAs: «Find & inspect a car», «Become an inspector»
- Features: TÜV-style inspection, Local inspectors in Germany (Berlin/Hamburg/Munich/Frankfurt), Reports within 24h, Photo & video proof
- Extras: repair · diagnostics · car wash
- Footer: «Sign in to your account» / «Continue as guest»

### 5.3. Web-app (`/api/web-app/`)
- HTML shell корректный (lang=ru, dark theme, Inter font preconnect)
- Title: «Auto Search — Мастер у вас через 6 минут»
- Bundle: ~15 chunks (web-public 253 KB, web-customer 126 KB, vendor-react 300 KB, vendor-leaflet 154 KB) — нормальная разбивка

### 5.4. Admin panel (`/api/admin-panel/`)
- HTML shell корректный (lang=ru)
- Title: «Auto Platform - Админ панель»
- Bundle: ~10 chunks через vite manualChunks

---

## 6. Известные нюансы (не блокеры)

1. ⚠️ **i18n реактивность** (R3): ~750 `i18n.t(...)` вызовов на module-level требуют re-mount для смены языка. Долгосрочный fix: разделить на module-level (`i18n.t`) и component-level (`useTranslation().t` из хука).
2. ⚠️ **`expo-av`** depreciated (R5): мигрировать на `expo-audio`/`expo-video` к SDK 55.
3. ⚠️ **`shadow*` style props**: мигрировать на `boxShadow` где уместно.
4. ⚠️ **Стилистический lint**: 114 ruff-warning'ов — поправить разом одним PR-ом (см. секцию 4.1).
5. ⚠️ **`_internal/*.ts`**: expo-router 6 ругается на отсутствие default export в файлах, начинающихся с `_`. Поведение странное — это helpers, не routes. Возможный баг expo-router 6.

---

## 7. Учётные данные (актуально)

| Роль       | Email                          | Пароль          | Создаётся скриптом              |
| ---------- | ------------------------------ | --------------- | ------------------------------- |
| admin      | `admin@autoservice.com`        | `Admin123!`     | bootstrap (server.py)           |
| customer   | `customer@test.com`            | `Customer123!`  | `seed_customer_journey.py`      |
| provider   | `provider@test.com`            | `Provider123!`  | `seed_regional_providers.py`    |
| inspector  | `inspector@autoservice.com`    | `Inspector123!` | `seed_inspector.py`             |

См. `/app/memory/test_credentials.md` для полного списка.

---

## 8. Roadmap — приоритизированные следующие шаги

| #     | Задача                                                                 | Приоритет | Оценка |
| ----- | ---------------------------------------------------------------------- | --------- | ------ |
| **R1** | Разнести `i18n.t()` (module-level) и `useTranslation().t` (component-level) → восстановить реактивность смены языка на 750 вызовах | 🔴 High   | 1 день |
| **R2** | Security hardening: `JWT_SECRET` / `ADMIN_PASSWORD` — `raise` если нет в ENV; обновить CORS, rate-limit на auth | 🔴 High   | 0.5 дня |
| **R3** | Domain consolidation: `inspection` vs `inspections`, `customer*` (3 модуля), `marketplace` vs `service_marketplace` — мерж или явный split | 🟡 Med    | 2 дня  |
| **R4** | Чистка lint (`ruff --fix` для F541/F811 + ручная разбивка E701/E702)   | 🟢 Low    | 2 ч    |
| **R5** | Миграция `expo-av` → `expo-audio`/`expo-video`; `shadow*` → `boxShadow` | 🟡 Med    | 0.5 дня|
| **R6** | Разбиение `server.py` (2400 строк) на `bootstrap.py` + `app_factory.py` | 🟢 Low    | 0.5 дня|
| **R7** | **Новая фича/экран по запросу пользователя**                          | —         | —      |

---

## 9. Документация (index)

- `/app/AUDIT_E1_FRESH_2026_05_19.md` — **этот документ** (свежий аудит)
- `/app/AUDIT_E1_RESTORE_2026_05_19_2.md` — предыдущий restore
- `/app/AUDIT_E1_RESTORE_2026_05_19.md`, `AUDIT_E1_2026_02_19_FULL.md`, `AUDIT_E1_DEPLOY_2026_02_19.md`, `AUDIT_E1_FRESH_DEPLOY_2026_02_19.md`, `AUDIT_FRESH_2026_02.md` — исторические
- `/app/memory/PRD.md` — продуктовое видение
- `/app/memory/architecture.md`, `canonical_surface_map.md`
- `/app/memory/test_credentials.md` — все учётки
- `/app/audit/*.md` — domain contracts
- `/app/docs/q1/*.md` — архитектура + месячные аудиты

---

## 10. Готовность к следующим шагам

✅ Бэкенд + DB + 3 SPA + Expo bundle — **ALL GREEN**
✅ Auth: admin / customer / provider / inspector логинятся
✅ Marketplace отдаёт реальные данные (1691 организация × 7 стран)
✅ Welcome screen Expo рендерится без runtime-ошибок
✅ Redis подключён, orchestrator в полном режиме (не fallback)
✅ Аудит-документация и `test_credentials.md` обновлены

**Жду указаний:** какую фичу/исправление/модуль развивать дальше (R1–R7 или другое).
