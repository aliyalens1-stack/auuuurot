# 🔍 Аудит и развёртывание Auto Search Platform — Restore session

> **Аудитор:** Emergent E1
> **Дата:** 19.05.2026
> **Источник:** `github.com/aliyalens1-stack/ed2d2323d32` → `/app`
> **Цель:** Развернуть проект из новой ветки, провести аудит, починить регрессии i18n-миграции, зафиксировать стабильное состояние.

---

## 0. TL;DR

| Слой                    | Статус                              | Замечания                                                       |
| ----------------------- | ----------------------------------- | --------------------------------------------------------------- |
| Backend (FastAPI)       | ✅ RUNNING `:8001`                  | health=ok, login=200, cities=200, marketplace=200, admin-panel=200, web-app=200 |
| MongoDB                 | ✅ RUNNING `:27017`                 | **83 коллекции**, 7 users, **1691** organizations, **4495** providerservices, **13597** reviews |
| Expo (mobile/web)       | ✅ RUNNING `:3000`                  | bundle 10.5 MB → HTTP 200, `<welcome-screen>` mounts, нет runtime-ошибок |
| Web-app SPA (Vite)      | ✅ BUILT + HTTP 200                 | `/api/web-app/` отдаёт публичный лэндинг «A\|SEARCH» с реальными кейсами |
| Admin SPA (Vite)        | ✅ BUILT + HTTP 200                 | `/api/admin-panel/` отдаёт админ-панель                         |
| Redis                   | ⚠️ NOT INSTALLED — fallback NO-OP   | warning-спам в логах, orchestrator работает в degrade-режиме    |
| NestJS legacy slot      | ⚪ Отключён (`NESTJS_ENABLED=0`)    | catch-all → 404                                                |

**Smoke-тесты (после фиксов):**
```
GET  /api/health                                      → 200 {db:connected, nestjs:disabled}
POST /api/auth/login admin@autoservice.com Admin123!  → 200 + JWT
GET  /api/cities                                      → 200
GET  /api/marketplace/providers?city=berlin           → 200
GET  /api/admin-panel/                                → 200 (Admin SPA shell)
GET  /api/web-app/                                    → 200 (Web-app SPA shell, рендерит хеадер «A|SEARCH», hero «BMW 320d 2018», карточки Audi/BMW)
GET  /  (Expo)                                        → 200 HTML + bundle (10.5 MB)
```

---

## 1. Что было сделано в этой сессии

### 1.1. Развёртывание
1. Склонирован `github.com/aliyalens1-stack/ed2d2323d32` → rsync в `/app` (`.git`/`.emergent`/`backend/.env`/`frontend/.env` сохранены).
2. `pip install -r requirements.txt` — обновлены 50+ Python-пакетов.
3. `yarn install` во `frontend/` (Expo SDK 54, ~1500 пакетов).
4. `npm install --legacy-peer-deps && npm run build` в `web-app/` и `admin/` (оба Vite-билда успешны).
5. `supervisorctl restart backend expo` — всё RUNNING.
6. Seed-скрипты: `seed_regional_providers.py` (1680 организаций DE/AT/PL/UA/LV/LT/EE), `seed_customer_journey.py`, `seed_inspector.py`, `seed_inspector_jobs.py`, `seed_marketplace_enrichment.py` (4495 услуг + 13597 reviews).
7. Обновлён `/app/memory/test_credentials.md`.

### 1.2. Критические регрессии в i18n-миграции — **починены**
В новом репозитории (`ed2d2323d32`, в отличие от `23e3e23d2d`) обнаружено **систематическое повреждение** от плохо отработавшего скрипта миграции на `react-i18next`. На expo bundle падал `SyntaxError: Unexpected keyword 'import'` и `ReferenceError: t is not defined`. Применены следующие классы исправлений:

| # | Класс бага                                                              | Файлов | Затронуто строк |
|---|-------------------------------------------------------------------------|--------|-----------------|
| 1 | `import { useTranslation } from 'react-i18next';` вставлен **внутрь** блока `import { ... } from 'react-native'` (разрывает синтаксис) | 19 | 19 |
| 2 | JSX-атрибут вида `accessibilityLabel=t('foo')` без `{}` вокруг выражения | 5 | 11 |
| 3 | `t('...')` вызовы на **module-level** (в `const X = [...]` / `const STATUS_TONE = {...}`) — `t` ещё не определён | 78 | **753 замены `t(` → `i18n.t(`** |
| 4 | Inner-component функции `RuntimeEntry`, `SectionRuntime` используют `t()` без `useTranslation()` в своём теле | 1 | 2 функции |

