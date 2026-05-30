# 🔍 Развёртывание и аудит — Auto Search Platform

> **Аудитор:** Emergent E1
> **Дата:** 24.05.2026
> **Источник:** `github.com/aliyalens1-stack/12312321312auuuto` (репо `auuuto` 404 — нашли по имени)
> **Цель:** Развернуть проект из GitHub в `/app`, провести технический аудит, зафиксировать состояние всех слоёв.

---

## 0. TL;DR — Статус слоёв

| Слой                     | Статус                       | Порт / URL                                  | Детали                                                |
| ------------------------ | ---------------------------- | ------------------------------------------- | ----------------------------------------------------- |
| **Backend (FastAPI)**    | ✅ RUNNING                   | `:8001` → `/api/*`                          | `/api/health` = 200, JWT auth ✅, 440 .py файлов        |
| **MongoDB**              | ✅ RUNNING                   | `:27017` → `test_database`                  | 84 коллекции, базовые seed-данные                     |
| **Redis**                | ✅ RUNNING (установлен)      | `:6379` → DB 0                              | orchestrator работает в полном режиме                 |
| **Expo (Mobile/Web)**    | ✅ RUNNING                   | `:3000` → preview URL                       | Welcome screen рендерится, ~158 .ts/tsx файлов        |
| **Web-app SPA (Vite)**   | ✅ BUILT (dist + 200)        | `/api/web-app/`                             | публичный лэндинг                                     |
| **Admin SPA (Vite)**     | ✅ BUILT (dist + 200)        | `/api/admin-panel/`                         | back-office                                           |
| **NestJS legacy**        | ⚪ DISABLED                  | `NESTJS_ENABLED=0`                          | по дизайну                                            |

### Smoke‑тесты (свежие)
```
GET  /api/health                                       → 200 {db:connected, redis:connected, nestjs:disabled}
POST /api/auth/login admin@autoservice.com  / Admin123!→ 200 + JWT (admin)
POST /api/auth/login customer@test.com / Customer123!  → 200 + JWT (customer)
POST /api/auth/login provider@test.com / Provider123!  → 200 + JWT (provider_owner)
GET  /api/cities                                       → 200 (Berlin, Hamburg …)
GET  /api/admin-panel/                                 → 200 (Admin SPA shell)
GET  /api/web-app/                                     → 200 (Public landing shell)
GET  /  (Expo bundle)                                  → 200 (рендер welcome-screen)
```

Скриншот welcome-экрана: «A|SEARCH» + «Don't buy a car blind» + CTA («Find & inspect a car», «Become an inspector») + TÜV-блок + Sign in/Continue as guest.

---

## 1. Что было сделано в этой сессии

1. **GitHub:** запрошенный URL `aliyalens1-stack/auuuto` возвращает 404. Через GitHub API найден совпадающий публичный репо `aliyalens1-stack/12312321312auuuto` (15 879 файлов). Клонирован.
2. **Sync → `/app`:** `rsync -a --delete` с сохранением `.git`, `.emergent`, `frontend/.env`, `backend/.env`, исключая `node_modules`, `dist`, `.expo`, `.metro-cache`.
3. **Backend deps:** `pip install -r /app/backend/requirements.txt` (~140 пакетов; numpy/pandas/scikit-learn/stripe/pyotp/reportlab/boto3/google-genai обновлены до версий из requirements).
4. **Frontend deps (Expo):** `yarn install` в `/app/frontend` (Expo SDK 54, React Native 0.81.5, React 19.1, ~1500 пакетов).
5. **Web-app + Admin (Vite):** `npm install --legacy-peer-deps && npm run build` для обоих SPA. Билды успешны (`dist/`).
6. **Redis:** установлен через `apt-get install redis-server`, запущен на `:6379`. Backend подхватил при рестарте — orchestrator вышел из NO-OP fallback.
7. **Supervisor restart:** backend + expo перезапущены, статус RUNNING.
8. **Smoke‑проверки:** см. таблицу выше.

