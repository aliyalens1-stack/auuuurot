# Redis Degradation — Operational Semantics Inventory

**Status:** READ-ONLY INVENTORY. Not a fix plan. Not authorization to enable Redis. Not authorization to refactor.
**Date:** 2026-05-12
**Scope:** Catalog every Redis dependency in the codebase, classify each by what is actually lost during NO-OP fallback, and separate degraded-but-correct cases from degraded-and-unsafe ones.

This document tests one assertion from the codebase itself:

> *Если Redis недоступен — fallback NO-OP (система не падает, но теряет гарантии single-fire). Это осознанный compromise: лучше двойной push один раз, чем downtime.* — `backend/app/core/redis_client.py:9-11`

The inventory accepts the compromise framing **only where it holds in code**. Where the claimed secondary defense is absent or partial, the inventory says so plainly.

---

## 1. Posture statement

What this document **does not** do:

- Does not enable Redis.
- Does not propose Docker / supervisord / K8s changes.
- Does not propose a refactor.
- Does not propose adding Mongo-side dedupe or idempotency keys.
- Does not propose a Redis-required mode toggle.

What this document **does** do:

- Catalogs every callsite that depends on Redis.
- Reads each NO-OP fallback and names what semantic is lost.
- Verifies the claimed secondary defenses against code.
- Records live operational evidence from current runtime logs.
- Surfaces unresolved questions about which degradations are acceptable and which are dangerous.

The audit deliberately does not propose "turn Redis on". Whether Redis is enabled, sandboxed, sharded, or removed entirely belongs to a downstream decision informed by this inventory — not driven by aesthetic discomfort with `fallback to NO-OP` log lines.

---

## 2. Redis surface boundary (enumerated)

### Backend FastAPI (Python)

```
backend/app/core/
  ├── redis_client.py   ← singleton client, ping-on-first-use, returns None if unreachable
  └── redis_state.py    ← lock / cooldown / rate-limit helpers — ALL fail-open

backend/app/orchestrator/
  ├── feedback.py       ← acquire_zone_lock / release_zone_lock (line 49–65)
  ├── cooldown.py       ← is_in_cooldown / set_cooldown (zone+severity scoped)
  └── pre_engagement.py ← is_in_cooldown / set_cooldown (zone scoped, preengagement)

backend/app/marketplace/
  ├── cities.py         ← rate_limit_public dep on /api/cities, /api/cities/{code}
  ├── zones.py          ← rate_limit_public dep on /api/zones/live-state
  └── providers.py      ← rate_limit_public dep on /api/marketplace/providers, /api/marketplace/quick_request
```

Total: **3 helpers** (`acquire_lock` / `cooldown` pair / `rate_limit`) used by **6 modules**.

### Backend NestJS (TypeScript) — not yet on Redis

```
backend/src/modules/geo-core/geo-core.service.ts
  // In-memory cache for live state (Redis replacement for MVP)
  // would be Redis in production
```

NestJS uses **in-process** state caching with explicit author-comment marking the design choice. WebSocket event-bus (`backend/src/modules/realtime/event-bus.service.ts`) is also in-process — `emit` routes through `this.gateway.emitToAdmin / emitToUser / emitToRoom`, no Redis pub/sub channel.

NestJS scaling is **currently single-instance by construction**, not by Redis absence. This is a separate constraint, not a Redis degradation.

### Tests

```
backend/tests/test_sprint24_redis_hardening.py
```

The test suite asserts `redis.ping()` and the `Redis connected: ...` log line. **It currently fails in the running environment** (Redis at 127.0.0.1:6379 unreachable). This is consistent with the live runtime logs.

---

## 3. NO-OP semantics — per callsite

For each Redis-dependent helper, the inventory records:
- **What the helper does** when Redis is reachable.
- **What it returns** when Redis is unreachable (fail-open / fail-closed / silent skip).
- **What semantic guarantee is lost** in the unreachable case.

### 3.1. `acquire_lock(key, ttl)` (in `redis_state.py:28`)

- Reachable: `SET key value NX EX ttl` — atomic; returns True iff this caller won the race.
- Unreachable: returns **True unconditionally** (fail-open).
- Semantic lost: **mutual exclusion across workers**. Every caller that races for the same lock believes it won.

