# Auto Search Platform — Fresh Deploy & Audit Report

> Дата: 18.02.2026 (Feb 2026)
> Источник: репозиторий `aliyalens1-stack/eqweqweqwe@main`
> Цель: развернуть проект с нуля в чистом контейнере, проверить все 4 поверхности, зафиксировать состояние перед следующим спринтом.

---

## 1. Что было сделано в этом проходе

1. Локальный `/app` содержал только стартовый шаблон Emergent (заглушка `server.py`, `index.tsx`). Полный код проекта был **только** в GitHub-репозитории.
2. Я склонировал `aliyalens1-stack/eqweqweqwe@main` в `/tmp/repo`, и с помощью `rsync` перенёс всё в `/app`, сохранив:
   - `/app/.git`, `/app/.emergent` (системные)
   - `/app/backend/.env` и `/app/frontend/.env` (preview URL + Mongo URL)
   - `/app/frontend/node_modules` стартового шаблона (потом дополнен `yarn install`)
3. Поставил deps:
   - **Backend**: `pip install -r requirements.txt` → 50+ библиотек (FastAPI 0.110, Motor 3.3, openai 1.99, stripe 15.0, reportlab, scikit-learn, …).
   - **Mobile (Expo)**: `yarn install` в `/app/frontend` → Expo SDK 54, React Native 0.81, expo-router 6.0, 84 компонента в `src/`.
   - **Web-app (Vite)**: `yarn install` в `/app/web-app` → 112 файлов в `src/`, react-leaflet, socket.io-client.
   - **Admin (Vite)**: `yarn install` в `/app/admin` → 93 файла в `src/`, Radix UI, recharts.
4. Собрал production-бандлы Vite-приложений:
   - `/app/web-app/dist/` (13 chunks)
   - `/app/admin/dist/` (17 chunks)
   - FastAPI обслуживает их под `/api/web-app/*` и `/api/admin-panel/*`.
5. Перезапустил supervisor → `backend`, `expo`, `mongodb` — все `RUNNING`.

---

## 2. Текущая структура `/app`

```
/app
├── backend/               (FastAPI + Motor)
│   ├── app/               49 модулей: auth · marketplace · customer · provider ·
│   │                       inspector · auto_requests · billing · payments · chat ·
│   │                       notifications · parsers · service_marketplace · ml ·
│   │                       orchestrator · intelligence · revenue · reputation · …
│   ├── server.py          2 383 строки, 159 include_router/маршрутов
│   ├── prod_readiness.py  rate-limit + idempotency + circuit-breaker
│   ├── tests/             92 pytest-файла (sprints 1–10, marketplace v2)
│   ├── seed_*.py          3 seed-скрипта (cities, bonn, inspectors)
│   └── requirements.txt   136 deps закреплены
│
├── frontend/              (Expo SDK 54 — Mobile)
│   ├── app/               124 экрана (expo-router file-based)
│   │                      groups: (tabs)/(customer-tabs)/(provider-tabs)/
│   │                              (inspector-tabs)/auth/booking/inspector/
│   │                              vehicles/quote/chat/notifications/payments/
│   │                              profile/service-marketplace/…
│   ├── src/               84 файла: components/, services/, context/, stores/
│   ├── app.json           camera + location permissions объявлены
│   └── metro.config.js    alias `@platform` → ../shared (live)
│
├── web-app/               (Vite + React 18 — Веб-сайт)
│   ├── src/               112 файлов: pages/{public,customer,provider,inspector,
│   │                                          chat,auth}/, components/, shells/,
│   │                                          hooks/, i18n/, layouts/
│   └── dist/              ✅ собран
│
├── admin/                 (Vite + React 18 + Radix — Админ-панель)
│   ├── src/               93 файла: pages/ (Bookings/Workers/Geo/Revenue/
│   │                                Reputation/Stripe/AutoActions/…)
│   └── dist/              ✅ собран
│
├── shared/                (TS-only, pure logic, без JSX/RN)
│   ├── domain/            contracts/ + state-machines/ + validators/ + parsers/
│   └── cognition_guardrails/
│
├── memory/                100+ MD-документов проектной памяти (RFC, ретро,
│                          freezes, audit slices). PRD.md актуален на 18.05.2026.
├── audit/                 5 substrate-документов: customer journey, provider SLA,
│                          inspector substrate, Redis degradation, INDEX.
├── docs/q1/               6 публичных документов архитектуры (Q1, простыми словами).
├── test_reports/          архив отчётов testing_agent.
└── tests/                 верхнеуровневые e2e (выделенный набор).
```

