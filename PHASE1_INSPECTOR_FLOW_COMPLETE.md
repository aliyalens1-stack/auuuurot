# 🎯 Phase 1 — 4 трека выполнены

> Дата: 26.05.2026  
> Запрос: 60-точечный чек-лист + UX swipe/bulk + PDF брендинг multilang + Native build инструкция

---

## ✅ Track A — Чек-лист расширен с 41 до 60 пунктов (TÜV-full)

**Файл:** `/app/backend/app/inspections/v2.py` (SECTIONS_TEMPLATE)

| Секция              | Было | Стало | Δ |
| ------------------- | ---- | ----- | --- |
| Exterior            | 8    | **11** | +3: `door_seals`, `license_plates`, `undercarriage` |
| Interior            | 6    | **9**  | +3: `airbags_indicator`, `hvac_function`, `seatbelts` |
| Engine              | 7    | **10** | +3: `air_filter`, `exhaust_smoke`, `engine_mounts` |
| Suspension & Brakes | 6    | **9**  | +3: `parking_brake`, `wheel_bearings`, `abs_esp_warn` |
| Diagnostics         | 4    | **6**  | +2: `emissions_ready`, `key_remote` |
| Test Drive          | 5    | **8**  | +3: `cruise_control`, `parking_sensors`, `ac_under_load` |
| Documents           | 5    | **7**  | +2: `tuv_inspection`, `recall_check` |
| **ИТОГО**           | 41   | **60** | **+19** |

Проверено: `GET /api/inspections/template` → `TOTAL: 60 points`.

---

## ✅ Track B — PDF: брендинг A|SEARCH + RU/EN/DE i18n

**Файл:** `/app/backend/app/inspections/pdf.py` (полный rewrite)  
**API:** `GET /api/inspections/{job_id}/report.pdf?lang=ru|en|de` (новый query-param)

### Брендинг
- Жёлтая accent-полоса (`#FFB020`) сверху каждой страницы
- Wordmark `A|SEARCH` с цветной разделительной чертой (yellow `|`)
- Subtitle: «Pre-purchase car inspection» (i18n)
- Жёлтая accent-линия в footer

### i18n (3 языка)
Словари `I18N` + `ITEM_LABELS_I18N` (все 60 пунктов × 3 языка) для:
- Заголовки, footer, разделы
- Severity labels (Critical/Warning/OK/N/A → Критично/Внимание/OK/N/A → Kritisch/Warnung/OK/N/A)
- Recommendation badges (Можно покупать / Buy / Kauf empfohlen)
- Disclaimer (полный legal-текст на 3 языках)
- Sections (Кузов / Exterior / Karosserie, etc.)
- **Все 60 item labels** (Зазоры и стыки кузова / Body panel alignment & gaps / Karosseriespalten & Abstände, …)

### Проверено
```
GET /report.pdf?lang=ru → 5589 bytes (valid PDF) ✅
GET /report.pdf?lang=en → 5658 bytes (valid PDF) ✅
GET /report.pdf?lang=de → 5773 bytes (valid PDF) ✅
```

---

## ✅ Track C — UI/UX: Bulk «Mark all OK» + Next section

**Файл:** `/app/frontend/app/inspector/inspection/[jobId].tsx`  
**Стили:** `/app/frontend/app/inspector/inspection/_internal/styles.ts`

### Что добавлено
1. **Bulk action bar** (sticky под header секции):
   - Слева: `11 pending · 0/11 done` (counter)
   - Справа: зелёная кнопка **«Mark all OK»** (testID `bulk-mark-all-ok`)
   - Patch'ит все pending items в `ok` одной волной (`Promise.all` × N)
   - Авто-скрывается когда `pending === 0`
2. **Next section CTA** (внизу секции, full-width жёлтая):
   - `Next section →` на промежуточных секциях
   - `Back to overview` (с иконкой list) на последней
   - testID `next-section-cta`
   - Хелпер `goToNextSection(sectionId)` — циклически идёт по `report.sections`

### Хелперы в коде
- `markSectionAllOk(section)` — массовый PATCH в `ok` для всех pending
- `goToNextSection(currentSectionId)` — навигация через `router.setParams({section})`

Проверено: скриншот секции Exterior — `11 pending · 0/11 done` + «Mark all OK» отображаются ✅

---

## 📱 Track D — Native build для камеры (инструкция)

Камера (expo-camera 17) не работает в web preview, нужен native build.

### Через Emergent Platform (рекомендуемый путь)
1. В правом верхнем углу UI Emergent — кнопка **Publish** (или **Save & Build**)
2. Выбираешь платформу: iOS / Android
3. Платформа сама запускает EAS build и присылает APK / TestFlight ссылку
4. Установи на физическое устройство → откроется приложение → камера будет работать нативно

### Что протестировать на устройстве
- Открыть `/inspector/inspection/{jobId}?section=exterior`
- Тапнуть **Photo** на пункте `Body panel alignment & gaps` → должен открыться экран `/inspector/capture/[context]` с камерой и overlay-frame (damage context)
- Снять фото → возврат в секцию → миниатюра + media uploaded
- Также проверить VIN-scan (откроется capture с `context=vin`) и odometer (`context=odometer`)
- OCR endpoint вернёт candidate (если есть Google Vision ключ — оставлено на следующую итерацию)

> **Важно:** Никогда не пытайся протестировать камеру в web preview Expo — там она физически отсутствует. Только Expo Go QR / dev-build / production build.

---

## Тест-данные (актуальные)

| Параметр       | Значение |
| -------------- | -------- |
| Login          | `inspector@test.com` / `Inspector123!` |
| Job (claimed)  | `demo-wb-ij-inspection-claimed` (BMW 320d) |
| Job (in-progress) | `demo-wb-ij-inspection-inspecting` (Audi A4) |
| Job (submitted, готов PDF) | `demo-wb-ij-inspection-done-submitted` |
| PDF URL example | `GET /api/inspections/demo-wb-ij-inspection-done-submitted/report.pdf?lang=ru` |

### Известные нюансы
- При рестарте backend seed может откатить email `inspector@test.com` обратно на `demo+misha@auto-search.local`. **Workaround:** запустить `mongosh --eval "db.users.updateOne({id:'user_inspector_misha'}, {\$set:{email:'inspector@test.com', passwordHash:'\$2b\$12\$TLHYQkwqeGUeSWg7pIP4iOrvhVgUPPvaIpYCeDOjelFbQX01JHlIm'}})"` — или закрепить позже в seed-функции (отдельный mini-trek).

---

## Next Action Items

1. Закрепить inspector-учётку прямо в `seed_inspector.py` чтобы переживала рестарты
2. PDF: добавить **embed photo grid** (тест на submitted-отчёт с реальными фото)
3. OCR — Google Vision API (нужен ключ)
4. Production publish через Emergent для тестирования камеры на устройстве
5. Удалённое логирование `inspector journey` в `customer_cognition` для аналитики прохождения чек-листа

Жду указания для следующего шага.