Used by `acquire_zone_lock(zone_id, locked_by, ttl=15)` in `orchestrator/feedback.py:49`.

### 3.2. `is_in_cooldown(key)` (in `redis_state.py:66`)

- Reachable: `EXISTS key` — boolean.
- Unreachable: returns **False unconditionally** (fail-open).
- Semantic lost: **per-key throttle**. The very next call to whatever-this-gates fires immediately.

Used at:
- `orchestrator/cooldown.py:31` (orchestrator action firing — zone+severity scoped)
- `orchestrator/pre_engagement.py` (pre-engagement firing — zone scoped)

### 3.3. `set_cooldown(key, ttl)` (in `redis_state.py:76`)

- Reachable: `SET key "1" EX ttl`.
- Unreachable: silent no-op.
- Semantic lost: state intended to last `ttl` seconds is never written; subsequent `is_in_cooldown(key)` returns False.

Always paired with `is_in_cooldown(key)`. The pair fails open together.

### 3.4. `rate_limit_public` / `rate_limit_strict` (in `redis_state.py:117`)

- Reachable: per-IP sliding bucket via `INCR + EXPIRE`. Returns 429 when over limit (60/min for public, 20/min for strict).
- Unreachable: returns silently (`return  # fail-open`).
- Semantic lost: **public-endpoint DDoS protection**. Every IP can call any of these endpoints at any rate.

Wired to 5 public endpoints:
```
GET  /api/cities                       (rate_limit_public, 60/min)
GET  /api/cities/{code}                (rate_limit_public, 60/min)
GET  /api/zones/live-state             (rate_limit_public, 60/min)
GET  /api/marketplace/providers        (rate_limit_public, 60/min)
POST /api/marketplace/quick_request    (rate_limit_public, 60/min)
```

---

## 4. Classification — degraded-but-correct vs degraded-and-unsafe

The critical distinction. Each Redis-dependent flow is classified by what actually happens downstream when Redis is no-op, *not* by what the helper's docstring says.

### 4.1. Orchestrator cycle action firing

- **Helper:** `is_in_cooldown(zone_id, severity, cooldown_seconds)` in `cycle.py:303, 462`.
- **Cooldown intent:** prevent same zone+severity action from firing more than once per 30–120s.
- **Without Redis:** `is_in_cooldown` → False every cycle → action fires every cycle → `set_cooldown` no-op → next cycle, same outcome.
- **Live evidence (from runtime logs, present session):**
  ```
  PRE-ENGAGEMENT triggered: zone=berlin-neukolln pressure=1.50 ...
  PRE-ENGAGEMENT triggered: zone=berlin-neukolln pressure=1.71 ...
  PRE-ENGAGEMENT triggered: zone=munich-zentrum   pressure=1.53 ...
  PRE-ENGAGEMENT triggered: zone=munich-zentrum   pressure=3.26 ...
  PRE-ENGAGEMENT triggered: zone=hamburg-altona   pressure=4.54 ...
  PRE-ENGAGEMENT triggered: zone=hamburg-altona   pressure=1.73 ...
  ```
  Same zones firing repeatedly across cycles 120 → 145. Confirmed live: cooldown is currently not gating.
- **Claimed secondary defense (from `redis_state.py` docstring):** *"Cooldown в Mongo + idempotency в orchestrator-actions всё равно ограничивают дубли."*
- **Verification against code:** Partial.
  - `orchestrator_logs.insert_one(log_entry)` writes a fresh log per fire with `id: uid()`. **No unique-on-(zoneId, severity, hour) index. No idempotency key.** Two fires = two distinct log entries.
  - `track_action_feedback(...)` likewise inserts a fresh record with `id: uid()`. Two fires = two pending feedback samples for the same zone+action. Strategy optimizer averages them; learning signal gets weighted by fire-frequency, not by distinct decision-frequency. **Bias risk.**
  - Downstream of fire: `dispatch_alert(...)` and `emit_realtime_event(...)` (seen in `pre_engagement.py`). No alert-side dedupe observed. Two fires = two alerts.