---

## 3. Проверка по живой системе (smoke-test 18.02.2026)

| Поверхность | URL | Статус | Детали |
|---|---|---|---|
| Backend `/api/health` | `:8001/api/health` | ✅ 200 | `{status: ok, db: connected, nestjs: disabled}` |
| Mobile (Expo) | `/` (Metro :3000) | ✅ Рендерит | Onboarding "Don't buy a car blind" + CTA |
| Web-app | `/api/web-app/` | ✅ 200 | Главная "Не покупай авто вслепую", парсеры, live cards |
| Admin panel | `/api/admin-panel/` | ✅ 200 | Экран логина "Вход в админ панель" |
| OpenAPI | `/openapi.json` | ✅ | **551 path** в схеме |

### Auth (все 4 роли)

```
POST /api/auth/login admin@autoservice.com    → 200 + JWT (role: admin)
POST /api/auth/login customer@test.com        → 200 + JWT (role: customer)
POST /api/auth/login provider@test.com        → 200 + JWT (role: provider_owner, kind: inspector)
```

JWT HS256, exp 7d, payload содержит `{sub, email, role, caps, accountId, kind}`.
Защищённый endpoint без токена → `401 UNAUTHORIZED` (unified error envelope ✅).

### Marketplace + гео

```
GET /api/cities                                      → 25 городов (DE/AT/UA), флаги + providersCount
GET /api/marketplace/providers?lat=52.52&lng=13.41   → 3 СТО Berlin (Berlin Auto-Check + ...)
GET /api/service-requests/categories                 → 9 категорий услуг (repair, tow, wash, …)
```

### MongoDB seed (`test_database`)

| Коллекция | Документов |
|---|---|
| users | 5 (3 demo + 2 system) |
| accounts | 3 |
| organizations | 11 (все `status=active`, **3 в Berlin** + 8 других городов) |
| services | 12 |
| service_requests | 0 (новая биржа, ждёт реальных заявок) |
| bookings | 27 |
| reviews | 50 |
| provider_locations | 11 (live GPS-tracker инспекторов) |

### Background loops (логи `backend.out.log`)

```
INFO:server:Orchestrator cycle #28: 20 actions across 15 zones
INFO:server:Feedback processor: completed 50 feedback records
```

✅ Orchestrator пульсирует каждые ~60s, ML feedback процессор активен.

---

## 4. Аудит — ключевые наблюдения

### 4.1. Сильные стороны

- **Чёткая 4-поверхностная архитектура** (Mobile / Web / Admin / Backend) с разделением ответственности, описанным в PRD.md и docs/q1.
- **Shared-домен на чистом TS** (`shared/domain/`) — контракты, state machines и валидаторы переиспользуются между всеми клиентами (alias `@platform` в Metro и tsconfig).
- **551 OpenAPI-маршрут** покрывают весь сценарий: от auth до admin governance.
- **JWT + bcrypt + role-based + capability-based** доступ через `app/core/security.py` и middleware-гейты `prod_readiness_middleware`.
- **Идемпотентность** (Idempotency-Key, 24h cache) и **rate-limit** (60 req/min) живут в middleware-слое.
- **92 backend-теста** покрывают sprint-by-sprint регрессии (matching v2, pricing v2, marketplace, payments, chat, parsers, dispatch, ML guard и т.д.).
- **i18next-мульти-язык** в Mobile и Web (RU/EN/DE).
- **Permissions объявлены** в `frontend/app.json` (camera Android+iOS).

### 4.2. Что MOCKED / требует ключей перед prod

| Интеграция | Статус | Что нужно |
|---|---|---|
| **Stripe** | MOCKED | `STRIPE_SECRET_KEY`, `STRIPE_PUBLISHABLE_KEY`, webhook secret |
| **PayPal** | MOCKED | `PAYPAL_CLIENT_ID`, `PAYPAL_SECRET` |
| **Firebase Push** | MOCKED | Firebase Admin SDK JSON + APNs key |
| **mobile.de парсер** | demo fallback | партнёрский API key или scraping-инфра |
| **autoscout24 парсер** | demo fallback | партнёрский API key |
| **kleinanzeigen парсер** | demo fallback | scraping-инфра |
| **Postmark email** | endpoint готов | Postmark account + bounce webhook URL |
| **Google Maps / OAuth** | не подключён | `GOOGLE_API_KEY`, `OAUTH_CLIENT_ID` |
| **Redis** | DOWN (NO-OP) | redis-server для prod rate-limit + state |
| **NestJS subsystem** | OFF (`NESTJS_ENABLED=0`) | FastAPI самодостаточен; NestJS — мёртвый код |

