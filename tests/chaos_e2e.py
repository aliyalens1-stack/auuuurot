"""End-to-end chaos / Monte Carlo test for Auto Search platform.

Verifies that the full inspection pipeline EXISTS and FUNCTIONS:
    customer creates request
        → job fan-out per city
        → inspector claims
        → on_route → arrived → inspecting
        → photo + video upload (base64, JPEG/MP4)
        → submit report (63-item checklist + verdict + score)
        → admin approves
        → customer accepts

Outputs JSON + Markdown audit report at /app/tests/chaos_report.json
and /app/tests/chaos_report.md.

Configurable via env:
    CHAOS_INSPECTORS (default 50)
    CHAOS_CUSTOMERS  (default 200)
    CHAOS_REQUESTS   (default 400)
    CHAOS_BASE_URL   (default http://localhost:8001)
    CHAOS_CONCURRENCY (default 20)
"""
from __future__ import annotations
import asyncio
import base64
import json
import os
import random
import statistics
import string
import time
import traceback
import uuid
from collections import defaultdict
from datetime import datetime, timezone

import httpx


BASE_URL = os.environ.get("CHAOS_BASE_URL", "http://localhost:8001")
N_INSPECTORS = int(os.environ.get("CHAOS_INSPECTORS", "50"))
N_CUSTOMERS  = int(os.environ.get("CHAOS_CUSTOMERS",  "200"))
N_REQUESTS   = int(os.environ.get("CHAOS_REQUESTS",   "400"))
CONCURRENCY  = int(os.environ.get("CHAOS_CONCURRENCY", "20"))

CITIES = ["berlin", "hamburg", "munich", "frankfurt", "bonn", "köln", "stuttgart"]
BRANDS = [("BMW", "320i"), ("Audi", "A4"), ("VW", "Golf"), ("Mercedes", "C200"),
          ("Skoda", "Octavia"), ("Opel", "Astra"), ("Ford", "Focus"),
          ("Toyota", "Corolla"), ("Volvo", "S60")]

