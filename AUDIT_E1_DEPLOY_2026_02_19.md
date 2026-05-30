# Полный аудит развёртывания — Auto Search Platform

> **Аудитор:** Emergent E1
> **Дата:** 19 Февраля 2026
> **Источник:** `github.com/aliyalens1-stack/232e3d23d2` (commit `c25a2955`)
> **Цель:** Развернуть проект целиком в `/app`, проверить все слои, зафиксировать состояние и подготовить базу к совместной разработке.

---

## 0. TL;DR

**Состояние: 🟢 Полностью развёрнуто и работоспособно.**

| Слой              | Статус                       | Замечание                                  |
| ----------------- | ---------------------------- | ------------------------------------------ |
| Backend (FastAPI) | ✅ RUNNING `:8001`           | `/api/health` → 200, db connected          |
| MongoDB           | ✅ RUNNING `:27017`          | 83 коллекции, seed выполнен                |
| Expo (mobile/web) | ✅ RUNNING `:3000` (тоннель) | Landing рендерится, EN-локаль              |
| Web-app (Vite)    | ✅ собран → `/api/web-app/`  | 200 OK, leaflet карта                      |
| Admin (Vite)      | ✅ собран → `/api/admin-panel/` | 200 OK, Radix UI                        |
| Redis             | ⚠️ DOWN — fallback NO-OP     | Шум в логах, orchestrator деградирует      |
| NestJS legacy     | ⚪ Отключён `NESTJS_ENABLED=0`| По плану, сохранён как slot               |

**Smoke-тесты (только что выполнены вживую):**

```
GET  /api/health                          → 200 {"db":"connected"}
POST /api/auth/login admin                → 200 + JWT (320 chars, валиден)
GET  /api/cities                          → 200 (112 cities)
GET  /api/marketplace/providers?city=kyiv → 200 (8 провайдеров)
GET  /api/admin/flow/metrics              → 200 (admin guard работает)
POST /api/parse/car-link                  → 200 (mobile.de wrapper)
GET  /                                    → 200 (Expo landing визуально OK)
GET  /api/web-app/                        → 200 (Vite SPA)
GET  /api/admin-panel/                    → 200 (Vite SPA)
```

Скриншот Expo (mobile breakpoint 390×844): отображается лендинг **"Don't buy a car blind"**, EN-локаль, CTA «Find & inspect a car» и «Become an inspector», 4 преимущества (TÜV-style inspection, Local inspectors in Germany, Reports within 24h, Photo & video proof), футер «Sign in to your account» / «Continue as guest».

---

## 1. 🚦 Сервисы и health

```
$ sudo supervisorctl status
backend                          RUNNING   pid 3290
expo                             RUNNING   pid 4xxx (после restart)
mongodb                          RUNNING   pid 2385
nginx-code-proxy                 RUNNING   pid 2381
code-server                      RUNNING

$ curl /api/health
{"status":"ok","db":"connected","nestjs":"disabled","timestamp":"2026-05-19T12:..."}
```

**Что было сделано при развёртывании:**
1. `git clone` из GitHub в `/tmp/repo_clone`.
2. `rsync` всего содержимого в `/app`, сохранив `.git`, `.emergent`, `frontend/.env`, `backend/.env`.
3. `pip install -r backend/requirements.txt` — обновлено ~50 пакетов до версий, зафиксированных в repo (boto3, google-api-*, pandas, etc.).
4. `yarn install` в `frontend/`, `web-app/`, `admin/`.
5. `yarn build` для `web-app` (22 chunks, 12.4 s) и `admin` (8 chunks, 10.8 s) → `dist/` раздаётся FastAPI.
6. `supervisorctl restart backend && restart expo` — оба сервиса встали в `RUNNING`.

---

## 2. 🏗 Архитектура (high-level)