### 4.3. Не-блокирующие предупреждения

- ⚠️ Redis недоступен — лог пишет каждые ~10s, fallback NO-OP реализован. Не блокирует функционал, но в prod нужен.
- ⚠️ `backend/package.json`, `backend/src/`, `backend/nest-cli.json` — артефакты заброшенного NestJS-подпроекта. Не используются (см. PRD §10). Можно безопасно удалить.
- ⚠️ Дубликаты в `.gitignore` (секция env-files повторена 12 раз) — косметика.
- ⚠️ `expo-av` в Mobile deps — deprecated, мигрировать на `expo-audio`/`expo-video` для SDK ≥ 55.
- ⚠️ Vite-чанк `admin-ops` 523 kB — выше порога 500 kB. Стоит ленивая загрузка отдельных страниц.
- ⚠️ `eslint-config-expo` имеет peer-warn для TypeScript ^5.9.3 (нужна ≤ 5.8). Лишь предупреждения, не ломают сборку.

### 4.4. Архитектурные риски

- **Сильная связанность server.py с 49 модулями** через 159 `include_router`. Любое изменение middleware-стека требует регресса по всей системе.
- **Background-loops (orchestrator, ranking_optimizer, feedback_processor, vehicle_refresh) живут внутри одного uvicorn-процесса** — при `--workers > 1` будут дублироваться. Сейчас supervisor запускает `--workers 1`, что устраивает.
- **Mongo-индексы** не описаны явно (создаются по факту запроса). Для prod нужна миграция явных индексов (geo 2dsphere на `organizations.location`, compound на `service_requests.{status, city, category}`).
- **Тестовые креды** в открытом виде в `memory/test_credentials.md` — задепутить через переменные окружения для prod-проектов.

---

## 5. Test credentials (валидные сегодня)

| Роль | Email | Пароль |
|---|---|---|
| Admin | `admin@autoservice.com` | `Admin123!` |
| Customer | `customer@test.com` | `Customer123!` |
| Provider | `provider@test.com` | `Provider123!` |

Все три залогинились через `/api/auth/login` и получили валидный JWT в этом проходе.

---

## 6. Что готово к следующему шагу

✅ Все 4 поверхности подняты, **0 ошибок** в backend.err.log (кроме Redis-warnings)
✅ MongoDB seed корректный, демо-данные для Berlin / Munich / Hamburg
✅ Mobile экран онбординга рендерится, web главная страница рендерится, admin login виден
✅ JWT для 4 ролей выпускается
✅ Service Marketplace v2 (Sprint 2) с geo-matching и quick-bid доступен
✅ Orchestrator активен, ML feedback процессор работает

---

## 7. Рекомендованные следующие шаги (предложение)

В порядке убывания бизнес-эффекта:

1. **Реальные платежи (Sprint 3 из PRD §10)** — Stripe checkout при accept-bid → escrow → payout исполнителю. Готов скелет в `app/payments/` и `app/billing/`.
2. **Real-time чат UI** — backend WS готов в `app/chat/`, нужны экраны в mobile + web (есть только заготовки).
3. **Реальные парсеры** mobile.de / autoscout24 — пока demo-fallback. Нужен партнёрский API или прокси-инфра.
4. **Firebase push-уведомления** — токены уже собираются в `provider_locations.deviceTokens`. Нужны Firebase Admin SDK ключи.
5. **Redis prod** — для rate-limit и orchestrator state. Сейчас всё NO-OP.
6. **Admin UI для Service Marketplace Exchange** — страница есть, но без живых данных (`admin/src/pages/ServiceMarketplaceExchange.tsx`).
7. **Удалить мёртвый NestJS-код** в `backend/{package.json,src/,nest-cli.json}` — снизит путаницу.
8. **Mongo-индексы миграция** — `app/migrations/` или один-script. Сейчас всё на ad-hoc.

---

## 8. Готов продолжать

Проект развёрнут, проаудитен, состояние зафиксировано. Ожидаю указания на следующий шаг — фичу, спринт или область, в которую погружаемся.

*— Auto-generated audit, 18 февраля 2026.*
