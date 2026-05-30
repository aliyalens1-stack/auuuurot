# Provider / Inspector Operational Journey — Substrate Inventory

**Status:** DRY-RUN INVENTORY ONLY.
**Date:** 2026-05-12
**Scope of this document:** Record what currently exists in provider + inspector surfaces. Not prescribe migration. Not extend customer doctrine. Not justify token expansion.

This is the predecessor artifact to any normalization pass. Decisions about what is drift versus what is legitimate operational difference are deferred to a subsequent audit. The honest question this document tries to surface is:

> *What semantics in provider/inspector operations are actually different from customer journey, and which look different but are merely undisciplined?*

---

## 1. Surface boundary (enumerated)

### Web

```
web-app/src/pages/provider/
  ├── BillingPage.tsx
  ├── ProviderCurrentJob.tsx
  ├── ProviderDashboard.tsx
  ├── ProviderDemand.tsx
  ├── ProviderEarnings.tsx
  ├── ProviderEarningsClarity.tsx
  ├── ProviderInbox.tsx
  ├── ProviderOnboarding.tsx
  ├── ProviderProfile.tsx
  └── ProviderWorkbench.tsx

web-app/src/pages/inspector/
  ├── InspectorAvailabilityPage.tsx
  ├── InspectorHomePage.tsx
  ├── InspectorInspectionsPage.tsx
  ├── InspectorJobsPage.tsx
  ├── InspectorPayoutsPage.tsx
  ├── InspectorPerformancePage.tsx
  ├── InspectorProfilePage.tsx
  ├── InspectorSecurityPage.tsx
  ├── InspectorSettingsPage.tsx
  ├── InspectorVerificationPage.tsx
  ├── InspectorWorkspace.tsx              ← shell-like, contract normalizer + JobsRail mount
  ├── JobDetailView.tsx
  └── ReportWorkspace.tsx

web-app/src/components/inspector/
  ├── ActiveJobPanel.tsx       (169 LOC)
  ├── EmptyState.tsx
  ├── InspectorUserMenu.tsx
  ├── JobsRail.tsx             (173 LOC, status density carrier)
  ├── StatusToolbar.tsx        (126 LOC, operational state grammar)
  ├── TimelineRail.tsx         ( 56 LOC, chronology carrier — inspector-side)
  ├── cabinet/CabinetUI.tsx
  └── report/{ChecklistRail, MediaPanel, ReportEditor, ReportToolbar}.tsx

web-app/src/layouts/InspectorCabinetShell.tsx    ← out-of-tree from /pages, shell layer
```

### Mobile

```
frontend/app/provider/
  ├── workbench.tsx
  ├── performance.tsx
  ├── clusters.tsx
  ├── workspace/[requestId].tsx
  ├── chats.tsx
  ├── earnings-clarity.tsx
  ├── availability.tsx
  ├── explain.tsx
  ├── inbox.tsx
  ├── stats.tsx
  ├── chat/[id].tsx
  ├── current-job.tsx
  └── earnings.tsx

frontend/app/inspector/
  ├── verification.tsx
  ├── notifications.tsx
  ├── exposures.tsx
  ├── jobs.tsx
  ├── assignments-live.tsx
  ├── job/[id]/index.tsx
  ├── job/[id]/draft.tsx
  ├── job/[id]/runtime.tsx
  ├── job/[id]/report.tsx
  └── reputation.tsx

frontend/app/provider-boost.tsx
frontend/app/provider-boost-packages.tsx
frontend/app/provider-intelligence.tsx
```

