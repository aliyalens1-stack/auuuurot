# 🔍 Auto Search Platform — Свежий аудит и развёртывание (19.05.2026)

> Аудитор: Emergent E1.
> Источник: `github.com/aliyalens1-stack/Auuuutooo` → клонирован в `/app`.
> Цель: развернуть полностью, проверить здоровье всех слоёв, зафиксировать
> состояние и риски на момент старта совместной разработки.

---

## 0. TL;DR

**Состояние: 🟡 Готово к разработке, но требует точечных доводок.**

| Слой              | Статус                       | Замечания                            |
| ----------------- | ---------------------------- | ------------------------------------ |
| Backend (FastAPI) | ✅ RUNNING `:8001`           | 568 endpoints, health OK, login OK   |
| MongoDB           | ✅ RUNNING `:27017`          | 83 коллекции, seed выполнен          |
| Expo (mobile/web) | ✅ RUNNING `:3000`           | UI рендерится, требовался cache-clean|
| Web-app (Vite)    | ❌ НЕ СОБРАН (нет `dist/`)   | `/api/web-app/` → 404                |
| Admin (Vite)      | ❌ НЕ СОБРАН (нет `dist/`)   | `/api/admin-panel/` → 404            |
| Redis             | ⚠️ DOWN — fallback NO-OP     | Шум в логах, orchestrator деградирует|
| NestJS legacy     | ⚪ Отключён (`NESTJS_ENABLED=0`)| По плану, оставлен как slot          |

**Что работает прямо сейчас:**
- `POST /api/auth/login` (admin/customer/provider) — возвращает JWT
- `GET /api/auth/me` — возвращает user + accounts
- `GET /api/cities` — 96 городов (расширено vs Q1-doc, где было 25)
- `GET /api/marketplace/providers` — 11 организаций (8 Kyiv + 3 Berlin)
- `GET /api/admin/providers/behavior` — 200, агрегации работают
- `GET /api/admin/flow/metrics` — 200, реальные счётчики
- `POST /api/parse/car-link` — 200 (mobile.de parser жив)
- Expo `/` (web preview) — `Don't buy a car blind` лендинг рендерится

**Что НЕ работает / требует внимания (priority order):**
1. **Web-app и Admin SPA не собраны** — на проде раздаются как static, без `yarn build` оба маршрута 404.
2. **Seed-данные узкие** — лишь 2 города (Kyiv 8, Berlin 3) из 25 заявленных Tier 1+2 → Tier-2 страницы поиска будут пустыми.
3. **Redis off** — `orchestrator state ops fallback NO-OP`, каждые ~3 сек warning в логах. Авто-действия рынка деградированы.
4. **Корень `/app/` захламлён** — 9 различных AUDIT/DEPLOY-MD файлов в корне (один процесс — один файл-источник истины должен остаться).
5. **`react-i18next` cache issue** — после первого `yarn install` Metro не находил пакет, пришлось чистить `.metro-cache`. Стабильность сборки требует валидации.

---

## 1. 🚦 Сервисы и health-чеки

```bash
$ sudo supervisorctl status
backend                          RUNNING   pid 587
expo                             RUNNING   pid 1191
mongodb                          RUNNING   pid 590
nginx-code-proxy                 RUNNING   pid 586
code-server                      RUNNING
```

```bash
$ curl /api/health
{"status":"ok","db":"connected","nestjs":"disabled","timestamp":"2026-05-19T07:25:49+00:00"}
```

**Аутентификация:**
```
POST /api/auth/login {admin@autoservice.com / Admin123!}      → 200 + JWT (320 chars)
GET  /api/auth/me Bearer …                                    → 200, role=admin
```

**Сэмпл админских ручек (под admin JWT):**
```
GET /api/admin/providers/behavior  → 200 (агрегация по 11 организациям)
GET /api/admin/flow/metrics        → 200 (реальные счётчики из bookings)
GET /api/admin/contact-reveals     → 200
GET /api/admin/verification-queue  → 200
POST /api/parse/car-link           → 200 (mobile.de wrapper)
```