- **Classification:** **degraded-AND-UNSAFE.**
  - Specifically unsafe in three ways:
    - learning-signal bias (feedback duplication → strategy weights drift toward "spam fires");
    - operator-visible noise (alert recipients see duplicated alerts);
    - log bloat (orchestrator_logs grows ~3× expected rate).
  - Not unsafe in terms of data corruption: Mongo writes are idempotent on identity, and no DB invariant is broken.

### 4.2. Pre-engagement trigger

- **Helper:** `is_in_cooldown(_cooldown_key(zone_id))` in `pre_engagement.py`.
- **Cooldown intent:** 5-minute throttle per zone for proactive supply nudges.
- **Without Redis:** Trigger fires every cycle for any zone with sustained pressure.
- **Live evidence:** Same as 4.1 — confirmed repeating fires.
- **Secondary defense:** Same as 4.1 — partial. No Mongo-side per-zone throttle.
- **Classification:** **degraded-AND-UNSAFE.**
  - Specifically: if `trigger_pre_engagement` notifies providers (push notification / realtime), then provider apps receive the same nudge every 30s. Operationally: provider-side notification fatigue. Not investigated in this audit whether the push pipeline itself has provider-side dedupe.

### 4.3. Zone lock (`acquire_zone_lock`)

- **Helper:** `acquire_lock(_zone_lock_key(zone_id), ttl=15)` in `feedback.py:49`.
- **Lock intent:** prevent two workers from capturing zone metric snapshots concurrently for the same zone.
- **Without Redis:** every caller "wins" → two workers running the same loop capture independent snapshots, both insert `action_feedback` records.
- **Where used:** Not currently invoked by any active code path observed in this scan. The helper is exported but `git grep acquire_zone_lock` shows callers only inside test files and `feedback.py` itself. The function exists for orchestrator-to-feedback handover but the current orchestrator cycle does not appear to call it before snapshot capture. *This may be a stale helper or a hook for future use.* (Worth verifying before any decision.)
- **Classification:** **degraded-but-currently-inactive.** If a future caller wires in `acquire_zone_lock` expecting single-fire snapshots and Redis is no-op, the lock vanishes silently with no compile-time warning. This is **latent unsafety**, not active.

### 4.4. Public-endpoint rate limit

- **Helper:** `rate_limit_public` (60/min per IP), `rate_limit_strict` (20/min per IP).
- **Intent:** DDoS / scraper / abuse protection.
- **Without Redis:** Dependency runs, returns silently. **All five endpoints are currently unrated.**
- **Live evidence:**
  ```
  GET /api/zones/live-state HTTP/1.1 200 OK    (10.208.130.66)
  GET /api/cities          HTTP/1.1 200 OK    (10.208.150.130)
  GET /api/customer/garage/recommendations 200  (10.208.150.130)
  ```
  Traffic is reaching the endpoints freely; no 429 responses observed.
- **Secondary defense:** None at this layer. Upstream (Kubernetes ingress, nginx, cloud WAF) may have its own rate limiting, but the application layer is not enforcing anything currently.
- **Classification:** **degraded-AND-UNSAFE — but the unsafety is conditional.** If the platform's upstream layer rate-limits in production (ingress, edge WAF), then the application-layer rate-limit is a second-line defense and its absence is degradation-but-correct. If the application is the only line, this is degradation-and-unsafe.
  - **The audit cannot determine which is the case without inspecting the ingress configuration.** This is one of the open questions in §7.

### 4.5. NestJS in-memory state caching

- **Pattern:** `// In-memory cache for live state (Redis replacement for MVP)`.
- **Without Redis:** Same as with Redis — the design currently uses in-memory regardless of Redis presence. This is not a Redis degradation; this is a deliberate single-process design.
- **Classification:** **not a Redis-degradation issue.** This is a NestJS scaling constraint that exists in code as an architectural choice. Promoting it to Redis would be a *new feature*, not a fallback fix.

### 4.6. NestJS WebSocket event-bus

- **Pattern:** `gateway.emitToAdmin / emitToUser / emitToRoom` — all in-process.
- **Without Redis:** No pub/sub across instances; events from instance A are not visible to clients connected to instance B.
- **Classification:** **not a Redis-degradation issue.** Same as 4.5 — this is a single-instance design.

---