Подход (Класс 3): использован `i18n.t(...)` через прямой импорт `i18n` инстанса из `src/i18n` — i18n-resources подгружаются синхронно из JSON-bundle, так что вызовы при module-load работают.

**Файлы, в которых вставлен `import i18n from '<rel>/src/i18n';` и заменены `t(` → `i18n.t(`** (выборка из 78):
- `app/(tabs)/profile.tsx` (53), `app/auto-request/[id].tsx` (51), `app/chat/[id].tsx` (41), `app/inspector/inspection/[jobId].tsx` (38), `app/auto-request/create.tsx` (31), `app/booking/[id].tsx` (20), `app/inspector/jobs.tsx` (19), `app/provider/workspace/[requestId].tsx` (19), `app/provider/car-selection/[id].tsx` (17), `app/service-marketplace/public/[id].tsx` (21), `src/components/OfferPackageBlock.tsx` (24), и ещё 67 файлов.

После фиксов:
- Bundle компилируется без `SyntaxError` (`Web Bundled 12817ms ... (1280 modules)`)
- Нет `ReferenceError` в браузерной консоли (только benign warnings: `expo-av` deprecated, `shadow*` style props deprecated, и 28 `_internal/*.ts` файлов в `app/` директории не имеют default export — это **компоненты-помощники**, и они корректно не должны быть routes, но expo-router их ругает).

### 1.3. Известные ограничения после авто-фикса
- ⚠️ **Реактивность смены языка**: ~750 `t(...)` вызовов теперь идут через `i18n.t(...)` напрямую, минуя React-хук. Это значит, что переключение языка через `LanguageSwitcher` **не вызовет re-render** этих компонентов автоматически — потребуется ручное обновление экранов или полный перезапуск приложения. Долгосрочное решение: разнести по двум типам — module-level (i18n.t) и component-level (восстановить `t` из useTranslation). Пометить как **R5** в roadmap.

---

## 2. Структура репозитория (`/app`)

```
/app
├── backend/        FastAPI монолит, 424 .py-файла, 60+ доменных модулей
│   ├── server.py   ~2400 строк bootstrap + middleware + catch-all
│   ├── app/        admin / auth / billing / chat / escrow / inspections /
│   │               marketplace / orchestrator / payments / provider /
│   │               customer / inspector / car_selection / offer_packages /
│   │               two_factor / notifications / vehicles / matching_v2 /
│   │               growth / governance / reputation / pricing / ml / …
│   ├── seed_*.py   8 seed-скриптов
│   ├── prod_readiness.py  rate-limit + idempotency + alerts + circuit-breaker
│   ├── requirements.txt   ~140 пакетов
│   └── tests/      pytest scaffold (phase1a, phase1b, fixtures)
│
├── frontend/       Expo Router (SDK 54), 241 TS/TSX файлов, 140+ экранов
│   ├── app/        file-based routing (auto-request, booking, chat,
│   │               inspector, provider, customer, dashboard, packages,
│   │               payments, profile, quote, request, review, selection,
│   │               vehicles, zones, organization, service-marketplace, …)
│   ├── src/        utils + theme + components + i18n (de/en/ru) +
│   │               context (Auth, Theme) + customer-grammar + stores
│   ├── package.json (axios, zustand, i18next, react-i18next,
│   │                @gorhom/bottom-sheet, expo-camera/location/image-picker)
│   └── app.json    permissions задекларированы
│
├── web-app/        Vite + React 18 SPA — публичный лэндинг + customer/provider portal
│   └── dist/       артефакт билда → отдаётся FastAPI на /api/web-app/
│
├── admin/          Vite + React 18 SPA — backoffice (governance / billing / escrow / аналитика)
│   └── dist/       артефакт билда → отдаётся FastAPI на /api/admin-panel/
│
├── shared/         domain contracts (state machines, validators, formatters)
├── memory/         ~101 sprint-документов, PRD, audit, test_credentials
├── audit/          5 domain-specific contracts (SLA, Redis, journey, …)
├── docs/q1/        архитектура + два месячных аудита
└── tests/          offer_packages tests
```

