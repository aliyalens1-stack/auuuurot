# SLA Pressure — Operational Semantics Study

**Status:** OPERATIONAL READING. Not a contract. Not a migration plan. Not a token proposal.
**Date:** 2026-05-12
**Scope:** Single-question study of SLA / pacing pressure across 5 provider/inspector flows.

This artifact tests one hypothesis surfaced by the provider/inspector inventory:

> *Customer journey removed pacing. Provider journey may fundamentally require pacing.*

The study does not answer whether provider substrate "needs" SLA tokens. It reads how SLA pressure is actually expressed today, classifies each occurrence by its operational role, and surfaces the structural finding that informs whether substrate work is even the right next move.

---

## 1. Method

Five flows selected to cover distinct SLA-context classes:

| # | Flow | File | Operational role of time | Chroma signal in code |
|---|------|------|--------------------------|------------------------|
| 1 | Inbox offer countdown | `web-app/src/pages/provider/ProviderInbox.tsx` | offer expires in seconds → operator loses claim if no action | 3-tier ladder: `text-white → text-amber-600 → text-red-600` with ring + `urgency-flash` animation |
| 2 | Workbench expected-action-by | `web-app/src/pages/provider/ProviderWorkbench.tsx` | post-claim action is due → operator can still act but is past expected window | binary: `color: overdue ? #ef4444 : #f59e0b` + `cardOverdue: borderColor #fca5a5, boxShadow rgba(239,68,68,0.08)` |
| 3 | Mobile assignment countdown | `frontend/app/inspector/assignments-live.tsx` | assignment expires → operator loses match | binary: `color: cd.expired ? #ef4444 : #FFB020` on icon + label |
| 4 | Verification doc expired status | `frontend/app/inspector/verification.tsx` | document needs renewal → low-urgency, "act when convenient" | **no escalation chroma**: `expired` chip uses same amber tones as `uploaded/pending_review/rejected/needs_resubmission` |
| 5 | Exposure expiry timestamp | `web-app/src/components/inspector/JobsRail.tsx` line 95 | informational: "this exposure goes away at X" | **no chroma**: `Clock icon + formatRelative(expiresAt)` in `text-zinc-500` neutral |

For each flow the study answers three questions in code-grounded terms:

- **A.** Where does operator lose orientation without urgency cues?
- **B.** Where is urgency a false-positive (chroma asserts pressure that the operational context does not actually carry)?
- **C.** Is the timing role informational, status-of-expiry, or action-forcing?

---

## 2. Flow-by-flow reading

### Flow 1 — `ProviderInbox.tsx` live offer countdown

Code (excerpted):

```tsx
const isUrgent   = r.urgency === 'urgent' || r.timeLeft < 30;
const isExpiring = r.timeLeft < 15;

<div className={`... border-2 p-5 ... ${
  isExpiring ? 'border-red-300 bg-red-50/30 urgency-flash'
  : isUrgent ? 'border-amber-300 bg-amber-50/20'
             : 'border-ink-300'
}`}>
  ...
  <div className={`text-center px-3 py-2 rounded border-2 ${
    isExpiring ? 'border-red-300 bg-red-50'
    : isUrgent ? 'border-amber-300 bg-amber-50'
               : 'border-ink-300 bg-ink-100'
  }`}>
    <div className={`font-mono font-extrabold text-2xl ${
      isExpiring ? 'text-red-600'
      : isUrgent ? 'text-amber-600'
                 : 'text-white'
    }`}>
      {formatTimer(r.timeLeft)}
    </div>
    <p className="text-[9px]">осталось</p>
  </div>
```

**A — orientation loss without cues.**
Yes, structural. The offer pool is a competitive channel: if the operator does not claim within ~60s, the offer is taken by another provider. Without an urgency cue, operator scanning a multi-row inbox cannot order the rows by "which one expires first". Operationally critical. The 15s/30s thresholds are not aesthetic; they map to claim-race timing.

**B — false-positive risk.**
Low. The chroma escalates only inside `<30s` band, not on every offer. Above 30s the timer is `text-white` (neutral). The `urgency-flash` animation is gated to `<15s` (true terminal stage). The ladder is conservative.

**C — role.**
Action-forcing. The timer is not informing; it is *recruiting attention*.

---

### Flow 2 — `ProviderWorkbench.tsx` expected-action-by

Code (excerpted):

```tsx
const countdown = formatCountdown(item.expectedActionBy);
const overdue   = countdown === 'просрочено';

<div style={{ ...styles.card, ...(overdue ? styles.cardOverdue : {}) }}>
  ...
  {countdown && (
    <span style={{
      ...styles.cardCountdown,
      color: overdue ? '#ef4444' : '#f59e0b',
    }}>
      {overdue ? '⚠ просрочено' : `⏱ ${countdown}`}
    </span>
  )}
</div>

cardOverdue: {
  borderColor: '#fca5a5',
  boxShadow:   '0 0 0 2px rgba(239,68,68,0.08)',
},
```

