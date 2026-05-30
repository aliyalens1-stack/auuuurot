# Customer Journey — Substrate Contract

**Status:** FROZEN — observation window open.
**Date:** 2026-05-12
**Authority:** Verified by 4 successive normalization passes (ClientDeliverable → ClientVersions → ClientCabinet → Customer-journey palette-normalization). All assertions below are repo-grep-falsifiable.

This document is **not** a design intent. It records substrate state that is currently true in the codebase, the substrate decisions explicitly **not** taken, and the boundaries under which future drift will be classified.

---

## 1. Scope boundary

In scope:
- `web-app/src/pages/customer/*.tsx`
- `web-app/src/shells/CustomerShell.tsx`
- `web-app/src/shells/AccountSwitcher.tsx`
- `frontend/app/customer/inspection/[jobId]/report-cognition.tsx`
- `frontend/app/customer/inspection/[jobId]/continuity.tsx`
- `frontend/app/(tabs)/profile.tsx` (cabinet portion only)
- `frontend/app/settings.tsx`

Out of scope (this contract does not assert anything about them):
- Provider surfaces
- Inspector surfaces
- Admin surfaces
- Public/marketing surfaces
- Operational dashboards
- Dev/mock surfaces (see §6)

---

## 2. Semantic ladder

Customer-facing chroma resolves through exactly the following tiers. No other tier may be introduced for customer surfaces without invalidating this contract.

| Tier              | Web token             | Mobile token            | Role                                                                            |
|-------------------|-----------------------|--------------------------|---------------------------------------------------------------------------------|
| primary text      | `var(--text)`         | `colors.textLight`       | content                                                                          |
| secondary text    | `var(--text-2)`       | —                        | midtone neutral, info-as-neutral                                                |
| tertiary text     | `var(--text-3)`       | —                        | inert / cancelled                                                                |
| soft text         | `var(--text-soft)`    | `colors.subtextLight`    | eyebrow / meta-row / loading / empty-state                                       |
| identity (brand)  | `var(--primary)`      | `colors.brand`           | persona anchor, brand-actionable                                                 |
| primary hover     | `var(--primary-h)`    | `colors.brandDark`       | hover/pressed only                                                               |
| primary pressed   | `var(--primary-p)`    | —                        | active brand-actionable                                                          |
| brand soft        | `var(--primary-soft)` | `colors.brandSoft`       | brand surface (persona pill, etc.)                                               |
| warning           | `var(--warning)`      | `colors.warning`         | pending / in_progress / refund-notice / "Скоро ТО"                              |
| warning surface   | `var(--warning-soft)` | —                        | warning chip background                                                          |
| success           | `var(--success)`      | `colors.success`         | **only when literally earned** — completed/done/paid/selected/timeline-done     |
| success surface   | `var(--success-soft)` | —                        | success chip background                                                          |
| danger            | `var(--danger)`       | `colors.error`           | error utterance / destructive intent / severity=danger                           |
| danger surface    | `var(--danger-soft)`  | —                        | error block background                                                           |
| border            | `var(--border)`       | `colors.borderLight`     | hairline                                                                          |
| border strong     | `var(--border-strong)`| —                        | inert switch / structural                                                        |
| surface base      | `var(--surface)`      | `colors.cardLight`       | card                                                                              |
| surface soft      | `var(--surface-soft)` | —                        | neutral chip background, page bg                                                 |
| surface hover     | `var(--surface-hov)`  | —                        | hover state                                                                       |
| shadow card       | `var(--shadow-card)`  | `tokens.shadow.softLight`| card elevation                                                                   |
| shadow float      | `var(--shadow-float)` | —                        | dropdown / overlay elevation                                                     |

`success ≠ persona`. `success ≠ stage`. `success` is awarded **only** when the user literally completed something.

---

## 3. Chronology doctrine

The customer journey may **not** communicate pacing of work the customer is not meant to track.

Mandatory:
- All timestamps render through absolute `formatRestrainedDate` (web) / `formatAbsolute` (mobile). Single signature: `<short month> <day>, <year>, <HH:MM>`.
- Chronology hierarchy lives in **structure**: vertical hairline rail (`border-l border-[var(--border)] pl-6`) + section order (current state first, events second).
- Stage labels are **textual only**.

Forbidden:
- Relative phrases (`"2 hours ago"`, `"just now"`, `"Xm ago"`).
- Timeline dots — colored or otherwise.
- Stage intensity ladders rendered through chroma (e.g., emerald dot for `delivered`).
- "Last read" / "system updated at" / any pacing telemetry surfaced verbatim.
- Operational disclaimers ("interpretive read · manual refresh only" and equivalents).