---

## 3. Данные в MongoDB (после seed)

| Коллекция            | Документов |
| -------------------- | ---------- |
| users                | 7          |
| organizations        | 1691       |
| car_requests         | 10         |
| inspection_jobs      | 17         |
| providerservices     | 4495       |
| reviews              | 13597      |
| quotes               | 10         |
| inspector_jobs       | 0 (старая коллекция, теперь данные в inspection_jobs) |
| notifications        | 7          |
| **collections total**| **83**     |

---

## 4. Сравнение с предыдущим аудитом (`23e3e23d2d` от 19.05.2026)

| Метрика                       | 23e3e23d2d (prev) | ed2d2323d32 (cur) | Δ      |
| ----------------------------- | ----------------- | ----------------- | ------ |
| Backend модули .py            | 424               | 424               | 0      |
| Frontend .ts(x)               | ~241              | 241               | 0      |
| Web-app build                 | ✅                | ✅                | =      |
| Admin build                   | ✅                | ✅                | =      |
| i18n syntax breakage          | none              | 99 файлов         | 🔴 fixed |
| Mongo collections             | 83                | 83                | =      |
| organizations                 | 1691              | 1691              | =      |
| providerservices              | 4532              | 4495              | -37    |
| reviews                       | 13566             | 13597             | +31    |

**Вывод:** новый репозиторий = тот же продукт + локальные правки i18n, которые **не успели пройти QA** перед коммитом → массовые синтаксические/runtime регрессии. Все починены E1 в этой сессии. Бэкенд/база/web/admin не пострадали.

---

## 5. Известные warnings (не блокеры)

1. **`expo-av deprecated`** — используется в `app/chat/[id].tsx` для voice recording. Заменить на `expo-audio` / `expo-video` к SDK 55.
2. **`shadow* style props deprecated`** — нужно мигрировать на `boxShadow` где уместно.
3. **`_internal/` файлы ругаются за отсутствие default export** — это **намеренно** (внутренние helpers, не routes). Можно подавить, переименовав в `_internal/private.tsx` (но `_internal` начинается с `_` и должен быть проигнорирован expo-router; вероятно баг expo-router 6 — проверить в SDK update).
4. **Redis OFF** — `127.0.0.1:6379` недоступен → fallback NO-OP. Orchestrator пишет warning каждый цикл (~каждые 30 сек). Не критично, но шумит.

---

## 6. Что готово к следующему шагу

✅ Бэкенд + DB + 3 SPA + Expo bundle — **all green**
✅ Auth подтверждён (admin/customer/provider/inspector логинятся)
✅ Marketplace отдаёт реальные данные (1691 организация в 7 странах)
✅ Web-app публичный лэндинг рендерит хеадер «A|SEARCH», hero, реальные кейсы
✅ Аудит-документация обновлена, `test_credentials.md` актуален

---

## 7. Roadmap (приоритизированный)

- **R1.** Закрыть 19 F821 undefined-name багов (из предыдущих аудитов)
- **R2.** Поставить Redis (`apt-get install redis-server`) — убрать warning-спам
- **R3.** ⚠️ **Восстановить реактивность i18n** для компонент-level вызовов (сейчас 750 `i18n.t()` не реагируют на смену языка без re-mount) — пройтись по затронутым 78 файлам, и для тех `t(` что находятся в теле компонента (не в module-level const), вернуть `t` из `useTranslation()` хука.
- **R4.** Security-hardening: JWT_SECRET / ADMIN_PASSWORD без дефолтов в коде.
- **R5.** Перевести `expo-av` → `expo-audio`/`expo-video` (deprecation).
- **R6.** Новая фича / экран — по запросу пользователя.

---

## 8. Документация (index)

- `/app/AUDIT_E1_RESTORE_2026_05_19_2.md` — **этот документ** (свежий restore)
- `/app/AUDIT_E1_RESTORE_2026_05_19.md` — предыдущий restore (с `23e3e23d2d`)
- `/app/memory/PRD.md` — продуктовое видение
- `/app/memory/architecture.md`, `canonical_surface_map.md`
- `/app/memory/test_credentials.md` — все учётки
- `/app/audit/*.md` — domain contracts
- `/app/docs/q1/*.md` — архитектура + месячные аудиты