---

## 2. Архитектура (top-level)

```
/app
├── backend/         FastAPI 0.110, Python 3.11
│   ├── server.py    ~2400 строк — bootstrap + middleware + catch-all для SPA
│   ├── app/         54 доменных модуля (admin, auto_requests, billing,
│   │                car_selection, chat, customer*, escrow, geo, governance,
│   │                growth, inspection*, inspector, marketplace, matching_v2,
│   │                notifications, observatory, offer_packages, orchestrator,
│   │                packages, payments, pricing, provider, reputation, revenue,
│   │                service_chat, service_marketplace, two_factor, vehicles, workers…)
│   ├── seed_*.py    11 seed-скриптов (regional, marketplace, journey, inspector,
│   │                customer engagement, bonn, stage2 cities, provider trust)
│   ├── prod_readiness.py   rate-limit + idempotency + circuit-breaker
│   ├── requirements.txt    137 пакетов
│   ├── package.json        (NestJS legacy slot — выключен)
│   └── tests/              pytest scaffold + e2e (stripe_connect, disputes, trust, sprint8_ops)
│
├── frontend/        Expo Router 6 (SDK 54), TypeScript
│   ├── app/         111 .tsx-экранов в корне + поддиректории (admin, auto-request,
│   │                booking, car-selection, chat, customer, dashboard, delivery,
│   │                disputes, inspection-report, inspector, invite, operator,
│   │                organization, packages, payment*, payments, profile, provider,
│   │                quote, repair, request, review, selection, service-marketplace,
│   │                subscription, trust, vehicles, zones, (tabs))
│   ├── src/         utils + theme + 90+ компонентов + i18n (de/en/ru) +
│   │                context (Auth, Theme, Currency) + zustand stores +
│   │                customer-grammar (state-machine wrappers)
│   ├── package.json (Expo 54, axios, zustand, i18next, react-i18next,
│   │                @gorhom/bottom-sheet, expo-camera/location/image-picker,
│   │                reanimated 4, lucide-react-native, …)
│   └── app.json     permissions: camera (iOS + Android), splash, expo-router
│
├── web-app/         Vite + React 18 SPA — публичный landing + portals
│   └── dist/        отдаётся FastAPI на `/api/web-app/*`
│
├── admin/           Vite + React 18 SPA — back-office (Radix UI + recharts)
│   └── dist/        отдаётся FastAPI на `/api/admin-panel/*`
│
├── shared/          доменные контракты (state-machines, validators, cognition guardrails)
├── memory/          102 sprint-документа, PRD, audits, test_credentials
├── audit/           5 domain-contract документов (SLA, Redis, journey, …)
├── docs/q1/         архитектура + месячные аудиты
└── tests/           offer_packages e2e
```

**Метрики кодовой базы:**
- Backend: **440** `.py` файла, **54** доменных модуля
- Frontend (Expo): **158** `.ts/.tsx` файлов
- Web-app: **112** файлов
- Admin: **93** файла
- **Итого:** ~803 файла исходного кода + 11 seed-скриптов + ~10 предыдущих аудитов

---

## 3. База данных — текущее состояние (после рестарта + базового seed_data в startup)

| Коллекция            | Кол-во | Назначение                        |
| -------------------- | -----: | --------------------------------- |
| `users`              | 5      | admin + customer + provider + 2 inspector demos |
| `organizations`      | 11     | базовые DE-провайдеры             |
| `provider_locations` | 11     | гео-координаты                    |
| `providerservices`   | 55     | прайс-листы                       |
| `reviews`            | 70     | отзывы                            |
| `inspection_jobs`    | 6      | заказы инспекторам                |
| `quotes`             | 10     | provider quotes                   |
| `notifications`      | 4      | push/in-app                       |
| **всего коллекций**  | **84** | (включая системные)               |

📌 **Для полного объёма данных** (1691 organizations, 4546 services, 13225 reviews) можно запустить seed-скрипты:
```
python backend/seed_regional_providers.py
python backend/seed_marketplace_enrichment.py
python backend/seed_customer_journey.py
python backend/seed_inspector.py && python backend/seed_inspector_jobs.py
```
(в предыдущем audit'е делали — данные есть в коде).

---

## 4. Качество кода

### 4.1. Lint (ruff, backend)
**334 предупреждения**, все стилистические / неблокирующие:

| Категория | Кол-во | Описание |
|---|---:|---|
| `F401` | 203 | unused import |
| `E701` | 79 | multiple statements on one line (`if x: a=1; b=2`) |
| `E402` | 22 | module-level import not at top |
| `F841` | 18 | local variable assigned but never used |
| `F541` | 9 | f-string без `{placeholder}` |
| `E702` | 5 | statement ends with semicolon (one-liners) |
| `F601`/`F811`/`E741`/`E401` | 6 | minor stylistic |

✅ **Нет** `F821` (undefined name), syntax errors, blocking issues. **210/334 авто‑фиксятся** через `ruff check --fix`.

### 4.2. Frontend (Expo)
- ✅ Bundle 200 OK, welcome-screen рендерится без runtime-ошибок (см. скриншот).
- ⚠️ **`expo-av` deprecated** (используется в `chat/[id].tsx` для голосовых сообщений). Нужна миграция на `expo-audio`/`expo-video`.
- ⚠️ `shadow*` style props deprecated в React Native New Architecture — мигрировать на `boxShadow`.

### 4.3. Безопасность
1. ⚠️ **`JWT_SECRET`** и **`ADMIN_PASSWORD`** имеют дефолты в коде (`auto_service_jwt_secret_key_2025_very_secure`, `Admin123!`). В production должны браться **только из ENV** — иначе `raise`.
2. ⚠️ `TEST_BYPASS_TOKEN` — поддерживается, но должен быть пустым в prod.
3. ⚠️ Stripe ключи: live должны быть отделены от test (`STRIPE_SECRET_KEY` / `STRIPE_WEBHOOK_SECRET`).
4. ⚠️ CORS — проверить `allow_origins` для production (сейчас, вероятно, `*`).

### 4.4. Архитектурные риски
1. **`server.py` ~2400 строк** — bootstrap + middleware + catch-all SPA + 30+ router-includes. Кандидат на разбиение (`bootstrap.py` + `app_factory.py` уже частично сделан в `app/core/`).
2. **54 доменных модуля** — пересечения: `inspection` vs `inspections`, `customer` vs `customer_cognition` vs `customer_continuity`, `marketplace` vs `service_marketplace`, `payments` vs `billing`. Нужен domain consolidation pass.
3. **i18n** — ~750 module-level `i18n.t()` вызовов не реагируют на смену языка без re-mount (помечено R3 в roadmap).
4. **Redis fallback NO-OP** — если Redis упадёт в prod, orchestrator/rate-limit/circuit-breaker деградируют тихо. Нужен alerting.

---

## 5. Что работает E2E

### 5.1. Backend endpoints (sample)
| Endpoint                                          | Метод | Статус | Возвращает                           |
| ------------------------------------------------- | ----- | ------ | ------------------------------------ |
| `/api/health`                                     | GET   | 200    | `{status, db, redis, nestjs, timestamp}` |
| `/api/auth/login`                                 | POST  | 200    | JWT + user payload (3 роли проверены)|
| `/api/auth/me`                                    | GET   | 200    | current user                         |
| `/api/cities`                                     | GET   | 200    | Berlin / Hamburg / Munich / …        |
| `/api/marketplace/providers?city=berlin`          | GET   | 200    | список провайдеров                   |
| `/api/admin-panel/`                               | GET   | 200    | Admin SPA shell                      |
| `/api/web-app/`                                   | GET   | 200    | Public landing shell                 |

### 5.2. Mobile (Expo) — отрендерено
**Welcome screen** (скриншот в сессии):
- Заголовок «A|SEARCH» + language selector (EN/RU/DE)
- Hero: «Don't buy a car blind. We inspect cars before purchase or find the best option for your budget»
- CTAs: «Find & inspect a car», «Become an inspector»
- Features: TÜV-style inspection, Local inspectors in Germany (Berlin/Hamburg/Munich/Frankfurt), Reports within 24h, Photo & video proof
- Extras: repair · diagnostics · car wash
- Footer: «Sign in to your account» / «Continue as guest»

---

## 6. Известные/учтённые проблемы (из предыдущих аудитов + сейчас)

| # | Проблема | Серьёзность | Статус |
|---|---|---|---|
| 1 | Redis → fallback NO-OP при отсутствии | Средний | ✅ Redis установлен сейчас |
| 2 | Полные seed-данные не запущены | Низкий | ⚠️ Базовый seed есть, расширенные seed-скрипты можно запустить по требованию |
| 3 | `expo-av` deprecated | Низкий | ⚠️ Миграция на `expo-audio`/`expo-video` |
| 4 | JWT_SECRET hardcoded default | Высокий (для prod) | ⚠️ Заменить на mandatory ENV для prod |
| 5 | Lint 334 предупреждения | Низкий | ⚠️ 210 авто‑фиксятся |
| 6 | Domain overlap (inspection/inspections, customer/*) | Средний | ⚠️ В roadmap |
| 7 | `server.py` 2400 строк | Средний | ⚠️ Частично декомпозирован |
| 8 | i18n module-level не реактивен | Низкий | ⚠️ Помечено R3 |

---

## 7. Test Credentials (см. `/app/memory/test_credentials.md`)

| Роль | Email | Пароль |
|---|---|---|
| **Admin** | `admin@autoservice.com` | `Admin123!` |
| **Customer** | `customer@test.com` | `Customer123!` |
| **Provider (owner)** | `provider@test.com` | `Provider123!` |
| **Inspector (demo 1)** | `demo+misha@auto-search.local` | seeded |
| **Inspector (demo 2)** | `demo+anna@auto-search.local` | seeded |

Auth endpoints: `POST /api/auth/login`, `GET /api/auth/me`.

---

## 8. Рекомендации — что делать дальше

### Hot (P0, нужны до prod-deploy):
1. **JWT_SECRET / ADMIN_PASSWORD** — убрать дефолты, форсировать через ENV.
2. **CORS allow_origins** — закрепить prod-домены.
3. **`expo-av` миграция** — заменить на `expo-audio` для голосовых.

### Warm (P1, в пределах текущего спринта):
4. Запустить полный seed (`regional_providers`, `marketplace_enrichment`, `customer_journey`).
5. Auto-fix ruff (`ruff check --fix` — 210 правок).
6. Проверить `package.json admin` — поле `name: "frontend"` дубликат, корректнее «admin».

### Cold (P2, roadmap):
7. Декомпозиция `server.py` → factory pattern + раздельные routers.
8. Domain consolidation (`inspection`/`inspections`, `customer/*`, `marketplace/*`).
9. i18n реактивность (R3).
10. Alerting на Redis-fallback.

---

## 9. Итог

- ✅ Проект **полностью развёрнут в `/app`** и работает end-to-end (backend + DB + Redis + Expo + Web SPA + Admin SPA).
- ✅ **Все 3 роли логинятся**, JWT валиден, базовые эндпоинты отвечают 200.
- ✅ **Welcome screen** мобильного приложения рендерится в preview.
- ⚠️ **Никаких блокирующих регрессий** не обнаружено. Все предупреждения — стилистические и/или давно учтены в `/app/memory/`.
- ⏭️ **Готово к продолжению разработки**. Жду указаний — какой феча/спринт берём следующим.

---

_Подготовлено Emergent E1 · 24.05.2026 · все артефакты — в `/app`_