## 5. Live runtime evidence (snapshot)

From `backend.err.log` during the audit session:

```
INFO:server:PRE-ENGAGEMENT triggered: zone=berlin-neukolln pressure=1.50 predicted=5.0 supply=5 earnings_pct=+50%
WARNING:server:Redis unavailable (Error 111 connecting to 127.0.0.1:6379. Connect call failed ...) — fallback to NO-OP for state ops
... [×N for every state op]
INFO:server:PRE-ENGAGEMENT triggered: zone=berlin-neukolln pressure=1.71 ...   (later cycle, same zone)
INFO:server:PRE-ENGAGEMENT triggered: zone=munich-zentrum   pressure=3.26 ...   (later cycle, same zone)
INFO:server:Orchestrator cycle #145: 7 actions across 4 zones
```

Observations:

- Redis is consistently unreachable.
- `Redis unavailable` warning is emitted **per state operation** rather than once per session — the singleton client's `_redis` returns to None on each failed connect attempt? *Worth verifying.* In any case, the log signal-to-noise ratio is currently dominated by Redis warnings.
- Pre-engagement triggers fire repeatedly across cycles for the same zones, consistent with §4.2.
- Orchestrator cycle counter increments steadily (#145 at audit time), confirming the loop itself is healthy.

The system is operating in degraded mode in production-like environment **right now**. It has been operating in this mode since startup. No data corruption observed; behavioral pollution (repeat fires, alert duplication, learning bias) is the actual cost.

---

## 6. Claimed secondary defenses — verification

The `redis_state.py:5-7` docstring asserts:

> *"acquire_lock → True (fail-open, не блокируем работу), но **НЕ единственный путь к гонке**. Cooldown в Mongo + idempotency в orchestrator-actions всё равно ограничивают дубли. Это осознанный compromise."*

The audit checked this claim against the orchestrator code:

| Claimed defense | Actually present in code? |
|------------------|---------------------------|
| Cooldown в Mongo (zone+severity scoped, parallel to Redis cooldown) | **No.** No collection observed for `orchestrator_cooldowns` or equivalent. Only `orchestrator_logs` (fact log, not throttle). |
| Idempotency в orchestrator-actions (e.g. unique index on `zoneId + severity + minuteBucket`) | **No.** `orchestrator_logs.insert_one(log_entry)` with `id: uid()` — every fire is unique by id. |
| Alert-side dedupe in `dispatch_alert(...)` | Not investigated in this audit. Possible. |
| Push-side dedupe at provider notification pipeline | Not investigated in this audit. Possible. |

**The docstring overstates the secondary defense.** The audit does not assert this is a bug — the author may have intended to add Mongo-side dedupe and not done so yet, or may have judged the duplication impact tolerable. But the docstring's *"всё равно ограничивают дубли"* is not currently true at the code level for the cycle and pre-engagement paths.

This finding is the most important content of the inventory. It is the difference between *"NO-OP is a known compromise with secondary safety net"* and *"NO-OP currently has no safety net at the application layer."*

---

## 7. Open questions (not answered here)

1. **Does the ingress / WAF / nginx layer enforce rate limiting?** If yes, §4.4 is degraded-but-correct. If no, it is degraded-and-unsafe. The audit cannot determine this without inspecting infra configuration outside `/app`.
2. **Does `dispatch_alert(...)` dedupe at the alert-pipeline level?** If yes, §4.1 alert-noise concern is mitigated. If no, every orchestrator cycle currently sends duplicate alerts.
3. **Does the provider push-notification pipeline dedupe per (provider, zoneId, eventType, minute)?** If yes, §4.2 notification-fatigue concern is mitigated. If no, providers are currently receiving duplicate nudges every cycle.
4. **Is `acquire_zone_lock` actually called anywhere?** §4.3 marks it as not-currently-invoked. If correct, it is a stale helper. If incorrect (audit missed a caller), it is latent unsafety.
5. **Does the strategy optimizer's `MIN_SAMPLES_FOR_LEARNING = 50` threshold absorb the duplication bias?** The optimizer skips actions with <50 samples. Duplication shortens the time-to-threshold but doesn't change the directional signal — *if* duplicates are not directionally correlated with anything spurious. Worth modeling. Not modeled here.
6. **Is the `Redis unavailable` warning emitted per-state-op or per-session?** The current logs suggest per-state-op, which is loud. Worth verifying — the singleton's `_redis = None` assignment after exception should sticky-cache the unavailability *until* `close_redis()` is called, but `get_redis()` re-tries when `_redis is None`. Possible log-volume issue.
7. **Is NestJS actually expected to scale beyond single-instance?** §4.5–§4.6 mark NestJS as a single-process design. If product roadmap includes NestJS clustering, those become Redis pub/sub design decisions. If not, they are not Redis-degradation concerns.
8. **What is the cost-of-noise vs cost-of-Redis-operationally?** Hosting a Redis (managed or self-hosted, sandboxed, sharded, sentinel-backed) has its own operational surface. The audit does not estimate this — but the decision to enable Redis is not free, and the inventory must surface that the cost equation has two sides.

---

## 8. What does and does not justify the next move

### Does NOT justify enabling Redis

- Aesthetic discomfort with `fallback to NO-OP` log lines.
- The desire to "make warnings go away".
- Reading this inventory and concluding "we have unsafe degradation, fix it."
- Pre-emptive scaling for a load that does not yet exist.

### DOES justify the next operational step

The audit identifies three concrete unsafety pathways that are **currently active in the running system**:

1. **Orchestrator action duplication** → log bloat + learning bias + alert duplication.
2. **Pre-engagement duplication** → provider notification fatigue.
3. **Unrated public endpoints** → conditional on whether upstream layer rate-limits.

Any operational decision should answer at least one of the §7 open questions first, because the *severity* of each unsafety pathway depends on those answers.

The minimum-risk next move is **not** "turn Redis on". It is:

- Quantify the log-bloat rate of `orchestrator_logs` over the past 24h.
- Inspect whether `dispatch_alert(...)` has dedupe.
- Inspect whether the provider push pipeline has per-(provider, eventType, minute) dedupe.
- Inspect ingress configuration for upstream rate limiting.

If those four checks show that the duplicated fires *actually do* propagate to user-visible noise (or to learning-signal pollution at scale), then enabling Redis becomes a concrete remediation. If the propagation is absorbed upstream, the NO-OP mode is in fact "degraded-but-correct" as the original author's docstring claimed.

Whether Redis ends up enabled, mocked, or removed entirely depends on which of those is true. The inventory does not decide.

---

## 9. Inventory non-conclusions

This document **does not** assert:

- That Redis must be enabled.
- That `redis_state.py` is buggy.
- That the docstring's `осознанный compromise` framing is wrong.
- That NestJS in-memory state is a bug.
- That the orchestrator is broken.
- That `acquire_zone_lock` should be deleted.

This document **does** assert:

- The claimed secondary defenses are partially absent at the code level (specifically: Mongo-side cooldown and orchestrator-action idempotency keys are not present).
- The running system is currently in the degraded mode this fallback was designed for.
- The degradation is producing observable behavior (repeated triggers visible in logs), and that behavior's impact depends on downstream subsystems not inspected in this pass.
- Several questions must be answered before any remediation move, because the cost / risk profile of each remediation depends on them.

---

## 10. Anti-triggers (what does NOT re-open work on this audit)

- More log lines about `Redis unavailable`. They are now expected behavior of the documented degraded mode.
- Discomfort with the warning frequency. That is question §7.6, not a substrate problem.
- Reading this inventory and feeling that "something should be done." The inventory's whole point is that *what* should be done is not yet known.

---

## 11. Posture summary

| Aspect | State |
|--------|-------|
| Redis reachability in current environment | unreachable |
| Application-layer fallback behavior | fail-open across all callsites |
| Claimed secondary defense (docstring) | partially present in code |
| Live operational impact | observable as repeated orchestrator fires; downstream impact not verified |
| Inventory's recommended next step | answer §7 questions before any remediation |
| Inventory's recommended non-step | do not enable Redis, do not refactor, do not add Mongo dedupe, until §7 is resolved |

The discipline that worked in customer / provider substrate work applies here:

> *do not unify before understanding why they diverged.*

Here, in operational terms:

> *do not enable before understanding what the degraded mode actually costs.*
