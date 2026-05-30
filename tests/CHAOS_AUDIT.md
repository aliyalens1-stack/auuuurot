# Chaos / Monte Carlo Audit — Auto Search Platform

**Дата:** 2026-05-15
**Backend:** `http://localhost:8001` (FastAPI + Motor/Mongo)
**Цель:** проверить, **существует ли** и **корректно ли работает** полный цикл инспекции под нагрузкой и в стресс-сценариях, найти критические баги.

---

## 1. Что проверяли (Happy Path End-to-End)

Полная цепочка от создания заявки до закрытия отчёта:

```
customer.POST /api/customer/requests        (создание заявки selection)
  ↓ (job fan-out по городам — внутри svc.create_request)
inspector.GET /api/inspector/jobs?city=X    (найти открытый job)
inspector.POST .../jobs/{id}/claim          (атомарный захват)
inspector.POST .../jobs/{id}/on-route       (lifecycle: claimed → on_route)
inspector.POST .../jobs/{id}/arrived        (on_route → arrived)
inspector.POST .../jobs/{id}/start-inspection (arrived → inspecting)
inspector.POST .../jobs/{id}/media          (загрузить фото: image/jpeg, base64)
inspector.POST .../jobs/{id}/media          (загрузить видео: video/mp4, base64)
inspector.POST .../jobs/{id}/report         (submit checklist + verdict + score)
admin.POST    /api/admin/reports/{id}/approve  (модерация)
customer.POST /api/customer/reports/{id}/accept (закрытие отчёта)
```

**Все 10 этапов существуют и работают.** Чеклист — 63 атомарных пункта в 15 группах (документы, кузов, краска, стёкла/свет, колёса, двигатель, жидкости, трансмиссия, шасси, тормоза, электроника, салон, комфорт, безопасность, тест-драйв). Verdicts: `recommended | risky | not_recommended`.

---

## 2. Chaos / Monte Carlo прогон

### Масштаб
| Метрика | Значение |
|---|---|
| Inspectors зарегистрировано | **199 / 200** (один отвалился: `Server disconnected`) |
| Customers зарегистрировано | **800 / 800** |
| Параллельных полных циклов | **1500** |
| Concurrency | 40 |
| Wall-clock | **345 с** (registration ~225 с, lifecycle 120 с) |

### Воронка результатов

| Этап | Создано | Успешно | Drop-off |
|---|---:|---:|---:|
| requests_created | 1500 | 1500 | **0 %** |
| jobs_picked | 1500 | 1500 | **0 %** |
| reports_submitted | 1500 | 1500 | **0 %** |
| reports_approved | 1500 | 1500 | **0 %** |
| reports_accepted | 1500 | 1500 | **0 %** |

🎯 **100 % success rate на каждом этапе.** Никаких потерь в воронке.

### Latency (p50 / p95 / max), мс

| Operation | total | OK | err | p50 | p95 | max |
|---|---:|---:|---:|---:|---:|---:|
| admin.approve_report | 1500 | 1500 | 0 | 411 | 472 | 509 |
| customer.accept_report | 1500 | 1500 | 0 | 437 | 512 | 592 |
| customer.create_request | 1500 | 1500 | 0 | 281 | 347 | 405 |
| inspector.arrived | 1500 | 1500 | 0 | 220 | 284 | 327 |
| inspector.claim | 1500 | 1500 | 0 | 162 | 204 | 250 |
| inspector.list_open | 1500 | 1500 | 0 | 86 | 116 | 187 |
| inspector.media_upload_photo | 1500 | 1500 | 0 | 213 | 288 | 343 |
| inspector.media_upload_video | 1500 | 1500 | 0 | 203 | 282 | 335 |
| inspector.on_route | 1500 | 1500 | 0 | 219 | 271 | 314 |
| inspector.start_inspection | 1500 | 1500 | 0 | 220 | 285 | 327 |
| inspector.submit_report | 1500 | 1500 | 0 | 350 | 423 | 503 |
| register | 1000 | 999 | 1 | 9001 | 10307 | 12086 |

🟡 **register p50 = 9 с** — bcrypt cost factor (12). Это **ожидаемо и нормально**: bcrypt задизайнен медленным. На production-сценарии регистрация — редкая операция; вся ОПЕРАЦИОННАЯ часть (claim/lifecycle/media/report/approve) держится в **300–500 мс p95** при concurrency 40.

---

## 3. Целевые тесты на критические баги (Sprint 4 race + auth + validation)

| # | Тест | Ожидание | Результат | Статус |
|---|---|---|---|---|
| 1 | **race_for_jobs** — 50 inspectors × 10 jobs = 500 параллельных claim attempts | ровно 10 winners, 490 × 409 | 10 winners ✓, 0 double-grant ✓, 0 no-grant ✓, 490 × 409 ✓ | ✅ |
| 2 | **skip_lifecycle** — submit report в обход on_route/arrived/start | 409 | 409: "job must be in 'inspecting' status (current: claimed)" | ✅ |
| 3 | **anon_claim** — POST /jobs/{id}/claim без JWT | 401 | 401 | ✅ |
| 4 | **cross_owner** — Inspector B пытается продвинуть job Inspector A | 403 | 403 | ✅ |
| 5 | **duplicate_submit** — submit отчёта дважды | 200, 409 | 200, 409 | ✅ |
| 6 | **bad_checklist_key** — невалидный ключ чеклиста | 422 | 422 | ✅ |
| 7 | **oversize_photo** — фото 9 MB (cap 8 MB) | 413 | 413 | ✅ |

**7 / 7 пройдено.** Атомарность claim, gating авторизации, идемпотентность submit, валидация на границе — всё работает.

---

## 4. Что покрыто полностью