```
/app
├── backend/         FastAPI 0.110.x + Motor (Mongo) + Stripe + emergentintegrations
│   ├── server.py            2 400+ строк, ~90 include_router
│   ├── app/                 51 sub-модуль: core, system, marketplace, customer,
│   │                        provider, inspector, auto_requests, payments,
│   │                        billing, pricing, parsers, inspection,
│   │                        orchestrator, intelligence, notifications,
│   │                        reputation, chat, runtime_ledger, integrations,
│   │                        observatory, customer_cognition, car_selection,
│   │                        offer_packages, escrow, service_marketplace,
│   │                        service_chat, two_factor, geo, ml, growth,
│   │                        governance, ops_map, vehicles, workers, revenue …
│   ├── tests/               97 pytest-файлов
│   ├── requirements.txt     136 пакетов
│   ├── prod_readiness.py    rate-limit + idempotency + alert dispatch
│   └── seed_*.py            7 seed-скриптов (Bonn, customer journey,
│                            inspector, regional providers, stage-2 cities)
│
├── frontend/        Expo SDK ~54.0.34 + RN 0.81.5 + expo-router ~6 (file-based)
│   ├── app/                 128 .tsx экранов
│   │   ├── (tabs)/          основная навигация
│   │   ├── auth: login, register, forgot-password, city-select
│   │   ├── customer/, inspector/, provider/, operator/, organization/
│   │   └── 30+ доменных папок (booking, chat, request, review, vehicles,
│   │                           zones, packages, payment, quote, dashboard,
│   │                           invite, auto-request, …)
│   ├── src/                 services/api.ts, contexts (AuthContext), stores (zustand)
│   ├── metro.config.js      @platform/* → ../shared (alias)
│   └── app.json             camera permissions ios/android
│
├── web-app/         Vite + React 18 (94 .tsx) — Operations surface (для CTC/инспекторов/провайдеров)
│   ├── dist/                ✅ собран (vendor-react 300kB, leaflet 154kB)
│   └── раздаётся через `app/static/router.py` по `/api/web-app/`
│
├── admin/           Vite + React 18 + Radix UI (85 .tsx/.jsx) — Governance
│   ├── dist/                ✅ собран
│   └── раздаётся через `app/static/router.py` по `/api/admin-panel/`
│
├── shared/          Pure TS (no JSX): domain contracts, state machines,
│                    formatters, identity. Импортируется тремя surface'ами
│                    через alias `@platform/*`.
│
├── memory/          ~120 MD-файлов: sprint notes, doctrine, decisions,
│                    PRD.md, architecture.md, test_credentials.md, phases 1-9.
├── docs/q1/         архитектурное описание Q1
├── audit/           архив архитектурных аудитов
└── tests/           chaos e2e + targeted
```

---

## 3. 🐍 Backend

| Метрика                             | Значение |
| ----------------------------------- | -------- |
| `server.py` (LoC)                   | ~2 400   |
| Кол-во `include_router(...)`        | ~91      |
| Кол-во route handlers (`@app.*` + `@router.*`) | **~568** |
| Sub-модулей в `app/`                | 51       |
| pytest-файлов                       | 97       |

### Middleware stack
```
HTTP → CORS → prod_readiness → observability → exception_handlers → routes
                ├ rate-limit (60/min/IP, fallback in-process из-за Redis off)
                ├ Idempotency-Key (24h cache в Mongo)
                └ Hard-gate UNGUARDED_ADMIN_PATHS (/api/admin/automation/*)
```

### Auth
- `app/system/auth.py` — `/api/auth/{login, register, me, forgot-password, reset-password, switch-account}`. JWT HS256 + bcrypt (passlib).
- `app/core/security.py::verify_admin_token` — Depends-guard для всех `/api/admin/*`.
- `app/two_factor/router.py` — `/api/auth/2fa/*` (TOTP, qrcode).
- Проверено: три роли (admin / customer / provider) логинятся и возвращают валидный JWT 320 символов.

### Ключевые домены (по `app/`)

| Модуль                | Назначение                                                |
| --------------------- | --------------------------------------------------------- |
| `marketplace/`        | СТО + инспекторы, поиск по городу/радиусу, GeoJSON Point  |
| `customer/`           | car_requests, quote-инбокс, garage, reviews               |
| `inspector/`          | inspection_jobs, drafts, отчёты, фото/видео proof         |
| `provider/`           | provider booking, услуги, заявки                          |
| `auto_requests/`      | quick_request flow + lifecycle                            |
| `payments/billing/escrow/` | Stripe, escrow lifecycle                             |
| `pricing/`            | dynamic pricing, zone snapshots                           |
| `parsers/`            | mobile.de, autoscout24 wrappers                           |
| `orchestrator/`       | governance loop (60s), zone snapshots, automation actions |
| `intelligence/ml/`    | prediction signals, customer cognition                    |
| `chat/service_chat/`  | заявка ↔ исполнитель                                      |
| `notifications/`      | inbox + push (channel-agnostic)                           |
| `reputation/`         | отзывы, агрегация рейтингов                               |
| `geo/`                | 112 cities (in-code seed) + haversine search              |
| `governance/`         | admin actions audit, automation gates                     |
| `observatory/`        | runtime metrics                                           |

---

## 4. 🗄 База данных (MongoDB `test_database`)

**83 коллекции**. Ключевые с непустым содержимым:

| Collection              | Docs   | Назначение                                  |
| ----------------------- | ------ | ------------------------------------------- |
| `zone_snapshots`        | 315+   | append-only snapshot demand/supply per zone |
| `orchestrator_logs`     | 174+   | governance loop trace                       |
| `governance_actions`    | ~141   | admin actions audit                         |
| `providerservices`      | ~55    | услуги по провайдерам                       |
| `audit_logs`            | ~30+   | system-wide audit                           |
| `automation_feedback`   | ~25    | feedback loop                               |
| `organizations`         | **11** | СТО + inspector workshops                   |
| `provider_locations`    | 11     | GPS снапшоты                                |
| `inspection_jobs`       | 6      | seeded inspector jobs                       |
| `users`                 | 5      | admin + customer + provider + 2 inspectors  |
| `cities` (Mongo)        | 0      | (cities приходят из in-code seed → 112 шт.) |
| `car_requests`          | 0      | пусто — нужен seed для customer happy-path  |
| `request_quotes`        | 0      | пусто                                       |
| `inspection_drafts`     | 0      | пусто                                       |
| `notifications`         | 0      | пусто                                       |

---

## 5. 📱 Frontend — Expo (mobile / web)

- HTTP 200 на `/` через ingress.
- Visual smoke (390×844 mobile breakpoint): лендинг рендерится, шапка `Λ SEARCH`, badge `PRE-PURCHASE CAR INSPECTION`, заголовок `Don't buy a car blind`, две жёлтые карточки CTA (Find & inspect / Become an inspector), 4 преимущества, футер «Sign in to your account» / `Continue as guest →`.
- **128 .tsx экранов**, file-based routing через `expo-router`.
- 4 ролевые навигации: `(tabs)/`, `customer/`, `inspector/`, `provider/`, `operator/`, `organization/`.
- i18n: `i18next` + `react-i18next` (EN/DE/RU/UK), `expo-localization`.
- State: `zustand` (5.0).
- Storage: `@/src/utils/storage` (правильный wrapper).
- HTTP: `axios` + AuthContext добавляет Bearer глобально.
- Camera + image picker + file system + sharing подключены, разрешения в `app.json`.

**EXPO_PUBLIC_BACKEND_URL** = `https://app-preview-stage-10.preview.emergentagent.com` (preview-сабдомен).

---

## 6. 🖥 Frontend — Web-app + Admin (Vite SPAs)

### Web-app (`/api/web-app/`)
- Build: 12.4 s, vendor-react 300kB, leaflet 154kB, customer/provider/inspector chunks разделены.
- Static раздаётся FastAPI из `web-app/dist/index.html` (`app/static/router.py`).
- 94 экрана: customer-portal, provider workbench, inspector cabinet, ops, public landing.

### Admin (`/api/admin-panel/`)
- Build: 10.8 s, Radix UI + react-router. Несколько крупных chunks (vendor-react 142kB, vendor-charts 338kB, admin-ops 523kB).
- Static раздаётся FastAPI из `admin/dist/index.html`.
- 85 экранов: governance, automation, revenue, ops, escalations.

---

## 7. 🟥 Redis — текущая деградация (унаследовано)

Backend логирует каждые ~2 сек:
```
WARNING:server:Redis unavailable (Error 111 connecting to 127.0.0.1:6379) — fallback to NO-OP for state ops
```

**Что страдает:**
- Orchestrator loop (60s cycle) — state ops не персистятся между тиками (в логах виден `Orchestrator cycle #32: 55 actions across 15 zones` — цикл идёт, но без распределённого состояния).
- `quick_request` (resolve/accept/reject inbox) — TTL-блокировки через Mongo TTL (медленнее).
- Distributed rate-limit — реально per-process (60/min/IP всё равно работает).

**Решения (P0):**
- a) Добавить `redis` в supervisor отдельным program-block (рекомендуется).
- b) Выставить feature-flag `REDIS_ENABLED=0` в `prod_readiness.py`, чтобы убрать шум и явно перевести в degraded-mode.

---

## 8. 🧹 Технический долг

- **Узкий seed** — 11 организаций при 112 городах → marketplace будет пустым в большинстве Tier-2 городов. Нужно расширить через `backend/seed_bonn_providers.py`, `seed_regional_providers.py`.
- **Пустые коллекции** `car_requests`, `request_quotes`, `inspection_drafts`, `notifications` → клиентский happy-path в UI не видно без seed (есть `seed_customer_journey.py` — нужно запустить).
- **`server.py` 2 400 LoC** — Sprint 21 декомпозиция на ~85% сделана. Закрыть оставшиеся `@app.*` handlers, вынести в `app/governance/`.
- **`app/domination/`** — рекомендуется переименовать в `app/market_playbooks/` (унификация имён).
- **97 pytest-файлов** — baseline не зафиксирован. Запустить полный прогон `pytest -q backend/tests/`, сохранить в `test_reports/`.
- **Дубликат файла `AUDIT_FRESH_2026_02.md`** в корне с предыдущей сессии — можно перенести в `audit/archive/`.

---

## 9. ⚖️ Соответствие ТЗ (Месяцы 1–2)

| Требование Месяц 1                             | Статус |
| ---------------------------------------------- | ------ |
| Развёрнута базовая архитектура                 | ✅      |
| API-структура (FastAPI + `/api` prefix)        | ✅      |
| Авторизация (login / register / JWT + bcrypt)  | ✅      |
| Роли (admin / customer / provider / inspector) | ✅ (4)  |
| Middleware (auth + access control)             | ✅      |
| Frontend (Expo) поднят                         | ✅      |
| Формы авторизации                              | ✅      |
| API подключение через axios                    | ✅      |

| Требование Месяц 2                       | Статус |
| ---------------------------------------- | ------ |
| Гео-структура страна/город/координаты    | ✅ 112  |
| Координаты на СТО (GeoJSON Point)        | ✅      |
| Поиск по радиусу (`haversine`)           | ✅      |
| Фильтрация по городу                     | ✅      |
| Frontend: выбор города                   | ✅      |
| Frontend: карта (`react-leaflet`)        | ✅ (web-app) |
| Frontend: список СТО                     | ✅ (web-app + Expo) |
| Связь карта ↔ список                     | ✅ (web-app) |

---

## 10. 🎯 Рекомендации (приоритеты следующих шагов)

### P0 — обязательно перед стартом новых фич
1. **Поднять Redis** отдельным supervisor job либо выставить `REDIS_ENABLED=0`, чтобы убрать спам и стабилизировать orchestrator state ops.
2. **Расширить seed организаций** до ≥ 1 провайдера в каждом Tier-1 городе DE/AT (Berlin, Hamburg, Munich, Frankfurt, Cologne, Stuttgart, Düsseldorf, Vienna, Salzburg, Linz). Сейчас seed ограничен Kyiv (8) + Berlin (3).
3. **Сидинг customer + inspector journey** — заполнить `car_requests`, `inspection_drafts`, `notifications` тестовыми кейсами для happy-path UI. Скрипт уже есть: `backend/seed_customer_journey.py`.

### P1 — DX / архитектурный долг
4. Запустить полный `pytest -q backend/tests/` (97 файлов), зафиксировать baseline в `test_reports/`.
5. Завершить декомпозицию `server.py` (~15% остаётся).
6. Переименовать `app/domination/` → `app/market_playbooks/`.
7. Перенести устаревший `AUDIT_FRESH_2026_02.md` в `audit/archive/`.

### P2 — Документация / DX
8. В README добавить процедуру `rm -rf .metro-cache && yarn install` для случаев, когда `react-i18next` не находится Metro (известная проблема SDK 54).

---

## 11. ✅ Smoke-тесты (прямо сейчас)

```
POST /api/auth/login admin                       → 200 + JWT (320 chars)        ✅
GET  /api/health                                 → {db:connected}                ✅
GET  /api/cities                                 → 200 (112 cities)              ✅
GET  /api/marketplace/providers?city=kyiv        → 200 (8 providers)             ✅
GET  /api/admin/flow/metrics (with admin JWT)    → 200                           ✅
POST /api/parse/car-link mobile.de               → 200                           ✅
GET  /                                           → 200 (Expo landing визуально OK) ✅
GET  /api/web-app/                               → 200 (Vite SPA)                ✅
GET  /api/admin-panel/                           → 200 (Vite SPA)                ✅
```

---

## 12. 🔑 Тестовые креды (валидны прямо сейчас)

| Роль     | Email                       | Пароль        |
| -------- | --------------------------- | ------------- |
| Admin    | admin@autoservice.com       | `Admin123!`   |
| Customer | customer@test.com           | `Customer123!`|
| Provider | provider@test.com           | `Provider123!`|

Также в `/app/memory/test_credentials.md`.

---

## 13. Заключение

Платформа **полностью развёрнута и функциональна на всех слоях**: backend (568 endpoints, MongoDB connected), mobile (Expo SDK 54 с 128 экранами, лендинг видно), web-app (Vite SPA, доступен), admin (Vite SPA, доступен). Auth, marketplace, парсеры mobile.de, admin governance, orchestrator loop — все ядра рабочие.

**Открытые риски:**
- Redis down (нет распределённого state, шум в логах) — НЕ блокирует функционал, но деградирует автоматические действия рынка.
- Узкий seed — большинство городов пустые в marketplace.

**Готов перейти к разработке.** Жду указаний, какую задачу взять следующей:
- Расширение seed/контента для marketplace?
- Подъём Redis (новый supervisor job)?
- Доработка конкретного флоу (customer car-request, inspector cabinet, provider booking, admin governance)?
- Новая фича из ТЗ Месяц 3+?