Maturity stages (`forming → accumulating → established → delivered`) are stages, **not** approval. They render as label text. They do **not** receive `success`-tier on `delivered`.

---

## 4. Identity doctrine

Identity, capability, activity, approval are four orthogonal axes and must not bleed into one another.

| Axis        | Allowed substrate                         | Forbidden substrate                       |
|-------------|-------------------------------------------|-------------------------------------------|
| identity    | `colors.brand` / `colors.brandSoft`       | `success`/`error`/`warning`               |
| capability  | role label text + icon shape              | chroma differentiation                    |
| activity    | warning tier (in-progress) + neutral      | success tier                              |
| approval    | success tier — **only when earned**       | persona, stage, activity                  |
| destructive | danger tier — **only on destructive op**  | favorites/heart/like, decorative red      |

Concrete current bindings (rules become true assertions against the codebase, not aspirations):

- Inspector persona icon and label render through `colors.brand` only. Customer persona renders through `colors.brand` only. Distinction lives in icon shape (`shield-checkmark` vs `person-circle`) and label text — **never** in chroma.
- Logout action renders through `colors.error`. Heart/favorites icon does **not** render through `colors.error` even when iconographically red — that is decorative chroma and lives outside this contract (see §6).
- Selected quote renders through `success`. Pending quote renders through `warning`. Unavailable renders through neutral. Available renders through `primary` — actionable, not info.

---

## 5. Forbidden grammar

These constructs are not part of the customer substrate. Their appearance is drift.

- Inline `#XXXXXX` literals or `rgba(...)` as direct CSS color in customer surfaces (with two scoped exceptions documented in §6).
- Tailwind chroma utilities: `text-{color}-{n}`, `bg-{color}-{n}`, `border-{color}-{n}`, `from-{color}-{n}`, `to-{color}-{n}`, `via-{color}-{n}`, `ring-{color}-{n}` for any color in {red, yellow, green, orange, amber, emerald, rose, lime, teal, cyan, sky, indigo, violet, fuchsia, pink, blue, slate}.
- `bg-gradient-*`, `linear-gradient(...)`, multi-stop tinted gradients.
- `animate-pulse`, pulse loops, breathing dots.
- `drop-shadow-*`, custom tinted shadows (e.g. `shadow-[0_..._rgba(brand,0.45)]`) — except `--shadow-card` / `--shadow-float`.
- Severity chips on continuity **stages** (stage ≠ approval).
- Score numerics, AI/confidence/algorithm/queue/draft/flagged lexicon in customer-facing utterances.
- "Cards within cards within cards" nested elevation.
- Decorative icon chroma applied per-feature ("notifications=amber, help=emerald, dark-mode=blue") inside customer-substrate surfaces.

---

## 6. Accepted bounded debt

The following items remain in the codebase. They are **not drift**. They are explicitly scoped, classified, and admitted.

| Item                                                                                              | Class                                                  | Resolution path (if ever)                                              |
|---------------------------------------------------------------------------------------------------|--------------------------------------------------------|-------------------------------------------------------------------------|
| `PERCEPTION_TONE` map in `CustomerVehicleDetail.tsx` lines 170–178 + `${tone}33` at line 395      | bounded implementation debt                            | resolvable only via alpha-token introduction or alpha-helper refactor — structural, not mechanical |
| `CustomerVehicleDetail.tsx` line 395 `rgba(255,255,255,0.04)` background                          | bounded implementation debt (opacity tuning, dark-theme remnant) | art-direction pass, not mechanical                              |
| `#F97316` (`evaluating_with_concerns`) carried in `PERCEPTION_TONE`                               | domain nuance without substrate justification          | NOT a justification for `--warning-strong` or `--attention` token       |
| `PackagesPage.tsx` line 96 `shadow-[0_14px_40px_-20px_rgba(234,179,8,0.45)]` on selected card     | isolated art-direction anomaly                         | art-direction pass; if removed, falls back to border-only emphasis      |
| `PayPalMockPage.tsx` blue/red/green chroma                                                        | environment-classification unresolved                  | requires decision: mock stays obviously-dev OR mock inherits customer substrate |
| `frontend/app/(tabs)/profile.tsx` per-feature decorative icon chroma (history/notifications/help/feedback/view/heart/theme/persona-switch) | art-direction territory                                | separate art-direction pass; option set: neutral-all / single-accent / brand-only |
| `frontend/app/(tabs)/profile.tsx` `#0B0B0B` CTA text                                              | bounded implementation debt (≈ `tokens.onBrand: '#0F0F10'` physical mismatch) | art-direction decision on physical color                         |
| `frontend/app/(tabs)/profile.tsx` line 823 `rgba(239,68,68,0.10/0.4)` logout button bg/border     | bounded implementation debt (alpha ≠ `colors.errorBg: 0.15`) | art-direction decision on physical alpha                          |
| `frontend/app/(tabs)/profile.tsx` line 908 `'#FFFFFF'` static destructive-text                    | environment-classification unresolved (no `colors.onError` in context palette, only in `tokens.ts`) | token shape unification across `tokens.ts` ↔ ThemeContext |

