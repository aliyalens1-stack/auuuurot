"""Mega Chaos — full pipeline at 3000 inspectors × 50000 customers scale.

Pre-condition: chaos_seed.py already populated `users` + `accounts` +
`account_capabilities` collections via Motor batch inserts.

Per request the user wants the focus on:
  * Package purchase (mock-complete simulated checkout)
  * Inspection / expertise
  * Cards (checklist items, per-item media)
  * Photos / video captures
  * Score
  * Approve / accept

Flow per iteration:
  1. Login customer
  2. GET /api/packages → list
  3. POST /api/payments/packages/checkout (provider=paypal — mock-friendly)
  4. POST /api/payments/packages/mock-complete/{paymentId} → credits granted
  5. GET /api/customer/credits → balance > 0
  6. POST /api/customer/requests (selection)
  7. login inspector → /api/inspector/jobs?city=… → claim
  8. Full lifecycle on_route → arrived → start-inspection
  9. Upload 5 photos + 1 video across various checklist items
  10. POST /api/inspector/jobs/{id}/report (full 63-item checklist + verdict + score)
  11. admin POST /api/admin/reports/{id}/approve
  12. customer POST /api/customer/reports/{id}/accept
  13. GET /api/customer/credits (verify credit consumed)

Configurable via env:
  MEGA_REQUESTS    (default 3000)
  MEGA_CONCURRENCY (default 60)
  MEGA_BASE_URL    (default http://localhost:8001)
"""
from __future__ import annotations
import asyncio
import json
import os
import random
import statistics
import time
from collections import defaultdict
from datetime import datetime, timezone

import httpx


BASE_URL = os.environ.get("MEGA_BASE_URL", "http://localhost:8001")
N_REQUESTS = int(os.environ.get("MEGA_REQUESTS", "3000"))
CONCURRENCY = int(os.environ.get("MEGA_CONCURRENCY", "60"))
PASSWORD = "Chaos123!"

CITIES = ["berlin", "hamburg", "munich", "frankfurt", "bonn"]
BRANDS = [("BMW", "320i"), ("Audi", "A4"), ("VW", "Golf"), ("Mercedes", "C200"),
          ("Skoda", "Octavia"), ("Opel", "Astra"), ("Ford", "Focus"),
          ("Toyota", "Corolla"), ("Volvo", "S60"), ("Renault", "Megane")]

