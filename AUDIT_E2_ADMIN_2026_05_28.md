# 🔍 Аудит админ-панели — Search Experts

**Дата:** 2026-05-28
**Агент:** E2
**Метод:** реальные HTTP-вызовы каждого endpoint'а + рендер каждой страницы в браузере под admin-пользователем.

---

## 1. TL;DR

**Админка ≠ полностью функциональна. Она была заморожена примерно в Sprint 21, а Expo + backend ушли вперёд минимум на 5–10 спринтов.**

- ✅ **17 страниц работают полностью** (Dashboard, Service Marketplace, Auto Requests, Car Selection, Disputes, Verification Queue, Reputation, Ops Map, Zones, Governance, Forecast, Workers, Integrations, Live Feed, Market Metrics, Billing Revenue, Reports).
- ⚠️ **7 страниц СЛОМАНЫ** (UI вызывает endpoint'ы, которых нет в backend → 404 → пустая страница или белый экран с React-error).
- ⚠️ **34 backend-эндпоинта по маркетплейсу/торгам/ордерам/буст-ставкам существуют, но НЕ имеют admin-UI** — оператор не может ни увидеть, ни вмешаться.

---

## 2. Сломанные страницы — `404 Endpoint not found`

Подтверждено живыми curl + перехватом сетевых ошибок в Chromium console.

| Страница (URL в админке) | Вызов из UI | Backend ответ | Что видит оператор |
|---|---|---|---|
| `/admin/users` (UsersPage) | `GET /api/admin/users?limit=20&skip=0` | **404** | пустой список, ошибка в консоли |
| `/admin/customers` (CustomersPage) | `GET /api/admin/users?role=customer` | **404** | пустой список |
| `/admin/organizations` (OrganizationsPage) | `GET /api/admin/organizations` | **404** | пустой список |
| `/admin/providers` (ProvidersPage) | `GET /api/admin/organizations?type=provider` | **404** | пустой список |
| `/admin/bookings` (BookingsPage) | `GET /api/admin/bookings` | **404** | пустой список |
| `/admin/quotes` (QuotesPage) | `GET /api/admin/quotes/all` | **404** | пустой список |
| `/admin/payments` (PaymentsPage) | `GET /api/admin/payments` → **200** | формат ответа != ожидание UI | **React crash:** `Cannot read properties of undefined (reading 'length')` |
| `/admin/reviews` (ReviewsPage) | `GET /api/admin/reviews` | **404** *(правильный путь — `/api/admin/trust/reviews`)* | пустой список |
| `/admin/auto-payments` (PaymentsAndCreditsPage) | смешанные пути, часть 404 | частично | частично рендерится |

**Корневая причина:** В коде `/app/admin/src/services/api.ts` есть методы `getUsers/getOrganizations/getBookings/getPayouts/getReviews/getQuotes/...`, которые шлют запросы по путям из старого контракта **Sprint 6 envelope** (до миграции на C12A). Backend эти пути не реализует — они были когда-то в NestJS прокси, который сейчас отключён (`NESTJS_PROXY=0`).

---

## 3. Что в админке полностью работает

Реально вернули `200` и/или показали данные:

| Страница | Endpoint | Статус |
|---|---|---|
| Dashboard | `/api/admin/dashboard` | ✅ метрики, live-feed |
| Service Marketplace Exchange | `/api/admin/service-requests` + `/stats` + `/{id}/assign` + `/{id}/status` | ✅ список + статусы + назначение |
| Auto Requests | `/api/admin/requests` + `/stats` | ✅ полностью |
| Car Selection | `/api/admin/car-selection` + `/{id}/artifacts` + `/thread` + offer-packages | ✅ полностью |
| Disputes | `/api/admin/disputes` + `/{id}/resolve` | ✅ |
| Verification Queue | `/api/admin/verification-queue` | ✅ (пустая, но рендерится) |
| Reputation (Admin) | `/api/admin/reputation` + `/admin/trust/reviews` | ✅ |
| Ops Map | `/api/admin/ops-map/snapshot` + `/dispatch/heatmap` | ✅ |
| Zone Control / Geo Ops | `/api/admin/zones/*` + `/zones/dashboard` | ✅ |
| Governance Score | `/api/admin/governance/*` | ✅ |
| Forecast (ML) | `/api/admin/forecast/status` | ✅ |
| Workers | `/api/admin/workers/` | ✅ |
| Integrations | `/api/admin/integrations/` | ✅ Stripe/Postmark mgmt |
| Live Feed | `/api/admin/live-feed` | ✅ |
| Market Metrics | `/api/admin/metrics/market` | ✅ |
| Billing Revenue | `/api/admin/billing/revenue` + `/revenue/dashboard` | ✅ |
| Reports | `/api/admin/reports` | ✅ |
| Automation suite (15 страниц) | `/api/admin/automation/*`, `/orchestrator/*` | ✅ (это самый свежий слой) |
| Customer Notify | `/api/admin/customer-notify/*` | ✅ |

---

## 4. ⚠️ Маркетплейс / ордера / ставки — **большой GAP**

Это то, о чём ты прямо спросил.

### Что есть в backend (provider + customer side) — **43 эндпоинта:**

```
=== Marketplace bidding (provider/customer) ===
POST /api/marketplace/feed/{request_id}/bid          ← торги по фиду
GET  /api/marketplace/feed                            ← открытые ордера
POST /api/marketplace/quick-request                   ← быстрый запрос → авто-рассылка
POST /api/provider/service-requests/{rid}/quick-bid   ← быстрая ставка
GET  /api/provider/service-requests/{rid}/bids        ← все ставки по запросу
GET  /api/provider/service-requests/my-bids           ← мои ставки
POST /api/provider/service-requests/{rid}/withdraw    ← снять ставку
POST /api/provider/boost/bid                          ← буст-ставка
POST /api/provider/boost/auto-bid                     ← авто-буст-ставка
POST /api/provider/boost/auto-bid/aggressive          ← агрессивный авто-буст
POST /api/provider/boost/buy                          ← покупка буста
GET  /api/provider/boost/zone-advisor                 ← советник по зонам
POST /api/billing/boost/purchase                      ← оплата буста
GET  /api/zones/{zone_id}/auction                     ← состояние аукциона зоны
POST /api/quick-request/{rid}/accept                  ← provider принимает
POST /api/quick-request/{rid}/reject                  ← provider отклоняет
POST /api/service-requests/{rid}/accept-bid           ← customer принимает ставку
POST /api/car-selection/{rid}/offer-packages/{pid}/accept   ← пакет принят
POST /api/car-selection/{rid}/offer-packages/{pid}/decline  ← пакет отклонён
POST /api/provider/car-selection/{rid}/offer-packages/{pid}/deliver
POST /api/provider/car-selection/{rid}/offer-packages/{pid}/revise
... ещё 22 endpoint'а ...
```

### Что есть в admin для этого — **10 эндпоинтов**:

```
GET  /api/admin/service-requests              ✅ список запросов
GET  /api/admin/service-requests/stats        ✅ статистика
GET  /api/admin/service-requests/{id}         ✅ детали
POST /api/admin/service-requests/{id}/assign  ✅ принудительное назначение
POST /api/admin/service-requests/{id}/status  ✅ смена статуса
GET  /api/admin/car-selection/{rid}/offer-packages    ✅ пакеты по подбору
GET  /api/admin/car-selection/{rid}/offer-packages/{pid}
POST /api/admin/car-selection/{rid}/offer-packages/{pid}/revoke  ✅ отозвать пакет
GET  /api/admin/billing/boost/analytics       ✅ аналитика бустов
POST /api/admin/demand/{zone_id}/boost-supply  ✅ форсировать supply
```

### Конкретные дыры в admin (нет ни endpoint, ни UI):

| Что provider может сделать | Может ли admin увидеть? | Может ли вмешаться? |
|---|---|---|
| Поставить ставку на service-request | ❌ нет endpoint'a `/admin/service-requests/{rid}/bids` | ❌ нет |
| Включить **авто-буст** в зоне | ❌ нет endpoint'a `/admin/provider/boost/auto-bid` | ❌ нет |
| Поставить **агрессивную** ставку (auto-bid/aggressive) | ❌ невидимо | ❌ нет force-stop |
| Принять/отклонить quick-request | ❌ нет `/admin/quick-request/*` | ❌ нет |
| Снять ставку (withdraw) | ❌ нет audit | ❌ нет |
| Купить boost-пакет | частично через billing/boost/analytics | ❌ нет refund |
| Принять чужой offer-package | ✅ admin видит через car-selection | ✅ может отозвать (revoke) |
| Customer accept-bid на service-request | ❌ нет endpoint'a admin для аудита | ❌ нет |
| zone auction state | ❌ нет `/admin/zones/{id}/auction` | ❌ нет force-resolve |
| Bootstrap-bids (auto-create stub bids) | ❌ нет | ❌ нет |

**Перевод на бизнес-язык:** оператор сейчас **не может** ни увидеть, кто и за сколько забирал ордер, ни остановить агрессивный авто-буст конкретного провайдера, ни заблокировать спам-ставки, ни отменить покупку буст-пакета, ни вручную акцептировать ставку за клиента.

---

## 5. Что есть в Expo, но **полностью отсутствует** в админке

Систематический проход по доменам Expo и поиск admin-аналога.

| Expo-домен | Backend | Admin UI | Гэп |
|---|---|---|---|
| **Vehicles Memory System** (`/app/vehicles/*`, 6 backend endpoints) | ✅ полностью | ❌ **нет страницы** | оператор не видит, какие машины в системе, watchlist, ingest, refresh |
| **Watchlist + Market Searches** (`/api/watchlist`, `/api/searches`) | ✅ 7 endpoint | ❌ **нет страницы** | нет аудита сохранённых поисков |
| **Inspector Cognition** (drafts, journey-analytics, continuity, report-cognition) | ✅ 18 endpoint | частично через InspectionForensics | нет cognition-dashboard |
| **Provider Boost** (auto-bid, aggressive, zone-advisor, buy) | ✅ 7 endpoint | только billing/boost/analytics | нет UI для управления |
| **Quick-Request flow** (`/api/quick-request/*`) | ✅ 5 endpoint | ❌ **нет страницы** | админ не видит этот канал |
| **Inspector Offline Replay** (`/api/inspector/offline-replay/*`) | ✅ 4 endpoint | только `/admin/offline-replay/recent` (одна ручка) | нет полноценного UI |
| **Subscriptions** (`/app/subscription/*`) | ⚠️ есть в Expo, в backend ?-? | ❌ нет | unknown coverage |
| **Repair / Delivery flow** (`/app/repair`, `/app/delivery`) | ✅ часть | ❌ **нет страниц** | админ не видит ремонт/доставку |
| **Trust / Reviews moderation** | ✅ `/admin/trust/reviews` | ❌ ReviewsPage шлёт на `/admin/reviews` (404) | страница не работает из-за неверного пути |
| **Payouts (Stripe Connect Express)** | ✅ есть в Stripe Connect | ❌ нет `/admin/payouts` | админ не одобряет/холдит выплаты |
| **Referrals** | ✅ `/api/admin/referrals` + `/api/referrals/*` | ❌ нет страницы в App.tsx | endpoint есть, UI нет |
| **Auctions per zone** (`/api/zones/{id}/auction`) | ✅ есть | ❌ нет UI | критично для модерации |
| **Boost analytics (полная)** | ✅ есть analytics | ❌ нет страницы (только endpoint) | данные есть, кнопок нет |
| **Customer continuity / cognition** | ✅ есть в backend | частично | нет dashboard |
| **Push notifications (`/api/push/*`)** | ✅ 4 endpoint | ❌ нет страницы | админ не видит push status |
| **Realtime / Telemetry (`/api/system/realtime`, `/api/system/telemetry`)** | ✅ есть | частично SystemHealth | гэп |

---

## 6. Цифры

```
Backend endpoints всего:                628
  → admin:                              171
  → public/customer/provider/inspector: 457

Admin pages (Routes в App.tsx):         95
Admin pages, реально работающих:        ~75 (79%)
Admin pages, СЛОМАНЫХ (4xx/5xx):        ~9 (10%)
Admin pages, частично работающих:       ~11 (12%)

Marketplace bidding endpoints:
  provider/customer side:               43
  admin oversight side:                 10
  GAP (нет admin-видимости):            33 (77%)
```

---

## 7. Что починить — приоритизированный план

### 🔴 P0 — критичные, рендерят пустой/сломанный UI:
1. **Users / Customers** — нужен бэкенд `GET /api/admin/users` + детали + блокировка.
2. **Organizations / Providers** — `GET /api/admin/organizations` + CRUD.
3. **Bookings** — `GET /api/admin/bookings` + статусы + refund.
4. **Quotes** — `GET /api/admin/quotes/all` (либо переименовать UI на `/admin/requests` если это переименование).
5. **Reviews** — ReviewsPage сейчас шлёт на `/admin/reviews`, надо **переключить на `/admin/trust/reviews`** (быстрый фикс на 5 минут).
6. **PaymentsPage React crash** — починить shape response (`payments` приходит, но UI ждёт другую обёртку).
7. **Payouts** — `GET /api/admin/payouts` нет вообще, нужен новый router.

### 🟡 P1 — маркетплейс (то, о чём ты прямо спросил):
8. **Bids audit:** `GET /api/admin/service-requests/{rid}/bids` (видеть ставки), `GET /api/admin/provider/{slug}/bids` (история ставок провайдера).
9. **Quick-request admin:** `GET /api/admin/quick-request`, `/{id}`, force-resolve.
10. **Boost oversight:** `GET /api/admin/provider/boost/auto-bid/rules`, `POST /admin/provider/{slug}/boost/disable`, `/admin/boost/{purchase_id}/refund`.
11. **Zone auction:** `GET /api/admin/zones/{id}/auction`, `/admin/zones/{id}/auction/force-resolve`.
12. **Marketplace feed monitor:** UI поверх существующего `/admin/service-requests` + добавить вкладку «ставки/торги/buster log».

### 🟢 P2 — добавить страницы под существующие endpoint'ы:
13. Vehicles / Watchlist / Searches admin pages.
14. Referrals admin page.
15. Push notifications admin page.
16. Boost analytics dedicated page.
17. Repair / Delivery flow admin pages.

---

## 8. Тестовый admin для проверки

Уже создан и работает:
- email: `admin_audit@example.com`
- password: `AdminTest12345!`
- account kind: `admin` (sole, primary)
- Login: `https://expo-dev-build-9.preview.emergentagent.com/admin/login`

---

## 9. Что выбрать дальше

Скажи, какой блок берём первым — варианты:

**A. Быстрые победы (1 итерация, ~10–15 мин):**
- Починить ReviewsPage путь (`/admin/reviews` → `/admin/trust/reviews`)
- Починить PaymentsPage React crash (нормализовать response shape)
- Добавить пустые-state'ы для сломанных страниц (чтобы не было 404 без объяснений)

**B. P0 backend stubs (1–2 итерации, ~30–40 мин):**
- Добавить `/api/admin/users`, `/organizations`, `/bookings`, `/quotes/all`, `/payouts`, `/reviews` (универсальные list-ручки поверх существующих collections)

**C. Маркетплейс надзор (самое важное, ~1 час):**
- Добавить admin-видимость в bids + quick-request + boost + zone auctions
- Дать оператору **force-action**: cancel-bid, disable-boost, force-resolve-auction, refund-boost

**D. Все P0 + P1 разом** (~2 часа) — пройти весь список 1–12.

Какой вариант?