---

## 2. 🏗 Архитектура (high-level)

```
/app
├── backend/         FastAPI 0.110.1 + Motor 3.3.1 (Mongo)
│   ├── server.py            2412 строк, 51 sub-модуль через include_router
│   ├── app/                 51 модуль: core, system, marketplace, customer,
│   │                        provider, inspector, auto_requests, payments, billing,
│   │                        pricing, parsers, inspection, orchestrator, intelligence,
│   │                        notifications, reputation, chat, runtime_ledger,
│   │                        integrations, observatory, customer_cognition,
│   │                        car_selection, offer_packages, escrow,
│   │                        service_marketplace, service_chat, two_factor, geo, ...
│   ├── tests/               97 pytest-файлов (phase1a, phase1b, fixtures, ...)
│   ├── requirements.txt     136 пакетов
│   └── prod_readiness.py    rate-limit + idempotency + alert dispatch
│
├── frontend/        Expo SDK ~54.0.34 + React Native 0.81.5 + expo-router ~6
│   ├── app/                 128 .tsx экранов (file-based routing)
│   │   ├── (tabs)/          основная навигация
│   │   ├── customer/, inspector/, provider/, operator/, organization/
│   │   ├── auth: login, register, forgot-password, city-select
│   │   └── 30+ flow-экранов (booking, chat, request, review, vehicles, ...)
│   ├── src/                 services/api.ts, contexts (Auth/City/Theme), stores
│   ├── package.json         51 prod-deps (i18n, gesture, reanimated, gorhom-bs, ...)
│   └── metro.config.js      @platform/* → ../shared
│
├── web-app/         Vite + React 18 (94 .tsx) — Operations surface
│   └── ❌ dist/ отсутствует
│
├── admin/           Vite + React 18 + Radix UI (85 .tsx/.jsx) — Governance
│   └── ❌ dist/ отсутствует
│
├── shared/          Pure TS (no JSX): domain contracts, state machines, validators
│   ├── domain/      contracts, identity, formatters, validators, parsers,
│   │                state-machines, currency, customer-state-cells
│   └── cognition_guardrails/
│
├── memory/          99 MD-файлов (sprint notes, doctrine, decisions)
├── docs/q1/         архитектурное описание Q1 (Месяцы 1-2)
├── audit/           4 архитектурных аудита
├── tests/           Chaos e2e + targeted
└── test_reports/    pytest baselines + iteration JSONs
```

---

## 3. 🐍 Backend — глубокий аудит

### 3.1. Метрики кодовой базы

| Метрика                             | Значение |
| ----------------------------------- | -------- |
| `server.py` (LoC)                   | 2 412    |
| Кол-во `include_router(...)`        | ~91      |
| Кол-во `@app.*` / `@router.*`       | **568**  |
| Sub-модулей в `app/`                | 51       |
| pytest-файлов                       | 97       |
| TODO/FIXME в server.py              | 0 ✅      |

### 3.2. Middleware stack (порядок исполнения)

```
HTTP → CORS → prod_readiness → observability → exception_handlers → routes
                ├ rate-limit (60/min/IP)
                ├ Idempotency-Key (24h cache в Mongo)
                └ Hard-gate UNGUARDED_ADMIN_PATHS (/api/admin/automation/*)
```

`observability_middleware` пишет 4xx/5xx в `db.system_logs`, считает duration,
ставит header `x-request-duration-ms`. **Корректно реализовано.**

### 3.3. Auth

- `app/system/auth.py` — `/api/auth/{login, register, me, forgot-password,
  reset-password, switch-account}`. JWT HS256 + bcrypt.