# Tiny valid JPEG
TINY_JPEG_B64 = (
    "/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAAYEBQYFBAYGBQYHBwYIChAKCgkJChQODwwQ"
    "FxQYGBcUFhYaHSUfGhsjHBYWICwgIyYnKSopGR8tMC0oMCUoKSj/2wBDAQcHBwoIChMK"
    "ChMoGhYaKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgo"
    "KCgoKCj/wAARCAABAAEDASIAAhEBAxEB/8QAFQABAQAAAAAAAAAAAAAAAAAAAAr/xAAU"
    "EAEAAAAAAAAAAAAAAAAAAAAA/8QAFAEBAAAAAAAAAAAAAAAAAAAAAP/EABQRAQAAAAAA"
    "AAAAAAAAAAAAAAD/2gAMAwEAAhEDEQA/AKpgB//Z"
)
import base64 as _b64
TINY_MP4_B64 = _b64.b64encode(b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom").decode()


# ALL 63 atomic checklist keys with their sections
CHECKLIST_PLAN = [
    # (section, item)
    ("documents", "vin"), ("documents", "service_history"),
    ("documents", "ownership_count"), ("documents", "registration"),
    ("documents", "tuv_huu"),
    ("body", "body_panels"), ("body", "panel_gaps"),
    ("body", "hood_alignment"), ("body", "doors_alignment"),
    ("body", "trunk_alignment"), ("body", "underbody_rust"),
    ("paint", "paint_thickness"), ("paint", "paint_color_match"),
    ("paint", "accident_signs"), ("paint", "respray_traces"),
    ("glass_lights", "windshield"), ("glass_lights", "side_glass"),
    ("glass_lights", "headlights"), ("glass_lights", "taillights"),
    ("wheels", "tire_condition"), ("wheels", "tire_age_dot"),
    ("wheels", "rims_condition"), ("wheels", "spare_jack"),
    ("engine", "engine_visual"), ("engine", "engine_oil_leaks"),
    ("engine", "engine_start_cold"), ("engine", "engine_idle"),
    ("engine", "engine_noise"), ("engine", "engine_smoke"),
    ("fluids", "engine_oil_level"), ("fluids", "coolant_level"),
    ("fluids", "brake_fluid"), ("fluids", "transmission_fluid"),
    ("drivetrain", "gearbox_shift"), ("drivetrain", "clutch_or_torque"),
    ("drivetrain", "drive_shaft"), ("drivetrain", "differential"),
    ("chassis", "suspension_front"), ("chassis", "suspension_rear"),
    ("chassis", "shock_absorbers"), ("chassis", "steering_play"),
    ("chassis", "exhaust_system"),
    ("brakes", "brake_discs"), ("brakes", "brake_pads"),
    ("brakes", "handbrake"), ("brakes", "abs_warning"),
    ("electronics", "obd_scan"), ("electronics", "dashboard_warnings"),
    ("electronics", "battery_health"), ("electronics", "alternator"),
    ("electronics", "infotainment"), ("electronics", "sensors_cameras"),
    ("interior", "seats_condition"), ("interior", "seat_belts"),
    ("interior", "dashboard_trim"), ("interior", "carpet_floor"),
    ("interior", "interior_smell"),
    ("comfort", "ac_cooling"), ("comfort", "heating"),
    ("comfort", "windows_function"), ("comfort", "central_locking"),
    ("safety", "airbag_indicators"), ("safety", "abs_esp_function"),
    ("safety", "tpms"),
    ("drive", "test_drive"), ("drive", "highway_stability"),
    ("drive", "noise_at_speed"),
]
ITEM_STATUSES = ["ok", "warning", "problem", "not_checked"]
VERDICTS = ["recommended", "risky", "not_recommended"]


# ─────────────────────── metrics ──────────────────────────────────────
class Metrics:
    def __init__(self):
        self.lat = defaultdict(list)
        self.ok = defaultdict(int)
        self.er = defaultdict(int)
        self.samples = defaultdict(list)
        self.lock = asyncio.Lock()

    async def add(self, op, success, ms, err=None):
        async with self.lock:
            self.lat[op].append(ms)
            if success:
                self.ok[op] += 1
            else:
                self.er[op] += 1
                if len(self.samples[op]) < 3:
                    self.samples[op].append(err)

    def summary(self):
        out = {}
        for op in sorted(set(self.ok.keys()) | set(self.er.keys())):
            lats = sorted(self.lat[op])
            ok = self.ok[op]
            er = self.er[op]
            tot = ok + er
            p50 = lats[len(lats)//2] if lats else 0
            p95 = lats[int(len(lats)*0.95)] if len(lats) > 1 else (lats[0] if lats else 0)
            p99 = lats[int(len(lats)*0.99)] if len(lats) > 100 else p95
            out[op] = {
                "total": tot, "ok": ok, "err": er,
                "rate_pct": round(ok / tot * 100, 1) if tot else 0,
                "p50_ms": round(p50, 1), "p95_ms": round(p95, 1),
                "p99_ms": round(p99, 1),
                "max_ms": round(max(lats), 1) if lats else 0,
                "samples": self.samples[op],
            }
        return out


metrics = Metrics()


async def call(client, method, path, *, body=None, token=None, op=None, timeout=30.0):
    t = time.perf_counter()
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        r = await client.request(method, f"{BASE_URL}{path}", json=body,
                                 headers=headers, timeout=timeout)
        ms = (time.perf_counter() - t) * 1000
        if 200 <= r.status_code < 300:
            await metrics.add(op or path, True, ms)
            try:
                return r.json(), None
            except Exception:
                return r.text, None
        try:
            err_body = json.dumps(r.json())[:140]
        except Exception:
            err_body = r.text[:140]
        await metrics.add(op or path, False, ms, f"HTTP {r.status_code}: {err_body}")
        return None, f"HTTP {r.status_code}"
    except Exception as e:
        ms = (time.perf_counter() - t) * 1000
        await metrics.add(op or path, False, ms, f"EXC: {type(e).__name__}")
        return None, str(e)


# ─────────────────────── flows ────────────────────────────────────────
async def login(client, email):
    res, _ = await call(client, "POST", "/api/auth/login",
                        body={"email": email, "password": PASSWORD},
                        op="auth.login")
    return res.get("accessToken") if res else None


async def list_packages(client):
    res, _ = await call(client, "GET", "/api/packages", op="packages.list")
    return res or []


async def checkout_and_complete(client, customer_token, package_id):
    """Use PayPal provider → mock-complete (no real Stripe call)."""
    res, err = await call(client, "POST", "/api/payments/packages/checkout",
                          body={"packageId": package_id, "provider": "paypal",
                                "origin": "http://chaos.local"},
                          token=customer_token, op="packages.checkout")
    if not res:
        return None
    payment_id = res.get("paymentId")
    if not payment_id:
        return None
    # mock-complete
    r2, err2 = await call(client, "POST",
                          f"/api/payments/packages/mock-complete/{payment_id}",
                          op="packages.mock_complete")
    return r2


async def get_credits(client, customer_token):
    res, _ = await call(client, "GET", "/api/customer/credits",
                        token=customer_token, op="packages.get_credits")
    return res


async def create_request(client, customer_token, city):
    brand, model = random.choice(BRANDS)
    body = {
        "type": "selection",
        "brand": brand, "model": model,
        "budget": random.randint(5000, 30000),
        "cities": [city],
        "yearFrom": 2014, "yearTo": 2024,
        "fuel": random.choice(["petrol", "diesel"]),
        "transmission": random.choice(["manual", "auto"]),
        "mileageMax": 180000,
        "comment": f"chaos {brand} {model}",
    }
    res, err = await call(client, "POST", "/api/customer/requests",
                          body=body, token=customer_token,
                          op="customer.create_request")
    return res


async def list_open(client, ins_token, city):
    res, _ = await call(client, "GET", f"/api/inspector/jobs?city={city}",
                        token=ins_token, op="inspector.list_open")
    return (res or {}).get("jobs", [])


async def claim(client, ins_token, jid):
    return await call(client, "POST", f"/api/inspector/jobs/{jid}/claim",
                      token=ins_token, op="inspector.claim")


async def lifecycle(client, ins_token, jid):
    for ep, op in (("on-route", "inspector.on_route"),
                   ("arrived", "inspector.arrived"),
                   ("start-inspection", "inspector.start_inspection")):
        _, err = await call(client, "POST", f"/api/inspector/jobs/{jid}/{ep}",
                            token=ins_token, op=op)
        if err:
            return False
    return True


async def upload_media(client, ins_token, jid, *, mtype, section, item, mime, b64, category):
    body = {
        "type": mtype, "mimeType": mime, "dataBase64": b64,
        "category": category, "sectionKey": section, "itemKey": item,
        "severity": "info", "note": f"chaos {section}/{item}",
    }
    return await call(client, "POST", f"/api/inspector/jobs/{jid}/media",
                      body=body, token=ins_token,
                      op=f"inspector.media_{mtype}")


async def submit_report(client, ins_token, jid):
    # Build COMPLETE 63-item checklist (full expertise)
    checklist = []
    for section, item in CHECKLIST_PLAN:
        # Weight: 70% ok, 20% warning, 8% problem, 2% not_checked
        roll = random.random()
        st = "ok" if roll < 0.70 else ("warning" if roll < 0.90 else
                                       ("problem" if roll < 0.98 else "not_checked"))
        checklist.append({"key": item, "status": st,
                          "comment": "auto" if st != "ok" else None})

    # Score: derive from problem count
    problems = sum(1 for c in checklist if c["status"] == "problem")
    warnings = sum(1 for c in checklist if c["status"] == "warning")
    score = max(1.0, min(10.0, 10.0 - problems * 0.8 - warnings * 0.15))
    if score >= 8.0:
        verdict = "recommended"
    elif score >= 5.5:
        verdict = "risky"
    else:
        verdict = "not_recommended"

    issues = []
    for c in checklist[:5]:
        if c["status"] in ("warning", "problem"):
            issues.append({
                "severity": "high" if c["status"] == "problem" else "medium",
                "title": f"Issue at {c['key']}",
                "description": f"Detected {c['status']} on {c['key']} during inspection.",
            })

    body = {
        "score": round(score, 1), "verdict": verdict,
        "checklist": checklist, "issues": issues,
        "summary": f"Chaos mega inspection. Problems: {problems}, warnings: {warnings}. "
                   f"Verdict: {verdict}. Score: {round(score,1)}.",
        "repairEstimateMin": problems * 100, "repairEstimateMax": problems * 800,
    }
    return await call(client, "POST", f"/api/inspector/jobs/{jid}/report",
                      body=body, token=ins_token,
                      op="inspector.submit_report")


# ─────────────────────── workers ──────────────────────────────────────
async def one_iteration(client, customer_email, inspector_email, admin_token, sem):
    async with sem:
        try:
            # 1. customer login + buy package + create request
            ctok = await login(client, customer_email)
            if not ctok:
                return "no_customer_token"

            # buy a random package via mock checkout
            pkg = random.choice(["single", "bundle_3", "bundle_5"])
            ok = await checkout_and_complete(client, ctok, pkg)
            if not ok:
                return "checkout_failed"

            credits_before = await get_credits(client, ctok)
            if not credits_before or credits_before.get("available", 0) < 1:
                return "no_credits"

            city = random.choice(CITIES)
            req = await create_request(client, ctok, city)
            if not req:
                return "request_failed"
            req_id = req["id"]

            await asyncio.sleep(0.05)

            # 2. inspector login + find + claim
            itok = await login(client, inspector_email)
            if not itok:
                return "no_inspector_token"

            jobs = await list_open(client, itok, city)
            target = next((j for j in jobs if j.get("requestId") == req_id), None)
            if not target:
                return "no_matching_job"
            jid = target["id"]

            r, err = await claim(client, itok, jid)
            if err:
                return "claim_failed"

            # 3. lifecycle
            ok = await lifecycle(client, itok, jid)
            if not ok:
                return "lifecycle_failed"

            # 4. upload media — pick 5 random checklist items + 1 video
            picks = random.sample(CHECKLIST_PLAN, 5)
            for section, item in picks:
                category = section if section in {"exterior", "interior", "engine",
                                                  "documents", "damage"} else "other"
                await upload_media(client, itok, jid,
                                   mtype="photo", section=section, item=item,
                                   mime="image/jpeg", b64=TINY_JPEG_B64, category=category)
            await upload_media(client, itok, jid,
                               mtype="video", section="drive", item="test_drive",
                               mime="video/mp4", b64=TINY_MP4_B64, category="test_drive")

            # 5. submit full 63-item report
            rep, err = await submit_report(client, itok, jid)
            if not rep:
                return "report_failed"
            report_id = (rep.get("report") or {}).get("id")
            if not report_id:
                return "no_report_id"

            # 6. admin approve
            _, err = await call(client, "POST",
                                f"/api/admin/reports/{report_id}/approve",
                                token=admin_token, op="admin.approve")
            if err:
                return "approve_failed"

            # 7. customer accept
            _, err = await call(client, "POST",
                                f"/api/customer/reports/{report_id}/accept",
                                token=ctok, op="customer.accept")
            if err:
                return "accept_failed"

            # 8. verify credit was consumed
            credits_after = await get_credits(client, ctok)
            consumed = (credits_before["available"] - (credits_after or {}).get("available", 0))

            return "ok" if consumed >= 1 else "ok_no_credit_change"

        except Exception as e:
            return f"exc:{type(e).__name__}"


async def main():
    # Read seeded emails
    insp_emails = open("/app/tests/chaos_inspector_ids.txt").read().splitlines()
    cust_emails = open("/app/tests/chaos_customer_ids.txt").read().splitlines()
    if not insp_emails or not cust_emails:
        print("Run chaos_seed.py first."); return

    sem = asyncio.Semaphore(CONCURRENCY)

    async with httpx.AsyncClient(limits=httpx.Limits(max_connections=200, max_keepalive_connections=80)) as client:
        admin = await login(client, "admin@autoservice.com")
        if not admin:
            # admin uses different password from chaos pool — login directly
            r = await client.post(f"{BASE_URL}/api/auth/login",
                                  json={"email": "admin@autoservice.com",
                                        "password": "Admin123!"})
            admin = r.json().get("accessToken") if r.status_code == 200 else None
        if not admin:
            print("ADMIN LOGIN FAILED"); return
        print(f"[mega] admin OK, customers={len(cust_emails)}, inspectors={len(insp_emails)}")
        print(f"[mega] iterations={N_REQUESTS}, concurrency={CONCURRENCY}")

        t0 = time.perf_counter()
        outcomes = defaultdict(int)

        async def worker(i):
            cust = random.choice(cust_emails)
            ins = random.choice(insp_emails)
            res = await one_iteration(client, cust, ins, admin, sem)
            outcomes[res] += 1

        # Progress reporter
        async def report_progress():
            last = 0
            while True:
                await asyncio.sleep(15)
                total = sum(outcomes.values())
                if total == last:
                    if total >= N_REQUESTS:
                        break
                    continue
                last = total
                print(f"[mega]   progress: {total}/{N_REQUESTS}  outcomes={dict(outcomes)}")

        prog_task = asyncio.create_task(report_progress())

        await asyncio.gather(*[worker(i) for i in range(N_REQUESTS)])
        prog_task.cancel()

        wall = time.perf_counter() - t0
        summary = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "scale": {
                "inspectors_available": len(insp_emails),
                "customers_available": len(cust_emails),
                "iterations": N_REQUESTS,
                "concurrency": CONCURRENCY,
            },
            "outcomes": dict(outcomes),
            "success_rate_pct": round(outcomes["ok"] / N_REQUESTS * 100, 1),
            "wall_clock_s": round(wall, 1),
            "throughput_req_per_s": round(N_REQUESTS / wall, 2),
            "ops": metrics.summary(),
        }
        with open("/app/tests/chaos_mega_report.json", "w") as f:
            json.dump(summary, f, indent=2)
        print("\n=== /app/tests/chaos_mega_report.json ===")
        # Print compact summary
        print(json.dumps({
            "outcomes": summary["outcomes"],
            "success_rate_pct": summary["success_rate_pct"],
            "wall_clock_s": summary["wall_clock_s"],
            "throughput_req_per_s": summary["throughput_req_per_s"],
            "ops_summary": {op: {"ok": v["ok"], "err": v["err"], "p95_ms": v["p95_ms"]}
                            for op, v in summary["ops"].items()},
        }, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