Total: **~60 surfaces** (vs customer journey's 18).

---

## 2. Aggregate drift counts (raw)

| Scope                                       | Inline hex | Tailwind chroma |
|---------------------------------------------|-----------:|----------------:|
| `web-app/src/pages/provider/`               |        165 |              59 |
| `web-app/src/pages/inspector/`              |         10 |              11 |
| `web-app/src/components/inspector/`         |         69 |              42 |
| `frontend/app/provider/`                    |         11 |               0 |
| `frontend/app/inspector/`                   |        261 |               0 |
| **Sum**                                     |    **516** |         **112** |

For comparison, customer journey at close held **0** drift hits across 18 surfaces. Provider/inspector substrate-debt is roughly **6× larger than the entire customer journey** by raw count, but raw count alone is not the right metric — see §4.

---

## 3. Top hex literals by frequency (no judgment, just inventory)

```
83  #FFB020   — amber/brand
41  #A1A1AA   — zinc-400 (subtext)
22  #8A8A8A   — gray (same literal customer mig'd as text-soft)
19  #5A5A5A   — gray-dark
17  #ffffff   — surface white
17  #ef4444   — red error (lowercase)
16  #facc15   — yellow-400
15  #2E2E2E   — dark border
15  #22C55E   — green success (uppercase)
14  #b45309   — amber-800 text
12  #e5e5e5   — gray-soft
12  #71717A   — zinc-500
12  #0a0a0a   — near-black
11  #fde68a   — amber-100 fill
11  #d4d4d8   — zinc-300
11  #94a3b8   — slate-400
11  #7a8294   — slate variant
10  #fafafa   — near-white
10  #64748b   — slate-500
10  #22c55e   — green success (lowercase)
 9  #141414   — near-black
 8  #fecaca   — red-200 soft
 8  #ececec   — gray-light
 8  #e2e8f0   — slate-200
 8  #475569   — slate-600
 8  #0d0d0d   — black-card
 7  #a16207   — amber-700 text-darker
 7  #EF4444   — red error (uppercase)
 7  #B8B8B8   — gray (customer text-soft sibling)
 7  #3b82f6   — sky/blue info
```

Notable patterns:

- `#FFB020` is by far the most frequent — **83 occurrences**, dwarfing the next literal. It serves as brand anchor, primary CTA, warning state, active-tab background, and "operational priority" indicator. The conflation appears intentional in operational context.
- Two parallel amber tiers exist: `#facc15` / `#fde68a` / `#b45309` / `#a16207` (4-step intensity) and `#FFB020` (single literal). The 4-step ladder is consistent with web/tailwind amber, the 1-step is custom-brand. They co-exist in different files.
- Three parallel gray ladders co-exist: `#8A8A8A` / `#B8B8B8` family (customer-era), `#A1A1AA` / `#71717A` / `#d4d4d8` family (zinc), `#94a3b8` / `#64748b` / `#475569` / `#7a8294` (slate). Same neutral role, three vocabularies.
- Hex `#0a0a0a` / `#0d0d0d` / `#141414` / `#2E2E2E` — explicit dark-theme surface utterances. **These imply a parallel theme system to ThemeContext** (which uses different literals per palette). See §5.

---

## 4. Drift classification — by signal nature, not by hex value

The honest reading of provider/inspector substrate is that **most "drift" is not the same kind of drift customer journey had**. Customer journey was almost entirely undisciplined chroma in a surface that should have had none. Provider/inspector surfaces carry legitimate operational signal that customer journey simply does not have, plus also some undisciplined chroma.

The classes below are descriptive, not prescriptive.

### 4.1. Operational state grammar (~14 states)

Verbs encountered as state values in code, across files:

| State          | Files referencing |
|----------------|------------------:|
| `completed`    |                11 |
| `rejected`     |                 4 |
| `on_route`     |                 4 |
| `arrived`      |                 4 |
| `in_progress`  |                 4 |
| `claimed`      |                 3 |
| `approved`     |                 3 |
| `cancelled`    |                 3 |
| `draft`        |                 3 |
| `awaiting`     |                 2 |
| `overdue`      |                 2 |
| `fresh`        |                 2 |
| `submitted`    |                 2 |
| `disputed`     |                 1 |

Customer journey carries at most ~5 distinct states (`open / in_progress / completed / done / cancelled`). Provider/inspector operate on roughly **3× that vocabulary**. The state-color maps observed in code (e.g. mobile inspector `jobs.tsx` STATUS_COLORS, web inspector `JobsRail.tsx` STATUS_DOT) carry chroma for each state.

**Open question (not answered here):** does an operator scanning a 50-row inbox need each state to occupy a distinct chroma cell, or is a 4-tier ladder (`neutral / progress / success / danger`) + icon shape + label text sufficient? Customer doctrine assumes the latter. Provider density may break that assumption. Inventory does not decide.

### 4.2. Severity / defect-grading domain

Vocabulary present:

| Term          | Files |
|---------------|------:|
| `info`        |    10 |
| `severity`    |     6 |
| `critical`    |     4 |
| `risk`        |     1 |
| `major`       |     1 |

This is **content-domain semantic**, not surface decoration. An inspector annotating a defect as `critical` is recording a fact about the vehicle, not styling the surface. The hex/Tailwind colors carrying this distinction (red-600, amber-700, sky-blue info, neutral) are not interchangeable with state-grammar colors — they encode a different axis.

Customer doctrine explicitly forbids severity chips on continuity stages because stage ≠ approval. The provider/inspector case is different: severity ≠ stage, severity = **defect attribute**. It may be a legitimate substrate tier; it may overlap with existing `--danger` / `--warning` semantics; the inventory does not decide.

### 4.3. SLA / pacing telemetry

Pacing vocabulary present:

| Term       | Files |
|------------|------:|
| `left`     |    13 |
| `overdue`  |     2 |
| `since`    |     2 |
| `remaining`|     1 |

Customer doctrine **explicitly forbids** this lexicon (§3 of `CUSTOMER_JOURNEY_SUBSTRATE_CONTRACT.md`: *"no relative phrases would imply pacing the customer is not meant to track"*).

Provider/inspector operate **on** pacing. An inspector who cannot see "12 min left" cannot meet the SLA. The forbidden grammar in customer journey may be required grammar here. The chroma carrying SLA pressure (amber-darkening as deadline approaches, red on overdue) is a separate substrate axis from state grammar and from severity grading.

### 4.4. Brand–warning conflation as operational anchor

`#FFB020` (83 occurrences) is used simultaneously as:
- brand identity (logo accent, CTA button background)
- on_route / arrived / inspecting state (mobile inspector STATUS_COLORS)
- active tab background
- loading spinner tint
- refresh control tint
- "primary action" text on cards

In customer journey, the same literal was migrated to `var(--primary)` for actionable navigation and `var(--warning)` for warning state — separate tiers. In provider/inspector context the conflation appears intentional: the operator reads `#FFB020` as **"operationally salient"**, with state-meaning differentiated by surrounding label + icon + position rather than by chroma.

This may be a substrate decision that customer doctrine cannot model. It may also be undisciplined collapse of three distinct semantics into one anchor. Inventory does not decide.

### 4.5. Density-justified neutral ladder

Three co-existing gray families:

- `#8A8A8A` / `#B8B8B8` (customer-era, 2 tones)
- `#A1A1AA` / `#71717A` / `#d4d4d8` / `#e5e5e5` / `#fafafa` (zinc, 5 tones)
- `#94a3b8` / `#64748b` / `#475569` / `#e2e8f0` / `#7a8294` (slate, 5 tones)

12 distinct neutral hex literals span the surfaces. Customer journey resolves all neutrals through 4 web tiers (`text / text-2 / text-3 / text-soft`) + 1 mobile (`subtextLight`).

Provider tables, inboxes, and stat-grids do carry more text rows per viewport than customer cards. Whether that justifies 5-tier vs 4-tier neutral, and whether zinc vs slate is a coherent choice, is not decided by inventory.

### 4.6. Parallel dark-theme substrate (mobile inspector)

Mobile inspector `jobs.tsx` (sample-verified) declares an in-file dark palette:

```
backgroundColor: '#0d0d0d'   ← card surface
backgroundColor: '#1a1a1a'   ← icon container
borderColor:     '#2E2E2E'   ← hairline
color:           '#A1A1AA'   ← subtext
color:           '#FFB020'   ← brand / state / CTA
color:           '#EF4444'   ← error
```

This palette is **not** sourced from `frontend/src/theme/tokens.ts` and **not** from `frontend/src/context/ThemeContext.tsx`. It is a **third color system**, hardcoded per-file, parallel to the two already documented in the project.

The literal `261` mobile-inspector hex count (largest in the inventory) is dominated by this pattern: card / border / surface utterances of the dark palette, not decorative chroma drift.

This is qualitatively different from "subtext drift" in customer pages. It is a separate substrate decision (operational surfaces run dark) that was made without flowing through the existing theme infrastructure.

### 4.7. Geo / zone / map chroma (not yet inventoried)

Provider surfaces include `ProviderDemand` (zone pressure), `clusters.tsx` (mobile), `assignments-live.tsx` (mobile inspector). Map polygons / zone tiles / heat layers may carry chroma that encodes density, pressure, or pricing — distinct from any tier above. Not scanned at depth in this inventory.

### 4.8. Financial / accounting chroma (not yet inventoried)

`BillingPage / ProviderEarnings / ProviderEarningsClarity / InspectorPayoutsPage / earnings-clarity.tsx` may carry positive-delta / negative-delta / pending / disputed / cleared distinctions that need their own substrate axis. Not scanned at depth in this inventory.

### 4.9. Mechanical inline-hex debt (the only class that mirrors customer)

A subset of provider/inspector drift is genuinely the same class as customer: `style={{ color: '#8A8A8A' }}` subtext utterances, `text-red-400` error messages. These are drift in the customer sense — undisciplined chroma in a surface that would behave better through tokens. Estimated proportion of total drift in this class: **~20–30%**, not the majority.

---

## 5. Theme system snapshot

Three color sources currently active in the codebase:

1. **`web-app/src/index.css` — CSS custom properties** (`--text`, `--primary`, `--success`, etc.). Customer journey contract is anchored here. Light-theme only.
2. **`frontend/src/theme/tokens.ts` + `frontend/src/context/ThemeContext.tsx` — RN palette** (lightPalette + darkPalette, `colors.brand / .success / .error / .textLight / .subtextLight`, etc.). Customer mobile surfaces anchor here.
3. **Hardcoded per-file dark palette in mobile inspector** (`#0d0d0d / #1a1a1a / #2E2E2E / #FFB020 / #A1A1AA / #EF4444`). Not sourced from (1) or (2). Single observed location pattern.

Provider mobile (11 hex literals total) appears to use ThemeContext for the most part — that surface is closer to alignment than mobile inspector.

Web provider/inspector (244 hex + 112 Tailwind chroma combined) mixes `var(--*)` references with raw hex and raw Tailwind chroma in patterns that do not clearly belong to (1). Specifically:

- `JobsRail.tsx` line 51: `style={{ background: 'rgba(255,176,32,0.14)', color: '#b45309' }}` — `#FFB020` at alpha + amber-800 text. This is a 2-tier chip pattern customer journey does not have.
- `JobsRail.tsx` line 40: `style={{ background: '#f4f4f5' }}` — skeleton surface; should be `var(--surface-soft)` or similar.

---

## 6. Glow / gradient / motion inventory

Negligible:

- Gradients: 1 occurrence across the entire scope.
- `animate-pulse`: 1 occurrence (skeleton loader in `JobsRail.tsx`, line 40 — legitimate loading affordance, not customer-style decorative pulse).
- Tinted custom `shadow-[...]`: none observed in this scan (the customer journey's PackagesPage glow is a customer-side anomaly, not a provider-side pattern).

Forbidden-grammar drift, in the customer sense, is **not the problem** in provider/inspector surfaces. The problem is **disorganized substrate at the chroma/state-grammar level**, not visual ornament.

---

## 7. Questions surfaced (not answered)

These are the decisions that future passes must resolve before any token introduction. Inventory records them; it does not decide them.

1. **Density**: does provider operational density (50-row inboxes, dense stat grids, multi-pane workspaces) require a denser neutral ladder than the customer journey's 4-tier, or is the same ladder sufficient with iconography + spacing carrying the difference?
2. **State grammar**: do ~14 distinct operational states require ~14 distinct chroma cells, or do they collapse into a 4–5 tier ladder (neutral / progress / attention / success / danger) with state identity carried by label + icon?
3. **Severity domain**: is defect severity (info / minor / major / critical) a substrate concern, or a content concern that should render through icon shape + label rather than chroma?
4. **SLA pressure**: customer doctrine forbids pacing telemetry; provider operations require it. What is the substrate shape of "12 min left" / "overdue" / "fresh"? Is it a new tier, a chroma shift on `--warning`, or a non-substrate concern (typography + animation)?
5. **Operational anchor `#FFB020`**: is brand–warning–state-active conflation legitimate (`#FFB020` = "salience", differentiated by context) or undisciplined (three semantics collapsed into one literal)?
6. **Dark-theme surfaces**: is operational dark theme a deliberate substrate decision (operators run in dark for hours)? If so, why is it hardcoded per-file rather than flowing through `darkPalette` in ThemeContext?
7. **Three neutral families** (`#8A8A8A` family / zinc / slate): is this 3-way drift, or do provider/inspector surfaces legitimately use a different neutral character than customer's `--text-soft`?
8. **Web provider/inspector vs mobile provider/inspector parity**: customer journey reached parity (web + mobile substrate the same). Provider/inspector currently have qualitatively different substrates between web and mobile. Should they converge?

---

## 8. Inventory non-conclusions

This document **does not** assert:

- That any item above is drift.
- That customer doctrine should be ported.
- That tokens should be introduced.
- That a normalization pass should follow.
- That dark theme is wrong.
- That `#FFB020` conflation is wrong.
- That state-grammar density is wrong.
- That severity domain belongs in substrate.
- That web/mobile provider should converge.

This document **does** assert:

- The substrate of provider/inspector surfaces is structurally different from customer journey's substrate.
- Customer doctrine cannot be mechanically applied without first answering the questions in §7.
- The next audit step is not migration. It is the answer to one or more of §7's questions, sourced from operational use, not from substrate aesthetics.

---

## 9. Suggested next move

Hold this inventory.

Run no normalization pass on provider/inspector until at least one of the following:

- Real operational use produces a definite ambiguity in §7 (e.g. operators report that state-color grammar genuinely fails them, OR that they read it fine and the inventory's density assumption was unfounded).
- A specific surface needs to ship a change for an unrelated reason, and that change forces a substrate decision (e.g. new state added, new severity tier requested by inspectors, deadline-pressure UI requested by product).
- The customer journey observation window closes (2026-05-26 or sooner trigger) and confirms the substrate discipline is operating well, providing baseline confidence to expand into operational journeys.

Inventory is sufficient. Migration is premature.
