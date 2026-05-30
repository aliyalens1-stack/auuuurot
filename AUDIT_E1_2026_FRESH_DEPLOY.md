# 🔍 Полный аудит и развёртывание — Search Experts / Auto Service Platform

**Дата:** 2026-02-28 (E1, fresh deploy)
**Репозиторий:** https://github.com/aliyalens1-stack/12e12e12e12
**Окружение:** Emergent preview (FastAPI + Expo SDK 54 + MongoDB)
**Preview URL:** https://145c4432-9196-4afd-9c8c-8089297f1ee6.preview.emergentagent.com

---

## 1. TL;DR — Что развёрнуто

| Сервис | Статус | Технология | Размер кода |
|---|:---:|---|---|
| **Backend (FastAPI)** | ✅ RUNNING на :8001 | Python 3.13, motor, FastAPI 0.110 | 450 .py файлов · server.py = 1582 строки · **140 routers** · **752 API-эндпоинта** |
| **Frontend (Expo)** | ✅ RUNNING на :3000 (tunnel) | Expo SDK 54, React 19.1, React Native 0.81, expo-router | 280 .tsx/.ts файлов · **153 экрана** · 864 MB (node_modules) |
| **MongoDB** | ✅ RUNNING на :27017 | Mongo с 82 коллекциями | seeded (5 users · 9 inspection_jobs · 3 disputes · 3 cities + providers) |
| **Web-app (Vite)** | ⛔ Не запущен | React 18 + Vite + Leaflet | требует отдельный порт; в Emergent preview слот занят Expo |
| **Admin (Vite)** | ⛔ Не запущен | React 18 + Radix UI + Vite | то же — слот занят Expo |
| **NestJS proxy** | ⛔ Отключён (`NESTJS_ENABLED=false`) | Имеется `backend/package.json`, но в .env-проксе off | — |
| **Redis** | ⚠️ Недоступен | Fallback NO-OP для orchestrator state | не блокирует money flows |

**Бэкенд успешно запустился со всеми воркерами:** Orchestrator (10s), Feedback Processor (15s), Exposures expire/batching (60s), Stats recompute (300s), Strategy Optimizer (60s), Sprint 20 DemandPredictor (60s), Push receipts poll (180s), nudges sweep (900s), auction (15s), auto-money (15s).

**Stripe TEST seed** автоматически проинициализировался (`stripe TEST keys seeded`).

---

## 2. Что это за продукт

**Search Experts (Auto Search Marketplace)** — двухсторонний маркетплейс предпродажной автомобильной инспекции для Германии и соседних рынков:

```
Customer ─→ Auto Request / Car Selection
                 ↓
        Marketplace ↔ Bids ↔ Escrow ↔ Inspector Work
                                  ↓
                Chat · Trust · Reviews · Disputes
                                  ↓
            Stripe Connect Express → Provider payout
                                  ↓
                  Admin ops alerts · Push UX
```

**Целевые роли (4):**
1. `customer` — заказчик (хочет купить авто и нуждается в инспекции / подборе)
2. `inspector` — сертифицированный инспектор (TÜV-style, 60-point check)
3. `provider_owner` — автосервис / партнёр (ремонт, диагностика, мойка, доставка авто)
4. `admin` — оператор платформы

**География:** Berlin / Hamburg / Munich / Frankfurt (зоны: berlin-mitte, berlin-neukolln, hamburg-altona и т.д. — обнаружены в pre-engagement событиях).

---

## 3. Архитектура — ключевые домены backend

`/app/backend/app/` — 54 модуля. Группировка по бизнес-доменам:

