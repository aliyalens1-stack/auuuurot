# 🔍 Аудит и развёртывание Auto Search Platform — Restore session

> **Аудитор:** Emergent E1
> **Дата:** 19.05.2026
> **Источник:** `github.com/aliyalens1-stack/23e3e23d2d` → `/app`
> **Цель:** Поднять полный проект из GitHub-репозитория на pod'е, выполнить аудит и зафиксировать состояние перед продолжением совместной разработки веб-сайта и Expo-приложения.

---

## 0. TL;DR

| Слой                    | Статус                              | Замечания                                                       |
| ----------------------- | ----------------------------------- | --------------------------------------------------------------- |
| Backend (FastAPI)       | ✅ RUNNING `:8001`                  | health=ok, login=200, cities=200, marketplace=200, admin-panel=200, web-app=200 |
| MongoDB                 | ✅ RUNNING `:27017`                 | **83 коллекции**, 7 users, 1691 organizations, 4532 providerservices, 13566 reviews |
| Expo (mobile/web)       | ✅ RUNNING `:3000`                  | Welcome screen «Don't buy a car blind» рендерится, EN/RU/DE i18n |
| Web-app SPA (Vite)      | ✅ BUILT + HTTP 200                 | `/api/web-app/` отдаёт Auto Search public SPA                   |
| Admin SPA (Vite)        | ✅ BUILT + HTTP 200                 | `/api/admin-panel/` отдаёт админ-панель                         |
| Redis                   | ⚠️ NOT INSTALLED — fallback NO-OP   | warning-spam в логах, orchestrator работает в degrade-режиме    |
| NestJS legacy slot      | ⚪ Отключён (`NESTJS_ENABLED=0`)    | catch-all → 404, breaker неактивен                              |

**Smoke-тесты:**
```
GET  /api/health                              → 200 {db:connected, nestjs:disabled}
POST /api/auth/login admin@autoservice.com    → 200 + JWT
GET  /api/cities                              → 200 (112 городов, 8 стран: DE, AT, PL, UA, LV, LT, EE, BY)
GET  /api/marketplace/providers?city=berlin   → 200
GET  /api/admin-panel/                        → 200 (Admin SPA shell)
GET  /api/web-app/                            → 200 (Web-app SPA shell)
GET  /  (Expo)                                → 200 (Welcome screen render)
```

---

## 1. Что было сделано в этой сессии

1. ✅ Склонирован `github.com/aliyalens1-stack/23e3e23d2d` в `/tmp/repo_clone` → rsync в `/app` (с сохранением `.git`, `.emergent`, protected `backend/.env`, `frontend/.env`).
2. ✅ `pip install -r requirements.txt` (137 пакетов: pyotp, qrcode, reportlab, scikit-learn, litellm, emergentintegrations, stripe и др.).
3. ✅ `yarn install` в `frontend/` — Expo SDK 54, 1500+ пакетов.
4. ✅ `npm install --legacy-peer-deps && npm run build` в `web-app/` (Vite, dist готов).
5. ✅ `npm install --legacy-peer-deps && npm run build` в `admin/` (Vite, dist готов).
6. ✅ `supervisorctl restart backend` → стартовали все loops (orchestrator, feedback, strategy optimizer, vehicle refresh).
7. ✅ `supervisorctl restart expo` → bundle собран, welcome screen рендерится.
8. ✅ Seed-скрипты выполнены:
   - `seed_regional_providers.py` → 1680 организаций (DE/AT/PL/UA/LV/LT/EE)
   - `seed_customer_journey.py` → 6 car_requests, 7 inspection_jobs, 2 quotes, 1 report, 3 notifications
   - `seed_inspector.py` → пользователь inspector@autoservice.com
   - `seed_inspector_jobs.py` → 4 inspector jobs (offered/claimed/inspecting/report_ready)
   - `seed_marketplace_enrichment.py` → 4532 provider services + 13566 reviews
