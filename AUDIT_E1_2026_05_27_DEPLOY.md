# 🔍 Полный аудит проекта — Search Experts (CarReady)
**Дата:** 2026-05-27  
**Агент:** E1  
**Источник:** https://github.com/aliyalens1-stack/141242412412421  
**Окружение:** Emergent preview (Expo SDK 54 + FastAPI + MongoDB)

---

## 1. Резюме (TL;DR)

✅ **Проект развёрнут и работает.** Это зрелый full-stack маркетплейс **предпокупочной инспекции автомобилей в Германии** (Berlin, Hamburg, Munich, Frankfurt+) с тремя клиентами: mobile-app (Expo), web-app (Vite), admin (Vite) и одним общим backend (FastAPI + опциональный NestJS).

| Компонент | Статус | Примечание |
|---|---|---|
| Backend FastAPI (`/api/health`) | 🟢 ok, db connected | 8001 |
| Frontend Expo (welcome) | 🟢 рендерится через tunnel | i18n EN/DE/RU, темы dark/light |
| MongoDB (`test_database`) | 🟢 ~80 коллекций с данными | users, bookings, requests, reviews, zones |
| Auth (register / login) | 🟢 JWT работает | bcrypt, 2FA готов |
| Redis | 🟡 недоступен — fallback NO-OP активирован | продакшен потребует включить |
| NestJS proxy | ⚪ disabled (по health) | опциональный модуль |
| web-app & admin | ⚪ не подняты в этом контейнере | по умолчанию контейнер под Expo+FastAPI |

---

## 2. Архитектура

```
141242412412421/
├── backend/                ← FastAPI (server.py 1582 строк) + NestJS подсистема
│   ├── server.py           ← 140 include_router(), ~621 endpoints
│   ├── app/                ← 50+ доменных модулей (см. ниже)
│   ├── seed_*.py           ← 9 seed-скриптов (inspectors, cities, providers, journey)
│   ├── prod_readiness.py   ← скрипт production-проверки
│   └── tests/              ← pytest backend-тесты
├── frontend/               ← Expo mobile (SDK 54, expo-router, React 19, RN 0.81.5)
│   ├── app/                ← 152 .tsx экрана (file-based routing)
│   └── src/                ← 183 файла: components, context, services, i18n, theme, ...
├── web-app/                ← Vite + React + Tailwind (публичный сайт)
├── admin/                  ← Vite + React + Tailwind (админка)
├── shared/                 ← Кроссплатформенный слой
│   └── domain/             ← contracts, formatters, identity, parsers, state-machines, validators
├── memory/                 ← 80+ MD-файлов архитектурной памяти (sprint-логи, audit-фризы)
├── docs/                   ← Q1-документация
└── tests/                  ← e2e-тесты
```

### 2.1 Backend — доменная карта (`backend/app/`)

| Группа | Модули |
|---|---|
| **Identity & access** | `core`, `two_factor`, `governance`, `customer`, `provider`, `inspector` |
| **Marketplace ядро** | `marketplace`, `matching_v2`, `service_marketplace`, `assignments`, `offer_packages`, `packages`, `pricing` |
| **Заявки и оферы** | `auto_requests`, `car_selection`, `car_selection_thread`, `inspection`, `inspections` |
| **Деньги** | `payments`, `billing`, `escrow`, `revenue`, `runtime_ledger`, `disputes` |
| **Коммуникация** | `chat`, `service_chat`, `notifications`, `customer_continuity` |
| **Гео / зоны** | `geo`, `ops_map`, `service_marketplace`, `provider_trust` |
| **Интеллект и ML** | `intelligence`, `ml`, `customer_cognition`, `market_playbooks`, `orchestrator`, `growth`, `retention`, `referrals` |
| **Контент** | `media`, `vehicles`, `parsers`, `reports`, `reputation` |
| **Платформа** | `system`, `observatory`, `performance`, `workers`, `static`, `integrations`, `push`, `admin` |

**Endpoints:** ~621 declared, 140 routers, всё подключено через `app.include_router(...)`.

### 2.2 Frontend — карта экранов

Ключевые группы (top-level `/app/frontend/app/`):
- **Auth:** `index.tsx`, `login`, `register`, `forgot-password`, `verify-email`, `role-select`, `security-2fa`, `2fa-verify`
- **Onboarding:** `city-select`, `partner-register`
- **Customer:** `(tabs)`, `auto-request/*`, `booking/*`, `customer/*`, `quote/*`, `request/*`, `payment*`, `selection/*`
- **Inspector / Provider:** `inspector/*`, `provider/*`, `provider-boost*`, `provider-intelligence`, `dashboard/*`
- **Marketplace:** `service-marketplace`, `packages/*`, `subscription/*`
- **Operational:** `admin/*`, `operator/*`, `organization/*`, `disputes*`, `zones*`
- **Misc:** `chat/*`, `messages`, `notifications`, `favorites`, `profile/*`, `settings`, `support`, `terms`, `privacy`