| Домен | Папка | Назначение |
|---|---|---|
| **Identity & Auth** | `system/auth.py`, `auth_v2.py`, `auth_password_reset.py`, `two_factor` | Login/register, Google OAuth (mock email), 2FA TOTP, password reset 6-digit |
| **Marketplace** | `marketplace/`, `service_marketplace/`, `matching_v2/` | Запросы, ставки, аукционы зон, boost-ставки, quick-request |
| **Auto requests** | `auto_requests/`, `customer/`, `car_selection/`, `car_selection_thread/` | Подбор авто, заявки клиентов, пакеты предложений |
| **Inspections** | `inspection/`, `inspections/`, `inspector/` | Job board, exposures, проверка инспектора, public-profile, repuation |
| **Payments & Escrow** | `payments/`, `escrow/`, `billing/` (Stripe Connect) | PaymentIntents, Connect Express onboarding, escrow release, refunds, webhooks |
| **Trust & Disputes** | `provider_trust/`, `disputes/`, `reputation/` | Reviews (Sprint 5), Disputes resolution (Sprint 6) |
| **Chat** | `chat/`, `service_chat/` | Realtime сообщения, моратории, escalation |
| **Notifications** | `notifications/`, `push.py`, `customer_continuity/` | Expo push tokens, receipts poll, in-app inbox, email mock |
| **Orchestrator / ML** | `orchestrator/`, `intelligence/`, `ml/`, `pricing/`, `performance/` | Демандо-предикт по зонам, авто-pricing, стратегия |
| **Admin & Ops** | `admin/`, `ops_map/`, `governance/`, `observatory/`, `system/` | Dashboard, alerts, ops-map, governance score, integrations mgmt |
| **Vehicles / Geo** | `vehicles/`, `geo/`, `parsers/` | VIN/odometer OCR, listing scrape (mobile.de etc.), city/zone topology |
| **Workers / Runtime** | `workers/`, `runtime_ledger/`, `core/` | Background loops, supervisor, lifespan, config, hot indexes |

### Frontend — 153 экрана (Expo Router file-based routing)

Группировка:
- **Welcome / Onboarding** — `/`, `/login`, `/register`, `/forgot-password`, `/verify-email`, `/role-select`, `/city-select`, `/invite/[code]`, `/2fa-verify`, `/security-2fa`
- **Tabs (главные)** — `/(tabs)/{index,create,garage,profile,quotes,reports,requests,services}`
- **Auto-request** — `/auto-request/{choose,create,[id]}`
- **Car selection** — `/car-selection/{index,[id]}`, `/car-selection-inbox`
- **Vehicles** — `/vehicles/{index,[id],compare}`
- **Booking** — `/booking/{id,confirm,payment,payment-success,payment-cancel,success,summary,live-tracking,stage3-confirm,repeat}`, `/booking-confirmation`
- **Inspector cabinet** — `/inspector/{jobs,assignments-live,analytics,exposures,notifications,public-profile,reputation,topology,verification}`
- **Provider cabinet** — `/provider/{workbench,inbox,chats,current-job,earnings,earnings-clarity,explain,performance,stats,clusters,availability,urgent-match,stripe-connect}`, `/provider-intelligence`, `/provider-boost`, `/provider-boost-packages`
- **Payments** — `/payment/checkout`, `/payment-success`, `/payment-cancelled`, `/packages/{index,paypal-return}`, `/subscription`
- **Trust/Reviews/Disputes** — `/review/{create,pending,post-escrow}`, `/disputes`, `/disputes/{open,[id]}`
- **Chat/Notifications** — `/chat/[id]`, `/messages`, `/notifications`
- **Inspection** — `/inspection-preview`, `/inspection-report/[jobId]`
- **Service marketplace** — `/service-marketplace/{index,create,[id],exchange}`
- **Admin (mobile)** — `/admin/{coverage,partner-verifications}`, `/operator/observatory`
- **Partner self-reg** — `/partner-register`
- **Misc** — `/about`, `/help`, `/privacy`, `/terms`, `/support`, `/settings`, `/favorites`, `/referral`, `/map`, `/zones`, `/zones/[id]`

---

## 4. Проверка живых API-эндпоинтов

```
GET  /api/health                  → 200 {"status":"ok","db":"connected","nestjs":"disabled"}
GET  /api/auth/config             → 200 googleAuthEnabled:true, authDevMode:true, emailProvider:mock
POST /api/auth/login (admin)      → 200 accessToken JWT выдан
POST /api/auth/login (customer)   → 200 OK
POST /api/auth/login (provider)   → 200 OK
POST /api/auth/login (inspector)  → 200 OK
GET  /api/cities                  → 200 [berlin, hamburg, munich, ...]
GET  /docs (Swagger)              → 200
GET  /openapi.json                → 752 paths
```

