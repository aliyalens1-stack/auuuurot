# /app/audit/ — Reference Set

**Status:** FROZEN.
**Frozen as of:** 2026-05-12
**Posture:** Validated semantic divergence between customer and provider/inspector journeys. No further substrate work authorized without an operational trigger.

This directory is a reference set, not a backlog. Reading these documents does not imply that something needs to be done. The fact that drift exists below is not, by itself, evidence that drift should be migrated.

---

## Artifacts

### Substrate (frozen reference set)

| File | Type | Status | Reading guarantees |
|------|------|--------|---------------------|
| [`CUSTOMER_JOURNEY_SUBSTRATE_CONTRACT.md`](./CUSTOMER_JOURNEY_SUBSTRATE_CONTRACT.md) | enforceable contract | frozen, observation window open | 18 surfaces, 0 drift hits, 0 tokens introduced, 9 items as bounded debt |
| [`PROVIDER_INSPECTOR_SUBSTRATE_INVENTORY.md`](./PROVIDER_INSPECTOR_SUBSTRATE_INVENTORY.md) | dry-run inventory | frozen | structural difference captured, no migration prescribed |
| [`PROVIDER_SLA_PRESSURE_STUDY.md`](./PROVIDER_SLA_PRESSURE_STUDY.md) | single-question operational reading | frozen | three semantic axes around time identified; debt is at physical-anchor level, not semantic |

### Operational reliability (separate class)

| File | Type | Status | Reading guarantees |
|------|------|--------|---------------------|
| [`REDIS_DEGRADATION_INVENTORY.md`](./REDIS_DEGRADATION_INVENTORY.md) | read-only inventory | first pass | catalogs every Redis dependency; classifies degraded-but-correct vs degraded-and-unsafe; verifies claimed secondary defenses against code; identifies 8 open questions before any remediation |

Operational reliability is a **separate class of work** from substrate. The artifacts above share a directory but not a posture. Substrate is frozen with explicit triggers. Operational reliability has its own audit chain and its own decision criteria; nothing about the operational reliability audit re-opens or expands the substrate freeze.

---

## What this reference set asserts

1. Customer substrate is enforceable, falsifiable, and currently 100% aligned to its own ladder. §9 of the contract gives the verification command.
2. Provider/inspector substrate is **structurally different** from customer's, not undisciplined. Mechanical port of customer doctrine into provider is rejected.
3. SLA pressure in provider operations is not one axis. It is at least three. The code already encodes the distinction; the gap is at the physical hex anchor, not at the semantic encoding.

## What this reference set explicitly does NOT assert

- That provider needs its own doctrine.
- That tokens should be introduced.
- That `#ef4444` callsites should be unified.
- That severity grading is a substrate concern.
- That web / mobile provider should converge.
- That any inventory item is drift in the customer sense.
- That further audit passes are useful right now.

---

## Triggers that re-open work

Substrate work resumes if (and only if) one of the following is observed in operational use:

| Trigger | Source | Re-opens |
|---------|--------|----------|
| Operators report "we're missing SLA windows" | provider/inspector flows in production use | Flow 2 calibration (Workbench) and/or targeted study on action-forcing chroma |
| Operators report "too noisy / can't prioritize" | inbox-style surfaces | study on chroma weight vs operational weight |
| Operators report "expired reads as urgent" | verification.tsx surface or analogue | confirms Flow 4 doctrine; no work |
| Operators report "claim-race visibility insufficient" | mobile inspector assignments | study on terminal-stage escalation timing |
| Operators report severity-grading ambiguity | inspector defect annotation | severity-grading study (separate axis, not surfaced by SLA study) |
| Customer observation window closes successfully (2026-05-26 or trigger) | customer doctrine evidence | provides baseline confidence for any provider doctrine drafting |
| New surface added to customer journey | code change | run §9 verification before merge |
| Specific shipping change forces a substrate decision | feature work | decide narrowly at that change, do not generalize |

Absent any of the above, the reference set stays as-is.

---

## Anti-trigger (what does NOT re-open work)

- Aesthetic dissatisfaction with a hex value.
- Discovery of a new drift hit during code reading that has not produced operational ambiguity.
- The natural temptation, after a customer doctrine freeze, to draft a parallel provider doctrine. The SLA study explicitly rejected this on semantic grounds.
- Token requests motivated by "completeness" rather than by ≥3 unrelated consumers demanding the same unmodelled tier.

---

## What's done

Five normalization passes across customer journey:

```
ClientDeliverable     → 13 drift hits resolved, 0 tokens introduced
ClientVersions        →  4 drift hits resolved, 0 tokens introduced
ClientCabinet         → 11 drift hits resolved, 0 tokens introduced
Palette-normalization → 44 drift hits resolved, 0 tokens introduced
Closing-audit / HomePage gap →  8 drift hits resolved, 0 tokens introduced
                       ─────────────────────────────────────
                        80 drift hits resolved, 0 tokens introduced
```

Three audit passes on provider/inspector journey:

```
Inventory       — recorded structural difference, no edits
SLA study       — identified three semantic axes, no edits
Freeze (this)   — declares reference set, no edits
                  ─────────────────────────────────────
                  0 production edits in provider/inspector journey
```

## What's intentionally **not** done

- No provider/inspector code edits. Despite 516 hex + 112 Tailwind chroma cataloged, the inventory and study refuse migration on the grounds that the divergence is semantically validated, not undisciplined drift.

That refusal is the most important outcome of this work cycle.

---

## Next move

Not in this directory. Next move belongs to a different class of work: feature, infra, parser, execution tooling, bug backlog, integration, etc. — anything that is not substrate.

This directory is now read-only until a trigger from §"Triggers" fires.