**None of the above currently qualifies as a systemic substrate deficiency.**

---

## 7. Token non-goals

The following changes are **explicitly not justified** by the present customer-journey state. Future PRs proposing them must clear a higher bar than "we still see a hex literal".

- `--info` / `--info-soft` — info-tier is neutralized to `--text-2`. No infos need a chroma channel of their own in the customer journey.
- `--warning-strong` / `--attention` — between-tier semantics (e.g. `evaluating_with_concerns`) collapse to the nearest existing tier. Domain nuance is **not** substrate justification.
- Alpha-tokens (`--success-surface-alpha`, `--warning-border-alpha`, etc.) — current alpha-suffix usage is bounded to one consumer (`PERCEPTION_TONE` map). One consumer is not a token argument.
- `--shadow-selected-primary` / tinted glow tokens — present occurrence is a single card. Border-only emphasis is the existing substrate's stated answer.
- `colors.onError` in context palette — present occurrence is one literal `'#FFFFFF'` in a destructive-button text. Local literal with a comment is cheaper than token-shape unification across `tokens.ts` and `ThemeContext`.
- New persona-distinguishing chroma — persona is anchored at `colors.brand` for **all** personas. Distinction is iconographic and textual.

> **Stated invariant:** **No new tokens were introduced during customer-journey normalization.** Isolated chroma leftovers are **not** sufficient evidence for substrate expansion. A token is justified only when ≥3 unrelated consumers demand the same tier and the existing ladder genuinely cannot express it.

---

## 8. Sequencing rationale

Why the four passes ran in this order:

1. **ClientDeliverable** — entry point with the most concrete user contract (the report). Easiest baseline: web side already reached substrate; mobile parity codified the substrate as portable, not surface-local.
2. **ClientVersions** — chronology surface. Risk-mitigation move: vocabulary discipline (relative-time, dot ornaments, footnote leaks) freezes before identity work, because identity drift loves to migrate through chronology pacing.
3. **ClientCabinet** — identity surface. Done after chronology so that "persona = neutral anchor" lands on a settled vocabulary, not into a moving target.
4. **Customer journey palette-normalization** — mechanical-only sweep. Done last because by this point the only debt that survived is the debt that is **actually mechanical** — semantic ambiguities have already been resolved or formally admitted into §6.

Why the next move is **observation window**, not token-pass:

- The remaining debt is bounded, classified, and structurally orthogonal.
- The bar for substrate expansion is "≥3 unrelated demands for a tier the ladder cannot express". This bar is not currently met by any item in §6.
- 2–3 days of staging use will produce either:
  - real semantic ambiguity (then 2c/2c.* token-pass becomes justified), or
  - silence (then bounded debt < complexity cost of new tokens — accepted outcome, not a backlog).

Sequencing tail (in risk-ascending order, none currently active):

```
observation window  →  PayPalMockPage decision (2a)  →  cabinet art-direction (2b)  →  token introduction (2c, only if 2a/2b surface real need)
```

Any deviation from this sequence requires invalidating §7.

---

## 9. Verified aligned surfaces

The following files were grep-verified at the close of the normalization sweep. Each row asserts: drift hits (against the patterns in §5) = 0 in current state.