9. ✅ Обновлён `/app/memory/test_credentials.md` со всеми ролями (включая inspector@autoservice.com).
10. ✅ Создан этот документ.

---

## 2. Структура репозитория (`/app`)

```
/app
├── backend/        FastAPI монолит ~107k LOC, 600+ endpoints
│   ├── server.py   2400+ строк bootstrap + middleware + catch-all
│   ├── app/        48 поддоменов (admin / auth / billing / chat / escrow /
│   │               inspections / marketplace / orchestrator / payments /
│   │               provider / customer / inspector / car_selection /
│   │               offer_packages / two_factor / notifications / vehicles …)
│   ├── seed_*.py   8 seed-скриптов
│   ├── prod_readiness.py  rate-limit + idempotency + alerts + circuit-breaker
│   ├── requirements.txt   137 пакетов
│   └── tests/      pytest scaffold
│
├── frontend/       Expo Router (SDK 54), 130+ экранов
│   ├── app/        file-based routing (auto-request, booking, chat, inspector,
│   │               provider, customer, dashboard, packages, payments, profile,
│   │               quote, request, review, selection, vehicles, zones, …)
│   ├── src/        utils + theme + components + i18n (de/en/ru) + context
│   ├── package.json (axios, zustand, i18next, react-i18next, expo-camera,
│   │                expo-image-picker, expo-location, @gorhom/bottom-sheet)
│   └── app.json    Camera/Location/Photo permissions задекларированы
│
├── web-app/        Vite + React 18 SPA — публичная зона (60+ страниц)
│   └── dist/       артефакт билда → отдаётся FastAPI на /api/web-app/
│
├── admin/          Vite + React 18 SPA — админка (79+ страниц, Radix + Tailwind)
│   └── dist/       артефакт билда → отдаётся FastAPI на /api/admin-panel/
│
├── shared/         cross-package domain logic (cognition guardrails, типы)
├── audit/          SLA / Redis / journey contract документы
├── memory/         PRD + 70+ sprint-документов
├── test_reports/   iteration_1..13 + BASELINE
├── tests/          e2e сценарии
└── AUDIT_*.md      исторические аудиты (FRESH, DEPLOY, FULL + этот файл)
```

---

## 3. Доменная модель

Продукт — **многоролевая платформа** покупки и обслуживания авто (Восточная Европа + DACH):

| Роль      | Use case                                                                |
| --------- | ----------------------------------------------------------------------- |
| Customer  | Заказать осмотр (pre-purchase inspection), найти СТО / мойку / диагностику |
| Provider  | СТО / автомойка / шиномонтаж / диллер — принимает заказы                |
| Inspector | Сертифицированный инспектор — выполняет TÜV-style 60-point чек          |
| Admin     | Governance, провайдерская гигиена, escrow, аналитика, биллинг           |

**Главные подсистемы (по числу endpoints):**

1. `/api/admin/*`         — 153 (governance, provider hygiene, observability)
2. `/api/provider/*`      — 81
3. `/api/inspector/*`     — 47
4. `/api/customer/*`      — 33
5. `/api/marketplace/*`   — 25
6. `/api/payments/*`      — 19
7. `/api/chat/*`          — 15
8. `/api/inspections/*`   — 14
9. `/api/car-selection/*` — 13
10. `/api/auth/*`         — 12 (JWT + 2FA TOTP + switch-account)

Прочие: orchestrator, zones, pricing, geo, feedback, service-requests, billing, quick-request, notifications, matching, vehicles, offer_packages, escrow, service_chat, runtime_ledger, observatory, parsers (mobile.de/auto.de).

---

## 4. Интеграции (подключены в коде)

