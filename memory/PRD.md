# Search Experts (A|SEARCH) — Product Requirements Document

> ## 🧊 FROZEN MODULES — READ FIRST
> Перед любой работой прочитать **`/app/memory/FROZEN_MODULES.md`**.
> Не предлагать менять, переписывать, "улучшать" модули из списка FROZEN.
> Stripe / Stripe Connect / Marketplace Loop / Trust / Escrow / Disputes /
> Observability / Funnel / Provider Responsiveness / Inspector Analytics /
> Auth V2 — **все ЗАМОРОЖЕНЫ владельцем продукта 2026-05-29**.
> При обращении к их коду — баннер прямо в начале файла.

## Roadmap (по решению владельца продукта)

- ✅ **Wave 1 — Admin/Web Build** (2026-05-29)
- ✅ **Wave 2 — Marketplace Supervision** (2026-05-29): Bid / AutoBid / Boost / Withdrawal / Zone Ops audits
- ✅ **Wave 3 — Provider Operations Center** (2026-05-29): Unified per-provider cards + Topology view + deterministic status (HEALTHY/SLOW/OVERLOADED/DEAD) + freeze/unfreeze
- ✅ **Wave Δ — Web ↔ Mobile bridge** (2026-02-19): `/service-marketplace`, BidModal, NewServiceRequest, MobileAppPage, i18n RU/EN/DE
- 🟡 **Wave Ε — Customer flows (web P0)** — следующая. См. [`docs/roadmap/wave-epsilon-customer-flows.md`](../docs/roadmap/wave-epsilon-customer-flows.md)
- ⬜ **Wave Ζ — Admin oversight (P0)** — параллельно с Ε. См. [`docs/roadmap/wave-zeta-admin-oversight.md`](../docs/roadmap/wave-zeta-admin-oversight.md)
- ⬜ **Wave Η — Trust + Retention**, **Θ — i18n/UX polish**, **Ι — Production Hardening**

🗺️ **Master roadmap:** [`docs/ROADMAP.md`](../docs/ROADMAP.md) · 🩺 **Аудит:** [`docs/audit-status.md`](../docs/audit-status.md)

## Overview
Pre-purchase car inspection marketplace for Germany (Berlin, Hamburg, Munich, Frankfurt, +). Three clients: Expo mobile (customer + inspector), Vite web-app (public site), Vite admin dashboard, all on a single FastAPI backend with MongoDB.

## Operational Chain (Phase 1–4, 2026-05-27)

### Phase 1 — Admin Email Delivery Dashboard UI ✅
- New `admin/src/pages/EmailDeliveryHealth.tsx` rendered at top of `IntegrationsPage`.
- 4 KPI cards (Success Rate, Active Provider, Fallback Events, Last Failure) + provider/purpose tables + recent errors.
- Window selector 24h / 7d / 30d; manual Send Test bar.
- Source of truth: existing `GET /api/admin/integrations/email/delivery-stats`.
- Deliberately NO charts/trends/BI — operational tooling only.

### Phase 2 — seed_inspector.py rebuild-safe ✅
Eager-create (idempotent upsert) every row the inspector workspace depends on:
- `users` (role=inspector, isVerified, city=Berlin)
- `accounts` (kind=inspector, isPrimary=true, displayName)
- `account_capabilities` (inspect, verified)
- `inspector_verifications` (identity + professional, both verified)
- `provider_skills` (vehicle_inspection, expert)
- `provider_availability` (mon–fri 09–18, status=available)
- `provider_locations` (Berlin lat/lng, 25km radius)
- `provider_performance` (baseline)
- All tagged `seedTag = phase2-inspector-rebuild-safe`
- Login: `inspector@autoservice.com` / `Inspector123!`

### Phase 3 — Inspector Journey UI ✅
- Backend `/api/inspector/analytics/me` (router prefix fixed `/inspector` → `/api/inspector`) now returns a 5-metric workflow funnel + deterministic behavioural `patterns[]`:
  - `requestsReceived` (inspector_exposures)
  - `opened` (inspector_exposure_events type=opened)
  - `startedBids` / `submittedBids` (quotes by status)
  - `completedJobs` (inspection_jobs status=done)
  - Existing `totals`, `avgDurationSec`, `avgScore`, `criticalRate`, `warningRate`, etc. preserved (backward-compatible).
- `app/inspector/analytics.tsx` — new Expo screen, entry from `/inspector/jobs` (stats-chart icon).
- Strictly operational view; NO rating, leaderboard, XP, or gamification.

### Phase 5 — delivery_provider correlation (2026-05-27, bonus)
Cheap, no-new-collection attribution wire across two layers:
- `email_verifications` row now carries `lastDeliveryProvider`, `lastDeliveryOk`, `lastDeliveryFallback`, `lastDeliveryAt` (set after each send + each resend).
- `password_resets` row carries the same four fields.
- `GET /api/admin/integrations/email/delivery-stats` returns a new `funnel_correlation: [{funnel, provider, sent, completed, rate}]` block — joins each verification/reset with the provider that handled its code, so the operator can see "SendGrid lowers Outlook verify completion 23%" without Mixpanel/Segment.
- Admin UI: new "Auth funnel completion by provider" section in `EmailDeliveryHealth.tsx`.

### Phase 6 — Inspector analytics real signal
- Ran `seed_inspector_jobs.py` (4 jobs: offered/claimed/inspecting/report_ready).
- Added 8 `inspector_exposure_events` (opened) + 3 draft quotes + 4 submitted quotes tied to seeded inspector.
- `/api/inspector/analytics/me` now returns non-zero funnel for the seed inspector → operator can validate the surface against real-shaped data.


- `backend/test_pdf_photo_grid.py` — 6 assertions on `render_report_pdf`:
  1. PDF wellformedness (%PDF- + %%EOF)
  2. Embedded image count for normal report
  3. Corrupt base64 does not crash (no throws)
  4. Missing media_lookup degrades gracefully
  5. Empty payload still builds skeleton PDF
  6. 96-photo report stays under 10 MB hard limit
- All 6 pass: `🎯 All PDF assertions passed.`

## Architecture (unchanged)
- Backend: FastAPI, 140 routers, ~621 endpoints, motor + pymongo, JWT auth, bcrypt
- Mobile: Expo SDK 54, expo-router 6, React 19, React Native 0.81.5, i18next (RU/EN/DE), zustand 5
- DB: MongoDB `test_database`, ~80 collections seeded
- Email: Resend → SendGrid → Mock auto-fallback (3-failure threshold)
- Reports: ReportLab PDF, photo grid (≤4 per item, 36mm thumbs), 3-language i18n

## Key Endpoints (this sprint)
- `GET /api/admin/integrations/email/delivery-stats?window_hours=N` — operator dashboard data
- `POST /api/admin/integrations/email/send-test` — manual delivery probe
- `GET /api/inspector/analytics/me` — funnel + patterns
- `GET /api/inspector/journey/{job_id}` — per-job journey breakdown

## Test Credentials
See `/app/memory/test_credentials.md`.