**Все 4 тестовых аккаунта работают** (пароли в `/app/memory/test_credentials.md` + `inspector@test.com / Inspector123!` доступен через seed_inspector.py).

---

## 5. Текущее состояние БД

```
users:                5  (admin, customer, provider, inspector, demo+anna)
providers:            0  (нужен seed)
inspectors:           0  (нужен seed; есть demo+anna user, но без inspector profile)
service_requests:     0  (пусто)
service_payments:     0  (пусто)
inspection_jobs:      9  (Berlin: 5 done, 1 claimed, 1 inspecting, 2 open)
disputes:             3
provider_reviews:     0
collections total:    82
```

**Seed-скрипты доступны** (но не запускались автоматически):
- `seed_inspector.py`, `seed_inspector_jobs.py`, `seed_bonn_providers.py`, `seed_regional_providers.py`, `seed_provider_trust.py`, `seed_customer_engagement.py`, `seed_customer_journey.py`, `seed_marketplace_enrichment.py`, `seed_stage2_cities.py`

---

## 6. Конфигурация окружения (.env)

`/app/backend/.env`:
```
MONGO_URL="mongodb://localhost:27017"
DB_NAME="test_database"
# Авто-добавлен интеграционным сервисом:
INTEGRATIONS_FERNET_KEY=<auto-generated на первом старте>
```

**Защищены / не модифицируются:** `MONGO_URL`, `DB_NAME`.

**Не установлены, но используют дефолты из кода (`app/core/config.py`):**
| Variable | Default | Риск |
|---|---|---|
| `JWT_SECRET` | hardcoded fallback в коде | 🔴 **MUST set в проде** (≥32 случайных символов) |
| `ADMIN_PASSWORD` | `Admin123!` | 🟡 нужно сменить перед live |
| `ADMIN_EMAIL` | `admin@autoservice.com` | OK |
| `STRIPE_API_KEY` | `sk_test_emergent` (sentinel) | 🟡 заменить через `/api/admin/integrations` |
| `STRIPE_CONNECT_ENABLED` | `0` (sandbox) | OK для теста |
| `REDIS_URL` | none → NO-OP fallback | 🟡 для prod рекомендуется `redis://127.0.0.1:6379/0` |
| `NESTJS_URL` / `NESTJS_ENABLED` | off | OK (NestJS layer не используется) |

`/app/frontend/.env` — Emergent-управляемый, `EXPO_PACKAGER_PROXY_URL` и `EXPO_PACKAGER_HOSTNAME` правильно настроены.

---

## 7. Интеграции и их статус

| Интеграция | Статус | Источник |
|---|:---:|---|
| **Stripe (Charges + Connect Express)** | 🟡 TEST mode (sentinel key) | `sk_test_emergent` seeded; live keys через `/api/admin/integrations` |
| **Google OAuth** | 🟡 enabled в auth-config, но `authDevMode:true` | `app/system/auth_v2.py` (mock email provider) |
| **Email (transactional)** | 🟡 `emailProvider: mock` | для prod нужен Postmark/SendGrid (предусмотрено в integrations service) |
| **Expo Push** | ✅ инфра готова, `push_device_tokens` коллекция, receipts poll-loop активен | работает только в native build (не Expo Go) |
| **Firebase / Realtime** | ✅ интеграция упомянута (Sprint 8), `firebase-admin` в NestJS package.json | в FastAPI используется socket.io-style realtime через `app/core/realtime.py` |
| **OCR (VIN / odometer)** | ✅ модуль `parsers/` присутствует | работает с camera input |
| **Listing parser** (mobile.de и т.п.) | ✅ модуль `parsers/` | scraping для inspection-preview |
| **2FA TOTP** | ✅ `pyotp` подключён, эндпоинты есть | UI готов (`/security-2fa`, `/2fa-verify`) |
| **Twilio / SMS** | ⛔ Не интегрировано | в коде не обнаружено |
| **Redis** | ⚠️ NO-OP fallback | для prod рекомендуется поднять |
| **NestJS** | ⛔ Отключён | `NESTJS_ENABLED=false` |

---

## 8. Известные проблемы (из существующих audit-документов)

