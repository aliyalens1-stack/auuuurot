# Wave Δ — Web ↔ Mobile Parity + Admin Audit
**Date:** 2026-02-19 · **Agent:** E1

## Admin panel audit

Live login flow тест: `/api/admin-panel/` → login → Control Tower dashboard.

| Аспект | Результат |
|---|---|
| Login (`admin@autoservice.com` / `Admin123!`) | ✅ 200, редирект в Control Tower |
| Console errors (init + login + dashboard load) | **0 errors / 0 warnings** |
| Sidebar surfaces (визуальная проверка) | Auto Requests, Service Marketplace, Marketplace Map, Bid/AutoBid/Boost/Withdrawal Audit, Zone Operations, Ops Center, Topology, Live Monitor, Geo Ops, Forecast (ML), Dashboard — **все рендерятся** |
| KPI cards в Control Tower | 8 карточек (active customers, masters, заявки сегодня, GMV, конверсия, ответ мастеров, открытые споры) — **все живые** |
| Live event stream | orchestrator:zone_action / provider:push / zone:surge_changed — **тянется в realtime** |
| Health panel | Рынок (Критично), Supply/Demand, Время ответа, Конверсия в booking, Завершение bookings — **все 5 метрик читаются** |

**Вердикт:** admin в production-ready состоянии. Старый отчёт `AUDIT_E2_ADMIN_2026_05_28.md` про 9 сломанных страниц **устарел** — последние спринты (M11/M12/G2/Wave 1/Wave 2/Wave 3) их починили.

## Что добавлено в web-app (parity с Expo)

### 1️⃣ Биржа услуг — `/service-marketplace`
Полная копия mobile `service-marketplace/exchange.tsx` логики на вебе.

| Surface (mobile Expo) | Surface (web) | Endpoint |
|---|---|---|
| `app/service-marketplace/index.tsx` | `web-app/src/pages/public/ServiceMarketplacePage.tsx` | `GET /api/marketplace/categories` |
| `app/service-marketplace/exchange.tsx` | `web-app/src/pages/public/ServiceMarketplacePage.tsx` | `GET /api/marketplace/feed` |
| Stats hero | Stats hero (3 карточки: openRequests / totalBids / cities) | `GET /api/marketplace/feed/stats` |

**Что реализовано:**
- 9 категорий (repair / tow / wash / detailing / battery / parts / delivery / inspection / car_selection) — chip-фильтры с счётчиками
- Фильтры: город (4 ENV-города), срочность (normal/urgent/emergency), поиск по тексту
- Карточка заявки: emoji + категория, badge срочности, город, relative time, заголовок, описание, бюджет, ставки, CTA «Откликнуться» (auth-gated → /login или /provider/inbox)
- Empty state с CTA сброса фильтров
- Связь с приложением: внизу страницы баннер «Биржа всегда с собой — в мобильном приложении» → /mobile-app

### 2️⃣ Mobile App promo — `/mobile-app`
Новый full-screen лендинг продаёт Expo-приложение.

- Hero с QR-кодом (api.qrserver.com → ссылка на preview tunnel)
- 2 CTA: «Открыть preview в браузере» + App Store / Google Play badges (скоро)
- 4 bullet-фичи: 9 категорий · гео-фильтр · escrow · 3 языка
- 6 feature-карточек: Quick Request · Push · Гео-фильтр · Фото/видео · Escrow+Trust · 3 языка
- Final CTA — открыть preview

### 3️⃣ Navigation + footer
- `PublicShell.tsx`: добавлены 2 пункта в desktop+mobile nav — «Биржа услуг» (Wrench icon) и «Приложение» (Smartphone icon)
- `footer.Платформа`: добавлены «Биржа услуг» и «Мобильное приложение»

### 4️⃣ Home page Mobile-Strip
- `MarketplaceHome.tsx`: добавлена 8-я секция перед футером — большой жёлтый блок «Биржа автоуслуг — в кармане» с 2 CTA («Узнать больше» → `/mobile-app`, «Открыть биржу в браузере» → `/service-marketplace`) и инфо-картой «9 категорий · 24/7 live exchange»

### 5️⃣ Backend — demo seed
- `backend/seed_service_marketplace.py` (новый, idempotent): 10 open service_requests по 9 категориям × 4 городам так, чтобы биржа была не пустой сразу после fresh deploy

## Тесты (e2e через preview)

| Проверка | Результат |
|---|---|
| `/api/marketplace/feed` returns 10 items | ✅ |
| `/api/marketplace/categories` returns 9 категорий | ✅ |
| `/api/marketplace/feed/stats` returns openRequests=10, cities=4 | ✅ |
| `/service-marketplace` рендерится, 10 cards, 0 console errors | ✅ |
| `/mobile-app` рендерится, QR present, 0 console errors | ✅ |
| Home page содержит mobile-strip + 2 новых nav-link | ✅ |
| Admin login → dashboard 0 errors | ✅ |

## Файлы
- `+ backend/seed_service_marketplace.py`
- `+ web-app/src/pages/public/ServiceMarketplacePage.tsx`
- `+ web-app/src/pages/public/MobileAppPage.tsx`
- `~ web-app/src/App.tsx` — 2 lazy imports + 2 routes
- `~ web-app/src/shells/PublicShell.tsx` — nav + footer
- `~ web-app/src/pages/public/MarketplaceHome.tsx` — Mobile Strip section