| Surface                                                               | Drift hits |
|------------------------------------------------------------------------|-----------:|
| `web-app/src/pages/customer/ReportCognitionPage.tsx`                   |          0 |
| `web-app/src/pages/customer/InspectionContinuityPage.tsx`              |          0 |
| `web-app/src/pages/customer/MyRequestsPage.tsx`                        |          0 |
| `web-app/src/pages/customer/PaymentSuccessPage.tsx`                    |          0 |
| `web-app/src/pages/customer/CustomerQuotesPage.tsx`                    |          0 |
| `web-app/src/pages/customer/CustomerProfile.tsx`                       |          0 |
| `web-app/src/pages/customer/CustomerGarage.tsx`                        |          0 |
| `web-app/src/pages/customer/CustomerBookings.tsx`                      |          0 |
| `web-app/src/pages/customer/CustomerFavorites.tsx`                     |          0 |
| `web-app/src/pages/customer/CustomerVehicleDetail.tsx` (utterances)    |          0 |
| `web-app/src/pages/customer/PackagesPage.tsx` (chips)                  |          0 |
| `web-app/src/pages/customer/HomePage.tsx`                              |          0 |
| `web-app/src/shells/CustomerShell.tsx`                                 |          0 |
| `web-app/src/shells/AccountSwitcher.tsx`                               |          0 |
| `frontend/app/customer/inspection/[jobId]/report-cognition.tsx`        |          0 |
| `frontend/app/customer/inspection/[jobId]/continuity.tsx`              |          0 |
| `frontend/app/settings.tsx`                                            |          0 |
| `frontend/app/(tabs)/profile.tsx` (identity + destructive + earned)    |          0 |

Total: **18 surfaces aligned to the ladder in §2 and the doctrines in §3–§5.**

Falsification command (web side):
```
grep -rnE "\b(text|bg|border|from|to|via|ring)-(red|yellow|green|orange|amber|emerald|rose|lime|teal|cyan|sky|indigo|violet|fuchsia|pink|blue|slate)-[0-9]{2,3}|color: '#[0-9a-fA-F]{6}'" \
  web-app/src/pages/customer/ web-app/src/shells/CustomerShell.tsx web-app/src/shells/AccountSwitcher.tsx
```

Expected: empty result, modulo `PERCEPTION_TONE` map entries (key-prefixed, not `color:`-prefixed), which are §6 admitted debt.

---

## 10. Observation window notes

Window open: 2026-05-12.
Window close: when one of the following triggers fires.

| Trigger                                                                                  | Action                                                  |
|------------------------------------------------------------------------------------------|---------------------------------------------------------|
| ≥3 distinct consumers demand info-tier chroma                                            | reconsider `--info` token (still: must clear §7 bar)    |
| `evaluating_with_concerns` produces a user-visible read failure                          | reconsider between-tier substrate                       |
| A second card surface requests tinted glow elevation                                     | reconsider shadow-token expansion                       |
| Mock-vs-prod classification decision lands                                               | promote PayPalMockPage to either obvious-dev or substrate |
| New surface added to customer journey                                                    | run §9 verification before merge                        |
| 14 days elapse with no trigger                                                           | bounded debt is confirmed acceptable; close window      |

During the window:
- No token introduction.
- No semantic reinterpretation of bounded debt.
- No "while we're here" cleanups on art-direction territory.
- New customer surfaces inherit the ladder in §2 directly. Surface-local palette is regression.

---

## Append-only changelog

| Date       | Pass                                            | Surfaces touched | Tokens introduced | Drift hits delta |
|------------|-------------------------------------------------|------------------:|-------------------:|-----------------:|
| 2026-05-12 | ClientDeliverable (semantic migration)          |                 3 |                  0 |              −13 |
| 2026-05-12 | ClientVersions (mobile chronology vocabulary)   |                 1 |                  0 |               −4 |
| 2026-05-12 | ClientCabinet (identity + destructive + earned) |                 2 |                  0 |              −11 |
| 2026-05-12 | Customer-journey palette-normalization          |                 5 |                  0 |              −44 |
| 2026-05-12 | Closing-audit completion (HomePage gap closed by §9 falsification command) | 1 | 0 |               −8 |
| **Total**  |                                                 |            **12** |              **0** |          **−80** |

Substrate state at close: **18 surfaces aligned, 0 new tokens, 9 items classified as bounded debt, 0 items qualifying as systemic substrate deficiency.**

> **Audit integrity note.** §9's falsification command, executed immediately after the contract was first written, surfaced `HomePage.tsx` as a previously unrecorded substrate-aligned surface candidate (8 utterance hex points, identical pattern to the rest of the palette-normalization pass). It was closed under the same guardrail (mechanical-only, no new tokens, no semantic reinterpretation, no structural change) before the contract was frozen. This is the kind of gap the contract exists to catch — and the catch happened on the contract's own falsification surface, not in production. Recording this here so that future audits know §9's command is operative, not ceremonial.