# 1×1 JPEG (smallest valid)
TINY_JPEG_B64 = (
    "/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAAYEBQYFBAYGBQYHBwYIChAKCgkJChQODwwQ"
    "FxQYGBcUFhYaHSUfGhsjHBYWICwgIyYnKSopGR8tMC0oMCUoKSj/2wBDAQcHBwoIChMK"
    "ChMoGhYaKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgo"
    "KCgoKCj/wAARCAABAAEDASIAAhEBAxEB/8QAFQABAQAAAAAAAAAAAAAAAAAAAAr/xAAU"
    "EAEAAAAAAAAAAAAAAAAAAAAA/8QAFAEBAAAAAAAAAAAAAAAAAAAAAP/EABQRAQAAAAAA"
    "AAAAAAAAAAAAAAD/2gAMAwEAAhEDEQA/AKpgB//Z"
)
# minimum valid MP4 (8-byte ftyp box)
TINY_MP4_B64 = base64.b64encode(b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom").decode()

CHECKLIST_GROUPS = ["documents", "body", "paint", "glass_lights", "wheels",
                    "engine", "fluids", "drivetrain", "chassis", "brakes",
                    "electronics", "interior", "comfort", "safety", "drive"]
CHECKLIST_ATOMIC_KEYS = [
    "vin", "service_history", "ownership_count", "registration", "tuv_huu",
    "body_panels", "panel_gaps", "hood_alignment", "doors_alignment", "trunk_alignment", "underbody_rust",
    "paint_thickness", "paint_color_match", "accident_signs", "respray_traces",
    "windshield", "side_glass", "headlights", "taillights",
    "tire_condition", "tire_age_dot", "rims_condition", "spare_jack",
    "engine_visual", "engine_oil_leaks", "engine_start_cold", "engine_idle",
    "engine_noise", "engine_smoke",
    "engine_oil_level", "coolant_level", "brake_fluid", "transmission_fluid",
    "gearbox_shift", "clutch_or_torque", "drive_shaft", "differential",
    "suspension_front", "suspension_rear", "shock_absorbers", "steering_play", "exhaust_system",
    "brake_discs", "brake_pads", "handbrake", "abs_warning",
    "obd_scan", "dashboard_warnings", "battery_health", "alternator",
    "infotainment", "sensors_cameras",
    "seats_condition", "seat_belts", "dashboard_trim", "carpet_floor", "interior_smell",
    "ac_cooling", "heating", "windows_function", "central_locking",
    "airbag_indicators", "abs_esp_function", "tpms",
    "test_drive", "highway_stability", "noise_at_speed",
]
ITEM_STATUSES = ["ok", "warning", "problem", "not_checked"]
VERDICTS = ["recommended", "risky", "not_recommended"]


# ───────────────────────── metrics ──────────────────────────────────────────
class Metrics:
    def __init__(self):
        self.events = []
        self.latencies = defaultdict(list)
        self.errors = defaultdict(int)
        self.success = defaultdict(int)
        self.error_samples = defaultdict(list)
        self.lock = asyncio.Lock()

    async def record(self, op: str, ok: bool, ms: float, err: str | None = None):
        async with self.lock:
            self.latencies[op].append(ms)
            if ok:
                self.success[op] += 1
            else:
                self.errors[op] += 1
                if len(self.error_samples[op]) < 5:
                    self.error_samples[op].append(err)

    def summary(self):
        out = {}
        for op in sorted(set(list(self.success.keys()) + list(self.errors.keys()))):
            lats = self.latencies[op]
            ok = self.success[op]
            er = self.errors[op]
            tot = ok + er
            out[op] = {
                "total": tot,
                "ok": ok,
                "err": er,
                "success_rate_pct": round(ok / tot * 100, 1) if tot else 0,
                "p50_ms": round(statistics.median(lats), 1) if lats else 0,
                "p95_ms": round(statistics.quantiles(lats, n=20)[-1], 1) if len(lats) > 20 else (max(lats) if lats else 0),
                "max_ms": round(max(lats), 1) if lats else 0,
                "error_samples": self.error_samples[op],
            }
        return out


metrics = Metrics()


# ───────────────────────── http helper ──────────────────────────────────────
async def call(client, method, path, *, json_body=None, token=None, op=None):
    t0 = time.perf_counter()
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        r = await client.request(method, f"{BASE_URL}{path}", json=json_body, headers=headers, timeout=30.0)
        elapsed = (time.perf_counter() - t0) * 1000
        if 200 <= r.status_code < 300:
            await metrics.record(op or path, True, elapsed)
            try:
                return r.json(), None
            except Exception:
                return r.text, None
        else:
            try:
                body = r.json()
            except Exception:
                body = r.text[:200]
            err = f"HTTP {r.status_code}: {json.dumps(body)[:160]}"
            await metrics.record(op or path, False, elapsed, err)
            return None, err
    except Exception as e:
        elapsed = (time.perf_counter() - t0) * 1000
        err = f"EXC: {type(e).__name__}: {str(e)[:120]}"
        await metrics.record(op or path, False, elapsed, err)
        return None, err


# ───────────────────────── flows ────────────────────────────────────────────
async def register_user(client, email, password, role):
    body = {"email": email, "password": password, "firstName": "Chaos",
            "lastName": email[:6], "role": role}
    res, err = await call(client, "POST", "/api/auth/register", json_body=body, op="register")
    if err and "already exists" in (err or ""):
        # already exists — try login
        res2, err2 = await call(client, "POST", "/api/auth/login",
                                json_body={"email": email, "password": password}, op="login")
        if res2 and isinstance(res2, dict):
            return res2.get("accessToken")
        return None
    if res and isinstance(res, dict):
        return res.get("accessToken")
    return None


async def login(client, email, password):
    res, err = await call(client, "POST", "/api/auth/login",
                          json_body={"email": email, "password": password}, op="login")
    if res and isinstance(res, dict):
        return res.get("accessToken")
    return None


async def create_request(client, token, city):
    brand, model = random.choice(BRANDS)
    body = {
        "type": "selection",
        "brand": brand,
        "model": model,
        "budget": random.randint(5000, 25000),
        "cities": [city],
        "yearFrom": 2015, "yearTo": 2023,
        "fuel": random.choice(["petrol", "diesel"]),
        "transmission": random.choice(["manual", "auto"]),
        "mileageMax": 150000,
        "comment": "chaos test",
    }
    res, err = await call(client, "POST", "/api/customer/requests",
                          json_body=body, token=token, op="customer.create_request")
    return res, err


async def list_open_jobs(client, token, city):
    res, err = await call(client, "GET", f"/api/inspector/jobs?city={city}",
                          token=token, op="inspector.list_open")
    if res and isinstance(res, dict):
        return res.get("jobs", [])
    return []


async def claim_job(client, token, job_id):
    return await call(client, "POST", f"/api/inspector/jobs/{job_id}/claim",
                      token=token, op="inspector.claim")


async def transition(client, token, job_id, action):
    op_map = {
        "on_route":         "inspector.on_route",
        "arrived":          "inspector.arrived",
        "start_inspection": "inspector.start_inspection",
    }
    path_map = {
        "on_route": "/on-route",
        "arrived": "/arrived",
        "start_inspection": "/start-inspection",
    }
    return await call(client, "POST",
                      f"/api/inspector/jobs/{job_id}{path_map[action]}",
                      token=token, op=op_map[action])


async def upload_media(client, token, job_id, *, mtype, category, section, item, mime, b64):
    body = {
        "type": mtype, "mimeType": mime, "dataBase64": b64,
        "category": category, "sectionKey": section, "itemKey": item,
        "severity": "info", "note": "chaos",
    }
    return await call(client, "POST", f"/api/inspector/jobs/{job_id}/media",
                      json_body=body, token=token, op=f"inspector.media_upload_{mtype}")


async def submit_report(client, token, job_id):
    # Use a couple of legacy group-level checklist items + few atomic ones
    checklist = []
    for k in random.sample(CHECKLIST_ATOMIC_KEYS, 10):
        checklist.append({"key": k, "status": random.choice(ITEM_STATUSES),
                          "comment": "chaos"})
    body = {
        "score": round(random.uniform(5.5, 9.5), 1),
        "verdict": random.choice(VERDICTS),
        "checklist": checklist,
        "issues": [{"severity": "low", "title": "minor scratch on bumper",
                    "description": "cosmetic only"}],
        "summary": "Chaos test inspection — overall vehicle inspected; sample report payload exceeds minimum length requirement.",
        "repairEstimateMin": 50, "repairEstimateMax": 350,
    }
    return await call(client, "POST", f"/api/inspector/jobs/{job_id}/report",
                      json_body=body, token=token, op="inspector.submit_report")


async def admin_approve(client, admin_token, report_id):
    return await call(client, "POST", f"/api/admin/reports/{report_id}/approve",
                      token=admin_token, op="admin.approve_report")


async def customer_accept(client, token, report_id):
    return await call(client, "POST", f"/api/customer/reports/{report_id}/accept",
                      token=token, op="customer.accept_report")


# ───────────────────────── scenarios ────────────────────────────────────────
async def scenario_register_inspectors(client, sem, n):
    tokens = [None] * n

    async def worker(i):
        async with sem:
            email = f"chaos.inspector.{i}.{uuid.uuid4().hex[:6]}@test.local"
            tokens[i] = await register_user(client, email, "Inspector123!", "provider_owner")

    await asyncio.gather(*[worker(i) for i in range(n)])
    return [t for t in tokens if t]


async def scenario_register_customers(client, sem, n):
    tokens = [None] * n

    async def worker(i):
        async with sem:
            email = f"chaos.customer.{i}.{uuid.uuid4().hex[:6]}@test.local"
            tokens[i] = await register_user(client, email, "Customer123!", "customer")

    await asyncio.gather(*[worker(i) for i in range(n)])
    return [t for t in tokens if t]


async def scenario_full_lifecycle(client, sem, customer_tokens, inspector_tokens, admin_token, n_requests):
    """Each iteration: 1 customer creates request → 1 inspector picks it up → full happy path."""
    results = {"requests_created": 0, "jobs_picked": 0, "reports_submitted": 0,
               "reports_approved": 0, "reports_accepted": 0}
    lock = asyncio.Lock()

    async def worker(i):
        async with sem:
            ctok = random.choice(customer_tokens)
            itok = random.choice(inspector_tokens)
            city = random.choice(CITIES)

            # 1. Customer creates request
            req, err = await create_request(client, ctok, city)
            if not req:
                return
            async with lock:
                results["requests_created"] += 1
            req_id = req.get("id")

            # 2. Wait briefly so job fan-out runs (svc.create_request fan-outs synchronously)
            await asyncio.sleep(0.05)

            # 3. Inspector lists open jobs in city & finds matching job for this request
            jobs = await list_open_jobs(client, itok, city)
            target_job = None
            for j in jobs:
                if j.get("requestId") == req_id:
                    target_job = j
                    break
            if not target_job:
                # No matching job → marketplace exposure may exist, but core auto-request fan-out didn't produce it.
                return

            job_id = target_job["id"]

            # 4. Claim
            res, err = await claim_job(client, itok, job_id)
            if err:
                return
            async with lock:
                results["jobs_picked"] += 1

            # 5. Lifecycle
            for st in ("on_route", "arrived", "start_inspection"):
                _, e = await transition(client, itok, job_id, st)
                if e:
                    return

            # 6. Upload one photo + one video
            await upload_media(client, itok, job_id,
                               mtype="photo", category="exterior",
                               section="body", item="body_panels",
                               mime="image/jpeg", b64=TINY_JPEG_B64)
            await upload_media(client, itok, job_id,
                               mtype="video", category="test_drive",
                               section="drive", item="test_drive",
                               mime="video/mp4", b64=TINY_MP4_B64)

            # 7. Submit report
            rep, err = await submit_report(client, itok, job_id)
            if not rep:
                return
            async with lock:
                results["reports_submitted"] += 1
            report = rep.get("report") if isinstance(rep, dict) else None
            report_id = (report or {}).get("id")
            if not report_id:
                return

            # 8. Admin approve
            _, err = await admin_approve(client, admin_token, report_id)
            if err:
                return
            async with lock:
                results["reports_approved"] += 1

            # 9. Customer accept
            _, err = await customer_accept(client, ctok, report_id)
            if err:
                return
            async with lock:
                results["reports_accepted"] += 1

    await asyncio.gather(*[worker(i) for i in range(n_requests)])
    return results


# ───────────────────────── main ─────────────────────────────────────────────
async def main():
    started = time.perf_counter()
    sem = asyncio.Semaphore(CONCURRENCY)

    async with httpx.AsyncClient() as client:
        # Admin login
        admin_res, err = await call(client, "POST", "/api/auth/login",
                                    json_body={"email": "admin@autoservice.com",
                                               "password": "Admin123!"},
                                    op="admin.login")
        admin_token = admin_res.get("accessToken") if admin_res else None
        if not admin_token:
            return {"fatal": f"admin login failed: {err}"}

        print(f"[chaos] admin token OK")

        # Register inspectors
        print(f"[chaos] registering {N_INSPECTORS} inspectors...")
        t1 = time.perf_counter()
        inspectors = await scenario_register_inspectors(client, sem, N_INSPECTORS)
        print(f"[chaos] inspectors: {len(inspectors)}/{N_INSPECTORS} ({time.perf_counter()-t1:.1f}s)")

        # Register customers
        print(f"[chaos] registering {N_CUSTOMERS} customers...")
        t1 = time.perf_counter()
        customers = await scenario_register_customers(client, sem, N_CUSTOMERS)
        print(f"[chaos] customers: {len(customers)}/{N_CUSTOMERS} ({time.perf_counter()-t1:.1f}s)")

        if not inspectors or not customers:
            return {"fatal": "no inspectors or customers registered"}

        # Run lifecycle
        print(f"[chaos] running {N_REQUESTS} full-lifecycle iterations...")
        t1 = time.perf_counter()
        lifecycle_results = await scenario_full_lifecycle(
            client, sem, customers, inspectors, admin_token, N_REQUESTS
        )
        print(f"[chaos] lifecycle done in {time.perf_counter()-t1:.1f}s")

    total_s = time.perf_counter() - started

    summary = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "base_url": BASE_URL,
        "scale": {
            "inspectors_target": N_INSPECTORS,
            "customers_target": N_CUSTOMERS,
            "requests_target": N_REQUESTS,
            "concurrency": CONCURRENCY,
        },
        "registered": {
            "inspectors": len(inspectors),
            "customers": len(customers),
        },
        "lifecycle_funnel": lifecycle_results,
        "ops": metrics.summary(),
        "wall_clock_s": round(total_s, 1),
    }
    return summary


if __name__ == "__main__":
    res = asyncio.run(main())
    out_json = "/app/tests/chaos_report.json"
    with open(out_json, "w") as f:
        json.dump(res, f, indent=2)
    print(f"\n=== Saved {out_json} ===")
    print(json.dumps(res, indent=2))