| Интеграция              | Где                                              | Статус                          |
| ----------------------- | ------------------------------------------------ | ------------------------------- |
| Stripe                  | `app/billing/*`, `app/escrow/*`, `app/payments/*`| ⚠️ Hardcoded `sk_test_` в seed  |
| Stripe-Crypto           | `app/payments/checkout_simple.py`                | emergent-proxy fallback         |
| PayPal                  | `app/payments/router_paypal.py`                  | mock-режим                      |
| OpenAI (LLM)            | `requirements.txt` openai==1.99.9                | SDK подключён                   |
| Google Generative AI    | google-genai 1.71, google-generativeai 0.8.6     | SDK подключён                   |
| Boto3 (S3)              | boto3 1.42, s5cmd                                | SDK подключён                   |
| Redis                   | redis==7.4.0 + fallback NO-OP                    | ⚠️ Сервис не запущен            |
| WebSockets              | websockets==16, socket.io-client (web-app)       | подключено                      |
| Leaflet (карты)         | web-app/src                                      | подключено                      |
| Scikit-learn (ML)       | scikit-learn 1.8 (visibility scoring)            | подключено                      |
| ReportLab + qrcode      | inspection PDF + 2FA QR                          | подключено                      |
| litellm                 | 1.80 (multi-provider LLM)                        | подключено                      |
| emergentintegrations    | 0.1.0                                            | подключено                      |
| Postmark webhooks       | `app/notifications/webhooks/postmark.py`         | подключено                      |

---

## 5. Безопасность

### ✅ Хорошо
- JWT с настраиваемым `JWT_SECRET` (через .env)
- bcrypt для паролей (`app/core/security.py`)
- 2FA TOTP с QR (`app/two_factor/*`)
- Rate-limit + idempotency middleware (`prod_readiness.py`)
- Test-bypass token через env
- Audit log (`write_audit`)
- Stripe key validation (префиксы `sk_test_`/`sk_live_`)
- Catch-all NestJS proxy возвращает чистую 404

### ⚠️ Замечания

| #  | Что                                                                    | Файл                                 | Серьёзность   |
| -- | ---------------------------------------------------------------------- | ------------------------------------ | ------------- |
| S1 | Hardcoded Stripe **test** keys в seed                                  | `app/integrations/seed.py`           | 🟡 medium     |
| S2 | `JWT_SECRET` имеет дефолт в коде                                       | `app/core/config.py`                 | 🟠 high (для прода) |
| S3 | `ADMIN_PASSWORD='Admin123!'` дефолт в коде                             | `app/core/config.py`                 | 🟡 medium     |
| S4 | Catch-all CORS `*`                                                     | `server.py` (CORSMiddleware)         | 🟡 medium (для прода ограничить домены) |

---

## 6. Известные runtime-баги (из предыдущих аудитов)

Из `AUDIT_E1_2026_02_19_FULL.md` остаются **19 ошибок класса E9/F63/F7/F82** (undefined names), потенциальные 500-ки:

| # | Файл                                       | Строка | Проблема                                       |
| - | ------------------------------------------ | ------ | ---------------------------------------------- |
| B1 | `app/orchestrator/router.py`              | 50-107 | **13× `undefined name 'random'`** — модуль не импортирован |
| B2 | `app/orchestrator/router.py`              | 215    | `undefined name 'seed_orchestrator_rules'`     |
| B3 | `app/marketplace/quick_request.py`        | 871    | `undefined name 'logger'`                      |
| B4 | `app/service_chat/router.py`              | 220    | `undefined name '_find_user_by_id'`            |
| B5 | `app/service_chat/router.py`              | 271    | `undefined name '_increment_user_field'`       |
| B6 | `server.py`                                | 1439   | `undefined name 'start_nestjs'` (legacy slot)  |
| B7 | `app/core/bootstrap.py`                   | 171    | `global nestjs_process` unused                 |

Скрыты из-за редкого вызова соответствующих endpoint'ов. Рекомендую закрыть в первом же спринте.

---

## 7. Состояние Mongo (после сидов)

```
collections:        83
users:              7  (admin + customer + provider + 2× legacy inspector + inspector@autoservice + ещё demo)
organizations:      1691
provider_locations: 1691
providerservices:   4532
reviews:            13566
car_requests:       10
inspection_jobs:    17 (включая 4 inspector-flow: offered/claimed/inspecting/report_ready)
request_quotes:     2
notifications:      4
```