**Технологии frontend:** expo-router 6, expo-camera 17, react-i18next 17, zustand 5, @gorhom/bottom-sheet 5, react-native-reanimated 4, @react-navigation/* 7.

### 2.3 Shared (`shared/domain/`)
Кроссплатформенные TS-модули, доступны через alias `@platform/*`:
- `contracts/` — типы DTO
- `formatters/` — деньги, даты, расстояния
- `identity/` — роли, capabilities
- `parsers/` — VIN, odometer, листинги авто
- `state-machines/` — состояния заявок/инспекций
- `validators/` — Zod-схемы

Подключено в `frontend/metro.config.js` через `extraNodeModules`.

---

## 3. Данные в MongoDB (`test_database`)

После rebase из репо база уже содержит обширный seed:

| Категория | Коллекции и записи |
|---|---|
| Identity | `users: 5`, `organizations: 11`, `branches: 11` |
| Marketplace | `services: 12`, `servicecategories: 8`, `providerservices: 55`, `provider_skills: 43`, `provider_locations: 11`, `provider_availability: 11`, `provider_performance: 11` |
| Заявки/оферы | `car_requests: 9`, `bookings: 27`, `quotes: 10`, `quick_requests: 1`, `quick_request_offers: 1` |
| Инспекции | `inspection_jobs: 9`, `inspection_reports: 13`, `inspection_reports_v2: 3` |
| Деньги | `payments: 7`, `payment_transactions: 2`, `auction_charges: 3`, `disputes: 3` |
| Отзывы | `reviews: 65` |
| Геозоны | `zones: 15`, `zone_snapshots: 210`, `zone_distribution_config: 15` |
| Оркестратор | `orchestrator_logs: 116`, `governance_actions: 52`, `auto_action_rules: 6`, `action_chains: 4` |
| Notifications | `notifications: 4`, `alert_dispatches: 23` |
| Наблюдаемость | `market_state_snapshots: 108`, `audit_logs: 30`, `system_logs: 2`, `failsafe_incidents: 8` |

Около **80 коллекций** заполнены. Дополнительные seed-скрипты (`seed_customer_journey.py`, `seed_marketplace_enrichment.py`, `seed_provider_trust.py` и т.д.) доступны при необходимости расширить датасет.

---

## 4. Smoke-тесты (выполнены)

| Тест | Результат |
|---|---|
| `GET /api/health` | `{"status":"ok","db":"connected","nestjs":"disabled"}` ✅ |
| `GET /api/cities` | возвращает Berlin, Hamburg, Munich, Frankfurt и др. ✅ |
| `POST /api/auth/register` | JWT + user object ✅ |
| `POST /api/auth/login` | JWT + user object ✅ |
| Expo tunnel | `Tunnel ready. Waiting on http://localhost:3000` ✅ |
| Welcome screen (preview) | Рендерится: «Search Experts / Don't buy a car blind» ✅ |

**Тестовые креды (созданы во время аудита):**  
`audit_test@example.com` / `Test12345!` — роль `customer`. Сохранено в `/app/memory/test_credentials.md`.

---

## 5. Безопасность — экспресс

✅ **OK**
- Нет хардкода секретов в `server.py`/`app/*` (grep по `SECRET|API_KEY|TOKEN|PASSWORD=...` пусто).
- `.env` используется через `os.environ` / `os.getenv`.
- bcrypt + JWT (PyJWT) подключены.
- 2FA-модуль (`app/two_factor`) присутствует.
- CORS, JWT exp=7 дней (видно из JWT payload `iat`/`exp`).

⚠️ **На проверку**
- Redis отключён → rate-limit / sessions работают в **NO-OP fallback**. Для production обязательно поднять Redis или включить альтернативу.
- В `.env` backend хранится только MongoDB URL. Stripe / SendGrid / SMTP / Postmark / Push ключи будут нужны на следующих этапах (соответствующие webhook'и уже зарегистрированы: `ar_webhook_router`, `postmark_webhook_router`).
- TODO/FIXME в backend: **4 шт.** (низкий уровень) — некритично.

---

## 6. Что НЕ запущено в этом контейнере

| Компонент | Причина | Как поднять |
|---|---|---|
| `web-app/` (Vite сайт) | Контейнер настроен под Expo на порту 3000 | Отдельный пайплайн / отдельный preview |
| `admin/` (Vite админка) | То же | То же |
| NestJS proxy (`backend/src/`) | Включается флагом `NESTJS_PROXY=1` | Поднять `nest start` и проксировать |
| Redis | Не установлен в pod | `apt-get install redis-server` или managed Redis |
| Stripe webhook real-mode | Нет live keys | Добавить `STRIPE_SECRET_KEY` через ask_human |

---

## 7. Архитектурная зрелость

Это **не свежий проект**. В `/memory/` лежит ~80 структурированных MD-документов: phase-планы (3A/3B/3C/3D/3.4/5/6/7/9), sprint-логи (1a/1b/1c/1d…, 2/3/3a/4/8), архитектурные фризы (`pricing_v2_closure`, `notify_pref_1_frozen`, `stripe_1_wired_2026_05_15`, `customer_email_receipt_1_frozen`). 

Корневые отчёты: 14 файлов `AUDIT_*.md` + `PRODUCTION_READINESS.md` + `INSPECTOR_REPORT_FLOW_AUDIT.md` + `PHASE1_INSPECTOR_FLOW_COMPLETE.md`. История develop-итераций сохранена.

**Вывод:** проект на стадии «pre-production polish» — функционал заявлен на 90%+, нужны: реальные ключи интеграций, продакшен-Redis, отдельный CI-деплой web-app и admin, финальный e2e-pass.

---

## 8. Рекомендации к следующему шагу

Когда продолжим, рекомендую выбрать одно из направлений:

1. **Запустить полный e2e сценарий** «customer → request → matching → offer → payment → inspection → report» через `testing_agent` и зафиксировать список реально работающих/сломанных потоков.
2. **Включить недостающие интеграции** (Stripe live, Postmark email, push notifications) — попрошу ключи.
3. **Развернуть web-app и admin** на отдельных preview-инстансах для трёх-фронтального QA.
4. **Поднять Redis** и проверить, что rate-limit, dispatcher, sessions работают «по-настоящему», не через NO-OP.
5. **Целевая доработка фич** — скажите, какой пользовательский поток финализируем первым (customer auto-request, inspector cabinet, admin verification queue, escrow/disputes).

Жду указания, какое направление берём первым.