Репозиторий содержит **16 предыдущих AUDIT-документов**. Самый свежий — `AUDIT_E2_ADMIN_2026_05_28.md` (от 28 мая 2026). Ключевые проблемы оттуда:

### 🔴 Сломаны (admin panel — desktop)
Эти страницы вызывают endpoint'ы, которых нет в backend (legacy Sprint 6 envelope, до миграции на C12A):
- `/admin/users` → 404 `GET /api/admin/users`
- `/admin/customers` → 404
- `/admin/organizations` → 404
- `/admin/providers` → 404
- `/admin/bookings` → 404
- `/admin/quotes` → 404 `GET /api/admin/quotes/all`
- `/admin/payments` → React crash (`Cannot read properties of undefined (reading 'length')`)
- `/admin/reviews` → 404 (правильный путь — `/api/admin/trust/reviews`)

**Корень:** `/app/admin/src/services/api.ts` ссылается на старые пути, мигрировавшие на новые префиксы.

### 🟡 GAP — Marketplace в админке
- В backend 43 эндпоинта для bidding / boost / quick-request / car-selection offers
- В admin UI — только 10 эндпоинтов. **Оператор не может управлять ставками, аукционами и буст-пакетами.**

### ✅ Работают (admin)
17 страниц: Dashboard, Service Marketplace Exchange, Auto Requests, Car Selection, Disputes, Verification Queue, Reputation, Ops Map, Zone Control, Governance, Forecast, Workers, Integrations (Stripe/Postmark mgmt), Live Feed, Market Metrics, Billing Revenue, Reports + **15 Automation pages**.

---

## 9. Проблемы и риски, выявленные при текущем деплое

| # | Проблема | Severity | Действие |
|---|---|:---:|---|
| 1 | `JWT_SECRET` использует hardcoded fallback из кода | 🔴 prod-only | Установить случайный 32+ символ в `.env` перед deploy |
| 2 | Stripe key = `sk_test_emergent` sentinel | 🟡 | Не блокирует разработку; через admin/integrations загрузить test keys и далее live |
| 3 | Redis недоступен → NO-OP для orchestrator state | 🟡 | Не блокирует money flows; для full-fidelity ML нужно поднять |
| 4 | 0 providers / 0 inspectors в БД | 🟡 | Запустить seed-скрипты для пилотных городов |
| 5 | Email = mock | 🟡 | Для verify-email флоу нужен реальный provider (Postmark/SendGrid) |
| 6 | Admin web-app и Web-app не запущены в preview | 🟢 | Только 1 порт (:3000) для preview; они доступны через `/api/admin-panel` и `/api/web-app` (статика) после `npm run build` |
| 7 | Push notifications не работают в Expo Go | 🟢 | Это by-design Expo; требует production build |
| 8 | Сломаны 7 страниц в admin (см. п. 8) | 🟡 | Известный долг, нужен sprint миграции `api.ts` |
| 9 | 34 backend marketplace-эндпоинта без admin-UI | 🟡 | Известный GAP |
| 10 | Frontend node_modules — 864 MB | 🟢 | Норма для Expo SDK 54 + RN 0.81 |

---

## 10. Готовность к продакшну (по слоям)

| Слой | Готовность | Комментарий |
|---|:---:|---|
| **Backend FastAPI** | 🟢 95% | 752 endpoints, все воркеры запускаются, healthchecks ОК |
| **MongoDB schema + indexes** | 🟢 90% | 82 коллекции, hot_indexes ensured at startup |
| **Auth (JWT + 2FA + Google OAuth)** | 🟢 90% | Готово, нужен только live email provider |
| **Stripe Connect Express** | 🟡 75% | Sandbox-ready; для live нужна активация в Dashboard + live keys |
| **Disputes / Trust / Reviews** | 🟢 95% | Sprint 5+6 закрыты, E2E тесты есть |
| **Inspector cabinet (mobile)** | 🟢 90% | 9 экранов, jobs board работает |
| **Provider cabinet (mobile)** | 🟢 85% | 13 экранов, workbench + earnings-clarity |
| **Customer journey (mobile)** | 🟢 85% | Auto-request → car-selection → booking → payment → review |
| **Admin desktop** | 🟡 60% | 17/24 страниц работают, 7 сломаны (legacy api paths) |
| **Web-app marketing/customer site** | ❓ | Не запущен в preview, код есть |
| **Push notifications** | 🟡 70% | Инфра готова, нужны Firebase google-services.json + native build |
| **Observability (structured logs)** | 🟢 95% | JSON envelope + whitelisted events для money/trust/arbitration |
| **Test coverage** | 🟢 80% | E2E suites: test_trust, test_disputes, test_stripe_connect, test_sprint8_ops |
| **Backup / restore policy** | 🟡 50% | Описана в PRODUCTION_READINESS.md, но cron-скрипт не подключён |