Happy-path данные есть для customer / provider / inspector / admin.

---

## 8. Сервисы и маршрутизация

```
$ supervisorctl status
backend            RUNNING   :8001
expo               RUNNING   :3000
mongodb            RUNNING   :27017
code-server        RUNNING
nginx-code-proxy   RUNNING
```

**Маршрутизация (Kubernetes ingress):**

- `https://mobile-app-expo-7.preview.emergentagent.com/`        → port 3000 (Expo / Web bundle)
- `https://mobile-app-expo-7.preview.emergentagent.com/api/*`   → port 8001 (FastAPI)
  - `/api/admin-panel/*` → отдаёт `admin/dist`
  - `/api/web-app/*`     → отдаёт `web-app/dist`

---

## 9. Что не блокирует, но стоит учесть

| #  | Что                                                                       | Сложность | Эффект                                   |
| -- | ------------------------------------------------------------------------- | --------- | ---------------------------------------- |
| R1 | Исправить 19 F821 (undefined names) — особенно `random` в orchestrator    | 30 мин    | 🟢 Убрать скрытые 500-ки                 |
| R2 | Поставить Redis (`apt-get install redis-server`) + supervisor entry       | 15 мин    | 🟢 Убрать warning-спам orchestrator      |
| R3 | Стрипнуть hardcoded Stripe keys → env-driven                              | 20 мин    | 🟡 Гигиена секретов                      |
| R4 | Hardening: убрать дефолты JWT_SECRET / ADMIN_PASSWORD из `core/config.py` | 15 мин    | 🟠 Безопасность на проде                 |
| R5 | 191 × F401 unused imports + 4370 × E501 длинные строки — `ruff check --fix` | 5 мин   | 🟡 Чистота кода                          |
| R6 | Расширить root README с инструкцией запуска (сейчас 1 строка)             | 10 мин    | 🟢 DX                                    |
| R7 | Сузить CORS `allow_origins` для прода                                     | 5 мин     | 🟡 Безопасность                          |

---

## 10. Контракт для следующего шага

**Учётные данные (синхронизированы с `/app/memory/test_credentials.md`):**

| Роль                                | Email                       | Password      |
| ----------------------------------- | --------------------------- | ------------- |
| Admin                               | admin@autoservice.com       | Admin123!     |
| Customer                            | customer@test.com           | Customer123!  |
| Provider                            | provider@test.com           | Provider123!  |
| Inspector (legacy demo)             | inspector@test.com          | Inspector123! |
| Inspector (seed_inspector_jobs)     | inspector@autoservice.com   | Inspector123! |

**Конечные точки:**

- Backend API:  `https://mobile-app-expo-7.preview.emergentagent.com/api/*`
- Expo (mobile/web): `https://mobile-app-expo-7.preview.emergentagent.com/`
- Admin SPA:    `https://mobile-app-expo-7.preview.emergentagent.com/api/admin-panel/`
- Web SPA:      `https://mobile-app-expo-7.preview.emergentagent.com/api/web-app/`
- MongoDB:      `mongodb://localhost:27017/test_database`

---

## ✍ Резюме

**Состояние: 🟢 Полностью развёрнуто.** Все 5 слоёв (backend / Mongo / Expo / web-app / admin) работают, smoke-тесты зелёные, demo-данные загружены для всех ролей. Можно начинать совместную разработку.

С чего стартуем дальше — на ваш выбор:
- **A.** Закрыть критические баги (R1 — 19 undefined names) + harden конфиг (R4)
- **B.** Завести Redis (R2) и убрать warning-спам orchestrator
- **C.** Новая фича / экран / интеграция в моб. приложении (Expo)
- **D.** Доработка web-app SPA (Vite) или admin-панели
- **E.** Глубже изучить какой-то конкретный поддомен (inspector flow, escrow, payments, …)