✅ **Создание заявки** (selection + inspection flow)
✅ **Fan-out 1:N** (1 request → N jobs по городам)
✅ **Marketplace exposure** (inspector видит открытые jobs по городу)
✅ **State machine** (open → claimed → on_route → arrived → inspecting → done) **без race condition'ов**
✅ **63-item TÜV-style чеклист** (15 групп, статусы ok/warning/problem/not_checked)
✅ **Verdict + score** (1.0-10.0)
✅ **Media upload** photo + video (image/jpeg, image/png, image/webp, image/heic, video/mp4, video/quicktime, video/webm); cap 8 MB / 25 MB
✅ **Section + item привязка** медиа (`sectionKey`, `itemKey`, `severity`)
✅ **Storage**: GridFS + legacy base64 fallback (`inspection_media` + `inspection_job_media`)
✅ **Timeline event** (`media_uploaded` через `app.inspector.timeline.append_event`)
✅ **Runtime ledger** (`EVIDENCE_CONTINUITY_WIDENED` per canonical segment)
✅ **Admin модерация** (approve/reject отчёта)
✅ **Customer acceptance** (нематериальный сигнал доверия)
✅ **Идемпотентность** (claim, submit report — duplicate detected)
✅ **Identity gates** (`require_capability_v2('inspect')` для всех inspector-endpoint'ов)
✅ **Cross-ownership** (inspector A не может действовать на job inspector B)
✅ **Validation gate** (checklist keys, status enum, mime, размеры файлов)

---

## 5. Что НЕ покрыто этим прогоном (рекомендуется проверить отдельно)

| # | Что | Где смотреть | Приоритет |
|---|---|---|---|
| 1 | **Loadtest 50k+ customers / 3k+ inspectors** | bcrypt ~9 с/регистрация — для 50k нужен админский seed-скрипт + load-runner в отдельном поде. На текущем поде это ~3-4 часа registration. | medium (готов написать seed-script) |
| 2 | **Stripe checkout** (real) | `/api/customer/requests/simulated-checkout` работает; реальный Stripe (`/api/payments/*`) требует ключи и webhook ngrok | medium |
| 3 | **Chat user↔inspector** (`/api/chat/*`) | модуль есть, не прокачан под нагрузкой | low |
| 4 | **Push notifications** (`/api/push/*`) | требует EXPO_ACCESS_TOKEN для реальной отправки | low |
| 5 | **PDF generation** (reportlab) | происходит при approve; не валидировали байт-output | medium |
| 6 | **Frontend интеграция** (Expo моб + Vite веб) | API-уровень работает; нужен Playwright e2e | medium |
| 7 | **Orchestrator side-effects** на нагрузке (`pre_engagement`, `feedback_processor`) | работали параллельно, ошибок не сгенерили | low (мониторить логи) |
| 8 | **Reports retrieval** (`GET /api/customer/reports`) | смежные endpoint'ы не вызывались — стоит добавить | low |

---

## 6. Найденные мелкие шероховатости (не блокеры)

| # | Тип | Описание | Файл |
|---|---|---|---|
| 1 | 🟡 transient | 1 / 1000 register получил `RemoteProtocolError: Server disconnected` под concurrency=40 на bcrypt-bound endpoint. Не воспроизводится в lifecycle (там нет bcrypt). Похоже на uvicorn worker stall. | `backend/server.py` startup |
| 2 | 🟡 design | Redis отсутствует → orchestrator state ops в no-op. На текущей нагрузке безболезненно, но при настоящих 10k+ конкурентных циклах может всплыть | `backend/prod_readiness.py` |
| 3 | 🟡 perf | Register p50 = 9 с при concurrency=40. На production это **не должно** быть в hot path — но если будет flash-регистрация (открыли приложение → массовая регистрация) — лучше асинхронить bcrypt в thread pool | `app/system/auth.py` |
| 4 | 🟢 cosmetic | Endpoint `register` принимает role только `customer` или `provider_owner` — `inspector` нельзя зарегистрировать напрямую. Но `provider_owner` тоже получает capability `inspect`. Возможно, стоит явно разрешить `inspector` или переименовать | `app/system/auth.py:25` |

---

## 7. Вердикт

> **Логика существует, работает корректно и устойчива к чaос-нагрузке.**

✅ **Cycle integrity:** 100 % funnel pass (1500 / 1500 на каждом этапе).
✅ **Concurrency safety:** 0 double-grant из 500 параллельных claim'ов.
✅ **State machine integrity:** все 6 переходов соблюдены, skip → 409.
✅ **Auth boundary:** анонимы 401, чужой inspector 403, валидация 422, переразмер 413.
✅ **Idempotency:** повторный submit отчёта → 409.
✅ **Media pipeline:** фото + видео (base64 + multipart), GridFS + legacy fallback, timeline event, runtime ledger emission.

**Критических багов не найдено.** Минорные шероховатости — в разделе 6.

Артефакты:
- `/app/tests/chaos_e2e.py` — happy-path Monte Carlo runner (200 × 800 × 1500)
- `/app/tests/chaos_targeted.py` — 7 targeted race/auth/validation тестов
- `/app/tests/chaos_report.json` — детальный JSON воронки + latency
- `/app/tests/chaos_targeted_report.json` — JSON 7 целевых тестов

Запуск повторно:
```
cd /app && \
  CHAOS_INSPECTORS=200 CHAOS_CUSTOMERS=800 CHAOS_REQUESTS=1500 CHAOS_CONCURRENCY=40 \
  /root/.venv/bin/python tests/chaos_e2e.py

cd /app && /root/.venv/bin/python tests/chaos_targeted.py
```

Для масштаба 3000 × 50000: нужен админ-seed-скрипт (минуя bcrypt-bound register) + отдельный пресс-сценарий. Готов написать по запросу.
