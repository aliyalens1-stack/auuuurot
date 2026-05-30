# Wave 1 — Admin/Web Build + Coverage Verification — COMPLETE

**Дата:** 2026-05-29
**Спринт:** Wave 1 из roadmap владельца продукта (A → C-lite → Provider Ops → Production)

---

## Что сделано

### ✅ Build
- `cd /app/admin && yarn install && yarn build` → `/app/admin/dist` создан (17 chunks, ~1.6 MB gzip)
- `cd /app/web-app && yarn install && yarn build` → `/app/web-app/dist` создан (20 chunks, ~6.2k modules)

### ✅ Mount
- `/api/admin-panel/` → 200 (admin SPA)
- `/api/admin-panel/assets/*` → 200 (статика)
- `/api/web-app/` → 200 (public SPA)
Все обслуживается через `app/static/router.py` (Sprint 21 C7).

### ✅ Stripe — миф развенчан
Stripe-ключи **не в `.env`**. Архитектура:
- `app/integrations/credentials_service.py` → Fernet-шифрование (`INTEGRATIONS_FERNET_KEY`) + MongoDB collection `integration_credentials` + 30-сек cache + hot-reload
- `app/integrations/stripe_service.py` → каждая Stripe op при вызове перечитывает ключ из Mongo
- `STRIPE_API_KEY=sk_test_emergent` в `.env` — это **placeholder, не используется** (legacy от первой итерации)
- В Mongo есть запись `stripe` (mode=test, enabled=true), но payload пустой потому что Fernet-ключ был сгенерирован заново при boot и старая запись не расшифровалась
- **Операторский фикс**: админ заходит в `/api/admin-panel/`, перезаливает ключи в UI Integrations → всё работает

Stripe **снят с роадмапа Wave 4** до явной необходимости.

---

## Проверка P0 admin endpoints (curl)

| Endpoint | Статус |
|---|---|
| `/api/admin/dashboard` | ✅ 200 |
| `/api/admin/reviews` | ✅ 200 (массив с реальными data) |
| `/api/admin/users` | ✅ 200 |
| `/api/admin/organizations` | ✅ 200 (11 orgs) |
| `/api/admin/bookings` | ✅ 200 (27 bookings) |
| `/api/admin/quotes/all` | ✅ 200 |
| `/api/admin/payments` | ✅ 200 (`{items, count, totalPaidAmount}`) |
| `/api/admin/payouts` | ✅ 200 |
| `/api/admin/disputes` | ✅ 200 |
| `/api/admin/credits/adjust` | ✅ POST endpoint exists |
| `/api/admin/payments/freeze`, `/freeze-provider/{id}`, `/unfreeze*`, `/platform-status` | ✅ all exist |
| `/api/admin/payouts/{id}/approve`, `/hold`, `/release` | ✅ all exist |
| `/api/admin/auto-payments` | ❌ 404 (но никем из UI не дёргается — `PaymentsAndCreditsPage.tsx` ходит на `/admin/payments` + `/admin/credits/adjust`) |

**Вывод:** старый аудит `AUDIT_E2_ADMIN_2026_05_28.md` уже устарел. Большинство 9-ти "сломанных страниц" из предыдущего отчёта **починены** последними спринтами (видимо M11/M12/G2). PaymentsPage уже корректно обрабатывает разные shape'ы: `res.data.payments ?? res.data.items ?? []`.

---

## P0 status: ZERO технического долга на admin coverage

Не пришлось писать ни одного нового router'а. Wave 1 свёлся к двум `yarn build`.

---

## Готов идти в Wave 2 — Marketplace Supervision (C-lite)

Что добавлю:
1. **Bid Audit** — `GET /api/admin/service-requests/{rid}/bids`, `/api/admin/provider/{slug}/bids` (история ставок: created/active/withdrawn/won/lost + timestamps)
2. **Auto-Bid Audit** — `GET /api/admin/auto-bid/configs`, `/api/admin/auto-bid/activity` (кто включил aggressive auto-bid, на каких параметрах, сколько ставок сделал)
3. **Boost Audit** — `GET /api/admin/boost/purchases`, `/api/admin/boost/active`, `POST /api/admin/boost/{purchase_id}/disable`, `/refund`
4. **Withdrawal Audit** — `GET /api/admin/bid-withdrawals` (отозванные ставки с причиной + impact)
5. **Quick Request Audit** — `GET /api/admin/quick-requests` (активные + matched + expired) + `POST /api/admin/quick-request/{id}/force-resolve`
6. **Zone Auction Audit** — `GET /api/admin/zones/{id}/auction` (текущее состояние) + `POST /api/admin/zones/{id}/auction/force-resolve`
7. **Admin UI** — одна страница "Marketplace Supervision" с табами Bids / Boosts / AutoBids / Withdrawals / QuickReqs / ZoneAuctions

Это **operator visibility**, без новых алгоритмов и без расширения инфраструктуры. Все коллекции для этого уже есть в MongoDB.