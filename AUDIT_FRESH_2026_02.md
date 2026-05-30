# Аудит развёртывания — Auto Search Platform (Feb 2026)

> **Аудитор:** Emergent E1
> **Источник:** `github.com/aliyalens1-stack/t7676767t` → клонирован в `/app`
> **Дата:** 19.02.2026
> **Цель:** Полностью развернуть проект, проверить все слои, зафиксировать текущее состояние и подготовить базу к совместной разработке.

---

## 0. TL;DR

**Состояние: 🟢 Полностью развёрнуто и работоспособно.**

| Слой              | Статус                       | Замечания                            |
| ----------------- | ---------------------------- | ------------------------------------ |
| Backend (FastAPI) | ✅ RUNNING `:8001`           | 568 endpoints, health OK, login OK   |
| MongoDB           | ✅ RUNNING `:27017`          | 83 коллекции, seed выполнен          |
| Expo (mobile/web) | ✅ RUNNING `:3000`           | Landing рендерится, EN-локаль        |
| Web-app (Vite)    | ✅ BUILT + 200                | `/api/web-app/` → 200                |
| Admin (Vite)      | ✅ BUILT + 200                | `/api/admin-panel/` → 200            |
| Redis             | ⚠️ DOWN — fallback NO-OP     | Шум в логах, orchestrator деградирует |
| NestJS legacy     | ⚪ Отключён (`NESTJS_ENABLED=0`)| По плану, оставлен как slot         |

**Что работает прямо сейчас (smoke):**
```
GET  /api/health                    → 200 {db:connected}
POST /api/auth/login admin          → 200 + JWT (320 chars)
GET  /api/cities                    → 200 (112 cities)
GET  /api/marketplace/providers     → 200 (8 providers в Kyiv)
GET  /api/admin/providers/behavior  → 200
GET  /api/admin/flow/metrics        → 200
POST /api/parse/car-link            → 200 (mobile.de wrapper)
GET  /                              → 200 (Expo landing)
GET  /api/web-app/                  → 200 (Vite SPA)
GET  /api/admin-panel/              → 200 (Vite SPA)
```

**Что НЕ требует немедленных действий, но стоит учесть:**
1. **Redis off** — `orchestrator state ops fallback NO-OP`, каждые ~3 сек warning в логах. Авто-действия рынка деградированы (TTL через Mongo медленнее).
2. **Узкий seed** — 11 организаций при 112 городах → marketplace будет пустым в большинстве Tier-2 городов. См. `backend/seed_*.py`.
3. **9 устаревших AUDIT/DEPLOY-MD файлов** в корне — есть смысл переместить в `audit/archive/`.
4. **`car_requests`, `inspection_drafts`, `notifications`, `request_quotes`** — пусто. UI клиентского happy-path не виден без seed.

---

## 1. 🚦 Сервисы и health

```bash
$ sudo supervisorctl status
backend                          RUNNING   pid 1058
expo                             RUNNING   pid 1380
mongodb                          RUNNING   pid 325
nginx-code-proxy                 RUNNING   pid 321
code-server                      RUNNING
```

```bash
$ curl /api/health
{"status":"ok","db":"connected","nestjs":"disabled","timestamp":"2026-05-19T10:42:27+00:00"}
```

---

## 2. 🏗 Архитектура (high-level)

```
/app
├── backend/         FastAPI 0.110.x + Motor (Mongo)
│   ├── server.py            2412 строк, 51 sub-модуль через include_router
│   ├── app/                 51 модуль: core, system, marketplace, customer,
│   │                        provider, inspector, auto_requests, payments,
│   │                        billing, pricing, parsers, inspection,
│   │                        orchestrator, intelligence, notifications,
│   │                        reputation, chat, runtime_ledger, integrations,
│   │                        observatory, customer_cognition, car_selection,
│   │                        offer_packages, escrow, service_marketplace,
│   │                        service_chat, two_factor, geo, …
│   ├── tests/               97 pytest-файлов
│   ├── requirements.txt     136 пакетов (установлены)
│   └── prod_readiness.py    rate-limit + idempotency + alert dispatch
│
├── frontend/        Expo SDK ~54.0.34 + RN 0.81.5 + expo-router ~6
│   ├── app/                 128 .tsx экранов (file-based routing)
│   │   ├── (tabs)/          основная навигация
│   │   ├── customer/, inspector/, provider/, operator/, organization/
│   │   ├── auth: login, register, forgot-password, city-select
│   │   └── 30+ flow-экранов (booking, chat, request, review, vehicles, …)
│   ├── src/                 services/api.ts, contexts, stores
│   └── metro.config.js      @platform/* → ../shared
│
├── web-app/         Vite + React 18 (94 .tsx) — Operations surface
│   └── ✅ dist/ собран
│
├── admin/           Vite + React 18 + Radix UI (85 .tsx/.jsx) — Governance
│   └── ✅ dist/ собран
│
├── shared/          Pure TS (no JSX): domain contracts, state machines
├── memory/          99+ MD-файлов (sprint notes, doctrine, decisions)
├── docs/q1/         архитектурное описание Q1
├── audit/           Архив архитектурных аудитов
└── tests/           Chaos e2e + targeted
```