**A — orientation loss without cues.**
Partial. Workbench is post-claim ops surface — the operator has already committed to the work. Missing the expected-action-by window is not a *competitive loss* (work doesn't go away), it is a *quality / SLA-breach* signal. Without a cue, operator can still finish, but they may not notice they are running late on commitments. Useful, not critical.

**B — false-positive risk.**
Medium. `cardOverdue` paints the entire card with red border + 2px red ring. This is loud for an "overdue but ongoing" state, which is closer to Flow 4 (verification expired = quiet continuity) than to Flow 1 (claim race). The reading "this card is in crisis" is stronger than the operational reality "you have overshot your expected window but work continues".

**C — role.**
Action-forcing-lite. The escalation is one step gentler than Flow 1 (binary, not 3-tier; no animation). But the visual weight (full-card ring) is heavier than the semantic weight (a soft SLA breach, not a competitive loss).

---

### Flow 3 — `assignments-live.tsx` mobile countdown

Code (excerpted):

```tsx
{visible.map((a) => {
  const cd = formatCountdown(a.expiresAt);
  return (
    <View style={styles.card}>
      <View style={styles.cardHeader}>
        <View style={styles.pill}>
          <Ionicons name="time" size={11}
                    color={cd.expired ? '#ef4444' : '#FFB020'} />
          <Text style={{ color: cd.expired ? '#ef4444' : '#FFB020' }}>
            {cd.label}
          </Text>
        </View>
      </View>
      ...
```

**A — orientation loss without cues.**
Yes, same operational class as Flow 1. Mobile inspector sees assignment offers competitively. Without the icon + label colour, operator on a small mobile screen cannot quickly distinguish expired from active rows.

**B — false-positive risk.**
Low. The chroma is binary and bound only to the time-pill, not to the entire card. The card itself stays substrate-neutral. Restraint is structural.

**C — role.**
Action-forcing. Identical operational class to Flow 1, expressed with a simpler 2-tier ladder appropriate to small-screen density.

---

### Flow 4 — `verification.tsx` document `expired`

Code (excerpted):

```tsx
// Step 3 — review note (replaces former alertCard). Neutral amber tone
// only. No red, no alert icon, no urgency theatre. Reads as a quiet
// continuity note, not a punitive banner.

const STATUS_TONE: Record<DocStatus, ...> = {
  missing:            { fg: '#A1A1AA', bg: '#1F1F22', border: '#3F3F46' },
  uploaded:           { fg: '#fde68a', bg: '#1F1908', border: '#a16207' },
  pending_review:     { fg: '#fde68a', bg: '#1F1908', border: '#a16207' },
  approved:           { fg: '#bbf7d0', bg: '#0a1a0c', border: '#14532d' },
  rejected:           { fg: '#fde68a', bg: '#1F1908', border: '#a16207' },
  needs_resubmission: { fg: '#fde68a', bg: '#1F1908', border: '#a16207' },
  expired:            { fg: '#fde68a', bg: '#1F1908', border: '#a16207' },
};
```

**A — orientation loss without cues.**
No. The operational meaning of "document expired" is "renew when you have a moment". It is not a claim-race; it is not even a 24h deadline. Operator is not losing anything by reading `expired` as a transitional state alongside `uploaded` / `pending_review` / `rejected`.

**B — false-positive risk.**
This is the case where the substrate has *already* been disciplined against false-positive urgency. The code comment is explicit: *"No red, no alert icon, no urgency theatre."* The author deliberately rejected the easy move of escalating `expired` to red. `expired` reads as a continuity tier alongside other "needs your attention but no fire" states.

**C — role.**
Status-of-expiry, not action-forcing. Belongs to a different semantic axis than Flows 1–3 entirely.

---

### Flow 5 — `JobsRail.tsx` exposure expiry timestamp

Code (excerpted):

```tsx
<button ... className="... border-l-2"
        style={{ borderLeftColor: '#FFB020' }}>
  ...
  <div className="text-[11px] text-zinc-500">
    <MapPin size={11} /> {exp.preview.cityLabel || '—'}
    <span className="text-zinc-300">·</span>
    <Clock size={11} /> {formatRelative(exp.expiresAt, locale)}
  </div>
</button>
```

**A — orientation loss without cues.**
No. The row itself is identifiable as "exposure / offer" through the `#FFB020` left-border accent (identity, not urgency). The expiry timestamp is informational — operator knowing "this offer becomes invalid in 2 min" — but not under pressure here because the *action* (claim button) is separately rendered and explicitly enabled / disabled by `canClaim(exp)`.

**B — false-positive risk.**
Adding any urgency chroma to this line would be false-positive. The expiry is shown for context, not pressure. Currently correct.

**C — role.**
Informational. Pure typography, no chroma. The `#FFB020` on the row's left-border is **identity** ("this is an offer row"), not urgency.

---

## 3. Cross-flow structural finding

The five flows are **not** five intensity levels of one substrate axis. They are **three distinct semantic axes** that all happen to involve time:

| Axis | Operational role | Flows | Current chroma treatment |
|------|------------------|-------|--------------------------|
| **Action-forcing countdown** | operator loses something if no action in seconds → minutes | 1, 3 (and 2 in degraded form) | escalation ladder (white → amber → red) and/or animation at terminal stage |
| **Status-of-expiry** | something has expired; act when convenient | 4 | NO escalation; expired sits alongside other transitional states in a single tier |
| **Informational expiry** | knowing when expiry happens; no pressure | 5 | NO chroma at all; pure typography |

The code already encodes these three axes correctly at the semantic level. The author of `verification.tsx` even left a doctrine comment defending the deliberate non-escalation of `expired`. The author of `ProviderInbox.tsx` calibrated the 15s / 30s thresholds to actual claim-race timing. The author of `JobsRail.tsx` kept exposure expiry typographic and bound the `#FFB020` to identity (left-border) rather than to time pressure.

**The provider/inspector substrate is not failing at the semantic level. The semantic distinctions are present and largely correct.**

What it is failing at is **physical anchoring**:

- The same physical hex `#ef4444` carries four distinct semantic roles across these flows: claim-race terminal escalation (Flow 1), post-claim overdue (Flow 2), assignment expiry binary (Flow 3), and `XCircle` cancelled-status icon in JobsRail. Four operational meanings, one literal.
- The same physical hex `#FFB020` carries three distinct roles: inbox amber-warning, assignment-active baseline, and JobsRail identity accent.
- The amber-soft "soft warning chip" pattern is reimplemented in at least three different surfaces with **different hex literals**: ProviderInbox uses Tailwind `amber-100 / amber-600 / amber-700`; JobsRail uses inline `rgba(255,176,32,0.14) + #b45309`; verification uses `#fde68a / #1F1908 / #a16207`. Three implementations of structurally the same chip.

The conflation is at the literal level, not at the meaning level.

---

## 4. Implications for substrate work (deferred)

### What this study does **not** justify

- A `--urgent` / `--urgent-soft` token pair. Action-forcing escalation in Flow 1 is correctly differentiated from status-of-expiry in Flow 4 by *the absence of escalation in Flow 4*, not by a missing token in Flow 1.
- A unified "time-pressure tier" across all five flows. The flows belong to three different axes. A single tier would erase the distinction the code already correctly draws.
- A wholesale palette unification of `#ef4444` callsites. The four `#ef4444` semantics (terminal escalation / overdue / expired-assignment / cancelled-status) may or may not deserve unification, but that decision is downstream of whether a stable danger anchor is wanted operationally — not a substrate decoration question.

### What this study **does** surface

- **Three operational axes exist around time** in provider/inspector surfaces, and they are not currently named in any substrate. They live as in-file convention plus author-discipline.
- **The substrate question is not "how do we add SLA tokens"**. It is "should the three operational axes around time be promoted from in-file convention to substrate-named anchors, or should they remain a per-flow author-responsibility that the inventory simply records?"
- **Flow 2 (Workbench overdue) is the only flow where the chroma weight outruns the operational weight**. Full-card red border + ring for "you overshot expected window" reads heavier than the operational reality. This is not a substrate question; it is a per-flow calibration question, and the right move is one localized adjustment in Workbench, not a substrate migration.

### What the next move probably is **not**

- Not migration.
- Not token introduction.
- Not customer-doctrine port.
- Not provider-doctrine drafting.

### What the next move could be

- **Localized calibration in Flow 2** (ProviderWorkbench `cardOverdue`): downgrade the full-card 2px red ring to a softer signal (e.g. just the chip + a 1px border-color shift), so the visual weight matches the "soft SLA breach, work continues" operational reality. This is a single-file change, no substrate touch.
- **Or — observation continues**. Read whether operators report Flow 2 as misleading. If yes, calibrate. If no, the inventory entry stays as classified-as-noted.

This study takes no position on which.

---

## 5. The hypothesis test

The inventory raised:

> *Customer journey removed pacing. Provider journey may fundamentally require pacing.*

This study's finding:

> *Provider journey requires three distinct kinds of pacing — action-forcing, status-of-expiry, and informational — and the code already encodes the distinction correctly. The current debt is at the chroma-anchor level (same hex, different semantics), not at the semantic level.*

Both halves of the original hypothesis hold, with a refinement: "pacing" is not a single substrate axis in provider operations. It is at least three.

Whether those axes deserve substrate-level anchors, or remain in-file convention, is a question for the next observation cycle, not this one.

---

## 6. Closing posture

- Customer contract: **still frozen, observation window open**.
- Provider/inspector inventory: **still dry-run, no migration authorized**.
- This SLA-pressure study: **read-only, no edits proposed**.
- One narrow follow-up *might* be justified: Flow 2 calibration. It is not requested by this study; it is recorded as available.

The most important outcome of this study is that **it did not produce a migration plan**. The operational semantics study correctly stops at "the semantics are already encoded; the open question is whether to name them in substrate or leave them in code". That decision belongs to operational use, not substrate aesthetics.