- `app/core/security.py::verify_admin_token` — Depends-guard для всех /api/admin/*.
- `app/two_factor/router.py` — `/api/auth/2fa/*` (TOTP).

Проверено руками — все три роли логинятся и возвращают валидный JWT.

### 3.4. Domain-модули (50+)

Из стартовых модулей виден полный bounded-context дизайн:
- `marketplace/` — providers, matching, zones, cities, auction, clusters, trust
- `auto_requests/` — car_requests + inspection_jobs (1:N, AUTO 2.0)
- `inspector/` — cabinet, timeline, contact unlock, offline replay
- `customer_continuity/`, `customer_cognition/` — restrained interpretation
  слой для клиентского представления отчётов
- `pricing/`, `escrow/`, `payments/` — Stripe + PayPal + snapshot-checkout
- `parsers/` — mobile.de / autoscout24 / kleinanzeigen и др.
- `runtime_ledger/` — append-only event spine (Phase D Pass 1)

**Замечание:** название `domination/` (`app/domination/`) — это
"market-domination playbooks". Контекст бизнесовый, но семантика может
требовать переименования (`market_playbooks/`) для устранения двоякого толкования.

### 3.5. Health эндпоинты

- `GET /api/health` — DB ping + nestjs flag ✅
- `GET /api/system/health` — расширенный + counters
- `GET /api/system/errors`, `/api/system/errors/stats` — error log surface

---

## 4. 🗄 База данных (MongoDB)

### 4.1. Коллекции (83)

Ключевые с непустым content:

| Collection              | Docs | Назначение                                  |
| ----------------------- | ---- | ------------------------------------------- |
| `zone_snapshots`        | 330  | append-only snapshot demand/supply per zone |
| `orchestrator_logs`     | 173  | governance loop trace                       |
| `governance_actions`    | 141  | admin actions audit                         |
| `providerservices`      | 55   | services per provider                       |
| `audit_logs`            | 30   | system-wide audit                           |
| `automation_feedback`   | 25   | feedback loop                               |
| `strategy_weights`      | 16   | A/B / ranking weights                       |
| `zones`                 | 15   | demand zones                                |
| `zone_distribution_config` | 15 | per-zone distribution                       |
| `organizations`         | **11**| СТО + inspector workshops                  |
| `provider_locations`    | 11   | gps снапшоты                                |
| `provider_performance`  | 11   | per-provider perf                           |
| `provider_availability` | 11   | per-provider availability                   |
| `users`                 | 5    | admin + customer + provider + 2 inspectors  |

### 4.2. Что вызывает беспокойство

1. **11 организаций при 96 городах** → marketplace покажет пустоту в ~91 городе.
   Seed (`backend/seed_*.py`) расширили каталог до 96 (Tier 1+2+3 включая
   Восточную Европу), но реальный seed организаций не успел догнать.
2. **Многие коллекции пусты:** `car_requests`, `inspection_drafts`,
   `inspection_jobs` (через cabinet), `timeline_events`, `customer_requests`,
   `request_quotes`, `notifications` (4 шт.), `car_selection_artifacts`,
   `inspector_exposure_events`, `pre_engagement_acceptances` — UI клиентских
   потоков опираются на пустые источники → "happy path" не виден.

### 4.3. Тестовые креды (валидны)

| Роль     | Email                       | Пароль        |
| -------- | --------------------------- | ------------- |
| Admin    | admin@autoservice.com       | `Admin123!`   |
| Customer | customer@test.com           | `Customer123!`|
| Provider | provider@test.com           | `Provider123!`|

См. `/app/memory/test_credentials.md`.

---

## 5. 📱 Frontend — Expo (mobile)

### 5.1. Бандл

- HTTP 200 на `/` через ingress.
- Скриншот: `Auto Search` лендинг, EN-локаль активна, 2 CTA
  ("Find & inspect a car" / "Become an inspector"), 4 преимущества,
  футер "Sign in to your account" / "Continue as guest".

### 5.2. Структура (128 .tsx)

- `app/` — file-based routes (expo-router 6).
- `(tabs)/` — пост-логин навигация.
- 9 крупных доменных папок: customer/, inspector/, provider/, operator/,
  organization/, packages/, payment/, quote/, request/, review/, vehicles/,
  zones/, booking/, chat/, dashboard/, invite/, auto-request/.
- 30+ публичных страниц (about, terms, privacy, help, support, additional,
  direct, disputes, favorites, messages, notifications, referral, settings,
  inspection-preview, create-quote, provider-boost, provider-intelligence, ...)

### 5.3. Замечания

1. **Metro cache fragility** — после свежего `yarn install` нужен `rm -rf
   .metro-cache` чтобы `react-i18next` подцепился. Возможная причина:
   stale FileStore cache от прошлой сессии. Документировать в README.
2. **EXPO_PUBLIC_BACKEND_URL** = `https://mobile-build-test-12.preview.
   emergentagent.com` — preview-сабдомен платформы, корректно настроен на
   текущий контейнер.
3. **Никаких ошибок Metro/runtime** после очистки кэша.

---

## 6. 🖥 Frontend — Web-app + Admin (Vite)

### 6.1. Состояние

```
$ ls /app/web-app/dist /app/admin/dist
ls: cannot access ... : No such file or directory
```

→ FastAPI `app/static/router.py` ожидает `dist/index.html` обеих SPA.
Запросы `/api/web-app/` и `/api/admin-panel/` сейчас отдают **404**.

### 6.2. Что нужно сделать

```bash
cd /app/web-app && yarn install && yarn build
cd /app/admin   && yarn install && yarn build
```

После этого статика подтянется автоматически (роуты уже зарегистрированы
в `server.py:107`).

---

## 7. 🟥 Redis — текущая деградация

Backend логирует каждые ~3 сек:

```
WARNING:server:Redis unavailable (Error 111 connecting to 127.0.0.1:6379) — fallback to NO-OP for state ops
```

**Что страдает:**
- Orchestrator loop (60s cycle) — state ops не персистятся между тиками.
- `quick_request` (resolve/accept/reject inbox) — TTL-блокировки идут через
  Mongo TTL (медленнее), вместо Redis.
- Distributed rate-limit — реально per-process (на 1 worker = ОК; масштаб = нет).

**Решение:** добавить `redis` в supervisor, либо отключить шум через
`REDIS_ENABLED=0` (если есть feature-flag) → попросить контракт у `prod_readiness.py`.

---

## 8. 🧹 Технический долг (захламление корня)

**В `/app/` сейчас 9 ауди-MD файлов:**

```
AUDIT_2026_02.md
AUDIT_DEPLOY_2026_02_17.md
AUDIT_DEPLOY_FRESH_2026_02.md
AUDIT_REPORT.md
DEPLOYMENT_AUDIT_2026_05_17.md
DEPLOYMENT_AUDIT_FRESH.md
DEPLOYMENT_STATUS.md
DEPLOY_AUDIT_2026_02_18.md
DEPLOY_AUDIT_FEB_2026.md
```

+ этот новый `AUDIT_FRESH_E1_2026_05_19.md` = 10.

**Рекомендация:** переместить все исторические в `/app/audit/archive/`,
оставить в корне только `AUDIT_FRESH_E1_2026_05_19.md` + `DEPLOYMENT_STATUS.md`
(жесткая ссылка на текущий статус).

---

## 9. ⚖️ Соответствие ТЗ (Месяцы 1–2 по `docs/q1/`)

| Требование Месяц 1                          | Статус |
| ------------------------------------------- | ------ |
| Развёрнута базовая архитектура              | ✅      |
| API-структура (FastAPI + /api prefix)        | ✅      |
| Авторизация (login / register / JWT)         | ✅      |
| Роли (admin / customer / provider / inspector)| ✅ (4)  |
| Middleware (auth + access control)           | ✅      |
| Frontend (Expo) поднят                       | ✅      |
| Формы авторизации                            | ✅      |
| API подключение через axios                  | ✅      |

| Требование Месяц 2                          | Статус |
| ------------------------------------------- | ------ |
| Гео-структура страна/город/координаты        | ✅ (96) |
| Координаты на СТО (GeoJSON Point)            | ✅      |
| Поиск по радиусу (`haversine`)               | ✅      |
| Фильтрация по городу                         | ✅      |
| Frontend: выбор города                       | ✅      |
| Frontend: карта (`react-leaflet`)            | ⚠️ web-app не собран|
| Frontend: список СТО                         | ⚠️ web-app не собран|
| Связь карта ↔ список                          | ⚠️ web-app не собран|

---

## 10. 🎯 Что предлагается сделать дальше (приоритеты)

### P0 — обязательно перед стартом фич

1. **Собрать `web-app` и `admin`:**
   ```
   cd /app/web-app && yarn install && yarn build
   cd /app/admin   && yarn install && yarn build
   ```
   После этого smoke /api/web-app/ и /api/admin-panel/ должны быть 200.

2. **Раздуть seed организаций** до >= 1 провайдера в каждом Tier-1 городе DE/AT
   (Berlin, Hamburg, Munich, Frankfurt, Cologne, Düsseldorf, Stuttgart,
   Leipzig, Bremen, Hanover, Nuremberg, Wien, Salzburg). Сейчас seed
   ограничен Kyiv (8) + Berlin (3). См. `backend/seed_bonn_providers.py`.

3. **Поднять Redis** (отдельный supervisor job) или явно отключить через
   feature-flag, чтобы убрать спам в логах и стабилизировать orchestrator.

### P1 — нужно для уверенного дев-цикла

4. **Очистить корень от 9 устаревших AUDIT*.md** → `audit/archive/`.

5. **Документировать Metro cache** — добавить в README инструкцию
   `rm -rf .metro-cache && yarn install`, если react-i18next/i18next
   "could not be found".

6. **Сидинг customer + inspector journey** — заполнить `car_requests`,
   `inspection_jobs`, `inspection_drafts` тестовыми кейсами,
   чтобы клиентские/инспекторские экраны имели happy-path data.

### P2 — DX / архитектурный долг

7. **server.py 2412 LoC** — Sprint 21 декомпозиция в `app/*/router.py` уже
   на ~85% сделана. Закрыть оставшиеся `@app.*` handlers в server.py
   (~ 25 ручек governance / demand actions), вынести в `app/governance/`.

8. **Тесты:** в `/app/backend/tests/` 97 файлов, но `test_reports/`
   содержит iteration JSON-ы прошлых попыток. Запустить полный
   `pytest -q` и зафиксировать текущий baseline.

9. **Унификация имён** для `domination/` (рекомендация — `market_playbooks/`).

---

## 11. ✅ Прохождение smoke-тестов прямо сейчас

```
POST /api/auth/login admin          → 200 + JWT (320 chars)            ✅
GET  /api/auth/me                   → 200, role=admin                   ✅
GET  /api/health                    → {db:connected}                    ✅
GET  /api/cities                    → 96 cities                          ✅
GET  /api/marketplace/providers     → 11 providers (Kyiv+Berlin)        ✅
GET  /api/admin/providers/behavior  → 200 (real aggregations)            ✅
GET  /api/admin/flow/metrics        → 200 (real counters)                ✅
POST /api/parse/car-link            → 200 (mobile.de wrapper alive)      ✅
GET  /                              → 200 (Expo lending визуально OK)    ✅
GET  /api/web-app/                  → 404 (dist отсутствует)              ❌
GET  /api/admin-panel/              → 404 (dist отсутствует)              ❌
```

---

## 12. Заключение

Платформа на момент аудита **развёрнута и функциональна на уровне backend +
mobile**. Все ядра (auth, marketplace, парсеры, admin governance, orchestrator)
рабочие. Главная блокировка для совместной работы — **не собранные web-app и
admin** + **узкий seed организаций**. После закрытия P0-задач можно начинать
итерации по фичам.

Готов приступить к выполнению P0 (сборка web-app/admin + расширение seed)
после вашего подтверждения. Скажите «начинаем» — и я сразу запущу пункты 1–3
из §10.