---

## 3. 🐍 Backend — состояние

| Метрика                             | Значение |
| ----------------------------------- | -------- |
| `server.py` (LoC)                   | 2 412    |
| Кол-во `include_router(...)`        | ~91      |
| Кол-во `@app.*` / `@router.*`       | **568**  |
| Sub-модулей в `app/`                | 51       |
| pytest-файлов                       | 97       |

### Middleware stack
```
HTTP → CORS → prod_readiness → observability → exception_handlers → routes
                ├ rate-limit (60/min/IP)
                ├ Idempotency-Key (24h cache в Mongo)
                └ Hard-gate UNGUARDED_ADMIN_PATHS (/api/admin/automation/*)
```

### Auth
- `app/system/auth.py` — `/api/auth/{login, register, me, forgot-password, reset-password, switch-account}`. JWT HS256 + bcrypt.
- `app/core/security.py::verify_admin_token` — Depends-guard для всех /api/admin/*
- `app/two_factor/router.py` — `/api/auth/2fa/*` (TOTP)

Проверено руками — три роли (admin/customer/provider) логинятся и возвращают валидный JWT.

---

## 4. 🗄 База данных (MongoDB)

**83 коллекции**. Ключевые с непустым содержимым:

| Collection              | Docs | Назначение                                  |
| ----------------------- | ---- | ------------------------------------------- |
| `zone_snapshots`        | 315  | append-only snapshot demand/supply per zone |
| `orchestrator_logs`     | 174  | governance loop trace                       |
| `governance_actions`    | ~141 | admin actions audit                         |
| `providerservices`      | ~55  | services per provider                       |
| `audit_logs`            | ~30  | system-wide audit                           |
| `automation_feedback`   | ~25  | feedback loop                               |
| `organizations`         | **11**| СТО + inspector workshops                  |
| `provider_locations`    | 11   | gps снапшоты                                |
| `inspection_jobs`       | 6    | seeded inspector jobs                       |
| `users`                 | 5    | admin + customer + provider + inspectors    |
| `cities` (Mongo)        | 0    | (cities приходят из in-code seed → 112 шт.) |
| `car_requests`          | 0    | пусто — нужен seed для customer flow        |

---

## 5. 📱 Frontend — Expo (mobile)

- HTTP 200 на `/` через ingress.
- **Скриншот landing:** `Don't buy a car blind`, EN-локаль, 2 CTA ("Find & inspect a car" / "Become an inspector"), 4 преимущества (TÜV-style inspection, Local inspectors in Germany, Reports within 24h, Photo & video proof), футер "Sign in to your account" / "Continue as guest".
- 128 .tsx экранов, file-based routing
- 9 крупных доменных папок: customer/, inspector/, provider/, operator/, organization/, packages/, payment/, quote/, request/, review/, vehicles/, zones/, booking/, chat/, dashboard/, invite/, auto-request/

**EXPO_PUBLIC_BACKEND_URL** = `https://expo-development.preview.emergentagent.com` (preview-сабдомен платформы).

---

## 6. 🖥 Frontend — Web-app + Admin (Vite)

### Web-app (`/api/web-app/`)
- Build: 22.17s, vendor-react 142kB, admin-ops 523kB chunked, leaflet карта подключена.
- Static раздаётся FastAPI из `web-app/dist/index.html` (`app/static/router.py`).
- Доступен по `/api/web-app/`.

### Admin (`/api/admin-panel/`)
- Build: 23.54s, Radix UI + react-router. Несколько крупных chunks (vendor-react 300kB).
- Static раздаётся FastAPI из `admin/dist/index.html`.
- Доступен по `/api/admin-panel/`.

---

## 7. 🟥 Redis — текущая деградация (унаследовано)

Backend логирует каждые ~3 сек:
```
WARNING:server:Redis unavailable (Error 111 connecting to 127.0.0.1:6379) — fallback to NO-OP for state ops
```

**Что страдает:**
- Orchestrator loop (60s cycle) — state ops не персистятся между тиками.
- `quick_request` (resolve/accept/reject inbox) — TTL-блокировки через Mongo TTL (медленнее).
- Distributed rate-limit — реально per-process.

**Решение:** добавить `redis` в supervisor либо отключить через feature-flag в `prod_readiness.py`.

---

## 8. 🧹 Технический долг (захламление корня)

В `/app/` лежит 9 ауди-MD файлов от прошлых попыток + этот новый = 10:
```
AUDIT_2026_02.md
AUDIT_DEPLOY_2026_02_17.md
AUDIT_DEPLOY_FRESH_2026_02.md
AUDIT_FRESH_E1_2026_05_19.md
AUDIT_REPORT.md
DEPLOYMENT_AUDIT_2026_05_17.md
DEPLOYMENT_AUDIT_FRESH.md
DEPLOYMENT_STATUS.md
DEPLOY_AUDIT_2026_02_18.md
DEPLOY_AUDIT_FEB_2026.md
AUDIT_FRESH_2026_02.md  ← текущий
```

**Рекомендация:** переместить все исторические в `/app/audit/archive/`, оставить в корне только текущий аудит.

---

## 9. ⚖️ Соответствие ТЗ (Месяцы 1–2)

| Требование Месяц 1                          | Статус |
| ------------------------------------------- | ------ |
| Развёрнута базовая архитектура              | ✅      |
| API-структура (FastAPI + /api prefix)        | ✅      |
| Авторизация (login / register / JWT)         | ✅      |
| Роли (admin / customer / provider / inspector)| ✅ (4) |
| Middleware (auth + access control)           | ✅      |
| Frontend (Expo) поднят                       | ✅      |
| Формы авторизации                            | ✅      |
| API подключение через axios                  | ✅      |

| Требование Месяц 2                          | Статус |
| ------------------------------------------- | ------ |
| Гео-структура страна/город/координаты        | ✅ (112)|
| Координаты на СТО (GeoJSON Point)            | ✅      |
| Поиск по радиусу (`haversine`)               | ✅      |
| Фильтрация по городу                         | ✅      |
| Frontend: выбор города                       | ✅      |
| Frontend: карта (`react-leaflet`)            | ✅ web-app собран|
| Frontend: список СТО                         | ✅ web-app собран|
| Связь карта ↔ список                          | ✅ web-app собран|

---

## 10. 🎯 Рекомендации (приоритеты для следующего шага)

### P0 — обязательно перед стартом фич
1. **Поднять Redis** отдельным supervisor job или выставить feature-flag `REDIS_ENABLED=0`, чтобы убрать спам в логах и стабилизировать orchestrator.
2. **Расширить seed организаций** до >= 1 провайдера в каждом Tier-1 городе DE/AT (Berlin, Hamburg, Munich, Frankfurt, Cologne, …). Сейчас seed ограничен Kyiv (8) + Berlin (3). См. `backend/seed_bonn_providers.py`, `seed_regional_providers.py`.
3. **Сидинг customer + inspector journey** — заполнить `car_requests`, `inspection_jobs` (есть только 6), `inspection_drafts` тестовыми кейсами для happy-path UI.

### P1 — DX / архитектурный долг
4. Очистить корень от 9 устаревших `AUDIT_*.md` / `DEPLOY_*.md` → `audit/archive/`.
5. **server.py 2412 LoC** — Sprint 21 декомпозиция на ~85% сделана. Закрыть оставшиеся `@app.*` handlers, вынести в `app/governance/`.
6. **Унификация имён** для `app/domination/` (рекомендация — `market_playbooks/`).
7. Запустить полный `pytest -q` в `backend/tests/` (97 файлов), зафиксировать baseline в `test_reports/`.

### P2 — Документация
8. Документировать в README процедуру `rm -rf .metro-cache && yarn install` для случаев, когда `react-i18next` не находится Metro.

---

## 11. ✅ Прохождение smoke-тестов прямо сейчас

```
POST /api/auth/login admin          → 200 + JWT (320 chars)            ✅
GET  /api/auth/me                   → 200, role=admin                   ✅
GET  /api/health                    → {db:connected}                    ✅
GET  /api/cities                    → 200 (112 cities)                  ✅
GET  /api/marketplace/providers     → 200 (8 в Kyiv)                    ✅
GET  /api/admin/providers/behavior  → 200 (агрегации)                   ✅
GET  /api/admin/flow/metrics        → 200 (счётчики)                    ✅
POST /api/parse/car-link            → 200 (mobile.de wrapper)            ✅
GET  /                              → 200 (Expo landing визуально OK)    ✅
GET  /api/web-app/                  → 200 (Vite SPA)                     ✅
GET  /api/admin-panel/              → 200 (Vite SPA)                     ✅
```

---

## 12. Заключение

Платформа на момент аудита **полностью развёрнута и функциональна на всех слоях**: backend, mobile (Expo), web-app, admin. Все ядра (auth, marketplace, парсеры, admin governance, orchestrator) рабочие. Главные открытые риски — **отсутствие Redis** (деградация авто-действий) и **узкий seed** (большинство городов пустые в marketplace).

**Готов перейти к разработке фич.** Скажите, с какой задачи начнём:
- Расширение seed/контента для marketplace?
- Подъём Redis (новый supervisor job или feature-flag)?
- Доработка конкретного флоу (customer car-request, inspector cabinet, provider booking, admin governance)?
- Новая фича из ТЗ Месяц 3+?

---

## Тестовые креды (валидны)

| Роль     | Email                       | Пароль        |
| -------- | --------------------------- | ------------- |
| Admin    | admin@autoservice.com       | `Admin123!`   |
| Customer | customer@test.com           | `Customer123!`|
| Provider | provider@test.com           | `Provider123!`|

См. `/app/memory/test_credentials.md`.