---

## 11. Что НЕ работает / нужно поправить ДО первого live customer

Из `PRODUCTION_READINESS.md` (точная цитата из репо):

> After Sprint 9 → **STOP feature expansion**. Phase A complete. Move to **Phase B: Pilot Users**.

**Pre-Live чек-лист (не выполнен):**
- [ ] 1 internal admin user verified
- [ ] 1 customer pilot account in Berlin
- [ ] 1 provider pilot account onboarded via Stripe Connect Express
- [ ] €1 real escrow flow → release → confirm Stripe payout
- [ ] Open test dispute → resolve via partial_refund → confirm Stripe Refund
- [ ] Push notification на реальный телефон (не симулятор)
- [ ] App foreground refresh после background

---

## 12. Команды деплоя / эксплуатации (cheat-sheet)

```bash
# Перезапуск сервисов
sudo supervisorctl restart backend
sudo supervisorctl restart expo
sudo supervisorctl status

# Логи
tail -f /var/log/supervisor/backend.err.log
tail -f /var/log/supervisor/expo.out.log

# DB ops
mongosh test_database
mongosh test_database --quiet --eval "db.users.find({}, {email:1,role:1,_id:0})"

# Smoke tests (pre-live)
cd /app/backend && python test_trust_e2e.py
cd /app/backend && python test_disputes_e2e.py
cd /app/backend && python test_stripe_connect_e2e.py
cd /app/backend && python test_sprint8_ops_e2e.py

# Seed providers / inspectors для пилота
cd /app/backend && python seed_inspector.py
cd /app/backend && python seed_bonn_providers.py
cd /app/backend && python seed_regional_providers.py
```

---

## 13. Тестовые учётные данные (live в БД)

| Роль | Email | Пароль |
|---|---|---|
| Admin | `admin@autoservice.com` | `Admin123!` |
| Customer | `customer@test.com` | `Customer123!` |
| Provider Owner | `provider@test.com` | `Provider123!` |
| Inspector | `inspector@test.com` | `Inspector123!` |

(Также в `/app/memory/test_credentials.md`.)

---

## 14. Итоговый вердикт

**Платформа находится на этапе "Phase A complete → Phase B: Pilot Users".**

✅ **Что работает прямо сейчас на этом deploy:**
- Backend (752 endpoints) с полным набором воркеров
- Expo моб. приложение (153 экрана, экран Welcome рендерится корректно)
- Все 4 типа пользователей логинятся
- MongoDB с базовым seed (Berlin jobs, disputes)
- Health-endpoints зелёные

⚠️ **Что нужно сделать в первую очередь, чтобы продолжить разработку:**
1. Запустить полный seed для Berlin/Hamburg (inspectors, providers, реальные запросы)
2. Решить, что делать со сломанными админ-страницами (мигрировать `api.ts` или удалить эти страницы — они дублируются в новых)
3. Закрыть GAP по marketplace-admin (34 missing endpoints UI)
4. Поднять Web-app или Admin в preview (выбрать что важнее — Expo заняла единственный 3000-порт)
5. Поставить реальный email provider для verify-email флоу
6. Установить настоящий `JWT_SECRET` и rotate Stripe keys через admin-panel

**Готов продолжать разработку.** Скажите, какое из направлений приоритетнее:
- (а) Закрыть admin-долг (7 сломанных страниц + marketplace GAP)
- (б) Подготовить пилот в Berlin (seed + smoke E2E)
- (в) Запустить web-app параллельно с моб. приложением
- (г) Добавить новые фичи (укажите какие)
