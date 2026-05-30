"""Targeted chaos tests — race conditions and invalid state transitions.

These hunt for the bugs that 100%-happy-path tests miss:
1. RACE: 50 inspectors race for the same 10 jobs → only 10 should win, 40 get 409.
2. WRONG-STATE: skip lifecycle, try to submit report directly → must 409.
3. AUTH-LEAK: anonymous tries to claim a job → must 401/403.
4. CROSS-OWNERSHIP: inspector A tries to act on inspector B's job → must 403.
5. DUPLICATE-SUBMIT: submit report twice for same job → second must 409.
6. BAD-CHECKLIST: invalid checklist key → must 422.
7. PAYLOAD-CAP: oversized photo (>8MB) → must 413.
"""
from __future__ import annotations
import asyncio
import base64
import json
import os
import random
import time
import uuid
from collections import defaultdict

import httpx

BASE_URL = os.environ.get("CHAOS_BASE_URL", "http://localhost:8001")

# Reuse helper for register / login
TINY_JPEG_B64 = (
    "/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAAYEBQYFBAYGBQYHBwYIChAKCgkJChQODwwQ"
    "FxQYGBcUFhYaHSUfGhsjHBYWICwgIyYnKSopGR8tMC0oMCUoKSj/2wBDAQcHBwoIChMK"
    "ChMoGhYaKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgo"
    "KCgoKCj/wAARCAABAAEDASIAAhEBAxEB/8QAFQABAQAAAAAAAAAAAAAAAAAAAAr/xAAU"
    "EAEAAAAAAAAAAAAAAAAAAAAA/8QAFAEBAAAAAAAAAAAAAAAAAAAAAP/EABQRAQAAAAAA"
    "AAAAAAAAAAAAAAD/2gAMAwEAAhEDEQA/AKpgB//Z"
)


async def login(client, email, pw):
    r = await client.post(f"{BASE_URL}/api/auth/login",
                          json={"email": email, "password": pw}, timeout=30)
    if r.status_code == 200:
        return r.json().get("accessToken")
    return None


async def register(client, email, pw, role):
    r = await client.post(f"{BASE_URL}/api/auth/register",
                          json={"email": email, "password": pw, "firstName": "X", "lastName": "Y", "role": role},
                          timeout=30)
    if r.status_code == 200:
        return r.json().get("accessToken")
    if r.status_code == 409:
        return await login(client, email, pw)
    return None


async def create_request(client, token, city):
    body = {"type": "selection", "brand": "BMW", "model": "320",
            "budget": 12000, "cities": [city]}
    r = await client.post(f"{BASE_URL}/api/customer/requests",
                          json=body,
                          headers={"Authorization": f"Bearer {token}"},
                          timeout=30)
    return r.json() if r.status_code == 200 else None


async def list_open(client, token, city):
    r = await client.get(f"{BASE_URL}/api/inspector/jobs?city={city}",
                         headers={"Authorization": f"Bearer {token}"},
                         timeout=30)
    return r.json().get("jobs", []) if r.status_code == 200 else []


# ─────────────────────────  TESTS  ─────────────────────────
async def test_race_for_jobs(client, inspector_tokens, customer_token, city):
    """N inspectors race to claim M jobs simultaneously."""
    # Step 1: customer creates M requests
    n_jobs = 10
    n_racers = min(50, len(inspector_tokens))
    jobs = []
    for _ in range(n_jobs):
        req = await create_request(client, customer_token, city)
        if req:
            jobs.append(req["id"])
    await asyncio.sleep(0.3)  # let job fan-out commit
    # Find inspection_jobs for those requests
    open_jobs = await list_open(client, inspector_tokens[0], city)
    target_job_ids = [j["id"] for j in open_jobs if j.get("requestId") in jobs][:n_jobs]
    if len(target_job_ids) < n_jobs:
        return {"name": "race_for_jobs", "skipped": True, "reason": f"only {len(target_job_ids)} jobs available"}

    # Step 2: blast N inspectors at M jobs
    # Each inspector tries to grab EVERY job, simultaneously
    statuses = []
    statuses_lock = asyncio.Lock()

    async def grab(tok, jid):
        r = await client.post(f"{BASE_URL}/api/inspector/jobs/{jid}/claim",
                              headers={"Authorization": f"Bearer {tok}"},
                              timeout=30)
        async with statuses_lock:
            statuses.append((jid, r.status_code))

    tasks = []
    for tok in inspector_tokens[:n_racers]:
        for jid in target_job_ids:
            tasks.append(grab(tok, jid))
    await asyncio.gather(*tasks, return_exceptions=True)

    by_job = defaultdict(lambda: defaultdict(int))
    for jid, code in statuses:
        by_job[jid][code] += 1

    # Expected: each job has exactly ONE 200, rest are 409
    correct = sum(1 for j in target_job_ids if by_job[j].get(200, 0) == 1)
    over_grants = sum(1 for j in target_job_ids if by_job[j].get(200, 0) > 1)
    no_grants = sum(1 for j in target_job_ids if by_job[j].get(200, 0) == 0)
    total_409s = sum(by_job[j].get(409, 0) for j in target_job_ids)

    return {
        "name": "race_for_jobs",
        "racers": n_racers, "jobs": len(target_job_ids), "total_attempts": len(tasks),
        "exactly_one_winner": correct,
        "double_grants_BUG": over_grants,
        "no_grants_BUG": no_grants,
        "rejected_409": total_409s,
        "ok": (over_grants == 0 and no_grants == 0 and correct == len(target_job_ids)),
    }


async def test_skip_lifecycle(client, inspector_token, customer_token, city):
    """Try to submit a report on a job that's only claimed, not in 'inspecting'."""
    req = await create_request(client, customer_token, city)
    await asyncio.sleep(0.2)
    open_jobs = await list_open(client, inspector_token, city)
    target = next((j for j in open_jobs if j.get("requestId") == req["id"]), None)
    if not target:
        return {"name": "skip_lifecycle", "skipped": True}
    # Claim
    r = await client.post(f"{BASE_URL}/api/inspector/jobs/{target['id']}/claim",
                          headers={"Authorization": f"Bearer {inspector_token}"})
    if r.status_code != 200:
        return {"name": "skip_lifecycle", "error": f"claim failed: {r.status_code}"}
    # Skip lifecycle, try report directly
    payload = {"score": 7.5, "verdict": "recommended",
               "checklist": [{"key": "engine", "status": "ok"}],
               "issues": [], "summary": "Skipping lifecycle should fail with 409."}
    r = await client.post(f"{BASE_URL}/api/inspector/jobs/{target['id']}/report",
                          json=payload,
                          headers={"Authorization": f"Bearer {inspector_token}"})
    return {"name": "skip_lifecycle", "status_code": r.status_code,
            "expected": 409, "ok": r.status_code == 409,
            "body": r.json() if r.status_code != 200 else None}


async def test_anon_claim(client, inspector_token, customer_token, city):
    """Anonymous request must be rejected on /api/inspector/* endpoints."""
    req = await create_request(client, customer_token, city)
    await asyncio.sleep(0.2)
    open_jobs = await list_open(client, inspector_token, city)
    target = next((j for j in open_jobs if j.get("requestId") == req["id"]), None)
    if not target:
        return {"name": "anon_claim", "skipped": True}
    r = await client.post(f"{BASE_URL}/api/inspector/jobs/{target['id']}/claim",
                          timeout=15)
    return {"name": "anon_claim", "status_code": r.status_code,
            "expected": "401 or 403",
            "ok": r.status_code in (401, 403)}


async def test_cross_owner(client, ins_a, ins_b, customer_token, city):
    """Inspector A claims, Inspector B tries to act on A's job."""
    req = await create_request(client, customer_token, city)
    await asyncio.sleep(0.2)
    open_jobs = await list_open(client, ins_a, city)
    target = next((j for j in open_jobs if j.get("requestId") == req["id"]), None)
    if not target:
        return {"name": "cross_owner", "skipped": True}
    r = await client.post(f"{BASE_URL}/api/inspector/jobs/{target['id']}/claim",
                          headers={"Authorization": f"Bearer {ins_a}"})
    if r.status_code != 200:
        return {"name": "cross_owner", "error": f"A claim failed: {r.status_code}"}
    # B tries to advance the lifecycle on A's job
    r = await client.post(f"{BASE_URL}/api/inspector/jobs/{target['id']}/on-route",
                          headers={"Authorization": f"Bearer {ins_b}"})
    return {"name": "cross_owner", "status_code": r.status_code,
            "expected": "403", "ok": r.status_code == 403}


async def test_duplicate_submit(client, ins, customer_token, city):
    """Submit the report twice for the same job — second must be 409."""
    req = await create_request(client, customer_token, city)
    await asyncio.sleep(0.2)
    open_jobs = await list_open(client, ins, city)
    target = next((j for j in open_jobs if j.get("requestId") == req["id"]), None)
    if not target:
        return {"name": "duplicate_submit", "skipped": True}
    h = {"Authorization": f"Bearer {ins}"}
    jid = target["id"]
    # Run lifecycle
    await client.post(f"{BASE_URL}/api/inspector/jobs/{jid}/claim", headers=h)
    await client.post(f"{BASE_URL}/api/inspector/jobs/{jid}/on-route", headers=h)
    await client.post(f"{BASE_URL}/api/inspector/jobs/{jid}/arrived", headers=h)
    await client.post(f"{BASE_URL}/api/inspector/jobs/{jid}/start-inspection", headers=h)
    payload = {"score": 8.0, "verdict": "recommended",
               "checklist": [{"key": "engine", "status": "ok"}],
               "issues": [], "summary": "First submission for duplicate test scenario." * 2}
    r1 = await client.post(f"{BASE_URL}/api/inspector/jobs/{jid}/report",
                           json=payload, headers=h)
    r2 = await client.post(f"{BASE_URL}/api/inspector/jobs/{jid}/report",
                           json=payload, headers=h)
    return {"name": "duplicate_submit",
            "first": r1.status_code, "second": r2.status_code,
            "expected": "200 then 409", "ok": r1.status_code == 200 and r2.status_code == 409}


async def test_bad_checklist_key(client, ins, customer_token, city):
    """Invalid checklist key in report body — must 422."""
    req = await create_request(client, customer_token, city)
    await asyncio.sleep(0.2)
    open_jobs = await list_open(client, ins, city)
    target = next((j for j in open_jobs if j.get("requestId") == req["id"]), None)
    if not target:
        return {"name": "bad_checklist_key", "skipped": True}
    jid = target["id"]
    h = {"Authorization": f"Bearer {ins}"}
    await client.post(f"{BASE_URL}/api/inspector/jobs/{jid}/claim", headers=h)
    await client.post(f"{BASE_URL}/api/inspector/jobs/{jid}/on-route", headers=h)
    await client.post(f"{BASE_URL}/api/inspector/jobs/{jid}/arrived", headers=h)
    await client.post(f"{BASE_URL}/api/inspector/jobs/{jid}/start-inspection", headers=h)
    payload = {"score": 8.0, "verdict": "recommended",
               "checklist": [{"key": "this_key_does_not_exist", "status": "ok"}],
               "issues": [], "summary": "Bad checklist key scenario should be rejected at validation."}
    r = await client.post(f"{BASE_URL}/api/inspector/jobs/{jid}/report",
                          json=payload, headers=h)
    return {"name": "bad_checklist_key", "status_code": r.status_code,
            "expected": 422, "ok": r.status_code == 422}


async def test_oversize_photo(client, ins, customer_token, city):
    """9 MB photo — must 413."""
    req = await create_request(client, customer_token, city)
    await asyncio.sleep(0.2)
    open_jobs = await list_open(client, ins, city)
    target = next((j for j in open_jobs if j.get("requestId") == req["id"]), None)
    if not target:
        return {"name": "oversize_photo", "skipped": True}
    jid = target["id"]
    h = {"Authorization": f"Bearer {ins}"}
    await client.post(f"{BASE_URL}/api/inspector/jobs/{jid}/claim", headers=h)
    # build 9MB blob
    raw = b"\xff" * (9 * 1024 * 1024)
    huge_b64 = base64.b64encode(raw).decode()
    r = await client.post(f"{BASE_URL}/api/inspector/jobs/{jid}/media",
                          json={"type": "photo", "mimeType": "image/jpeg",
                                "dataBase64": huge_b64, "category": "exterior",
                                "sectionKey": "body", "itemKey": "body_panels"},
                          headers=h, timeout=60)
    return {"name": "oversize_photo", "status_code": r.status_code,
            "expected": 413, "ok": r.status_code == 413}


async def main():
    async with httpx.AsyncClient() as client:
        admin = await login(client, "admin@autoservice.com", "Admin123!")
        if not admin:
            print("FATAL: admin login failed")
            return
        # Use seeded users
        cust = await login(client, "customer@test.com", "Customer123!")
        if not cust:
            cust = await register(client, f"chaos-cust-{uuid.uuid4().hex[:6]}@t.local",
                                  "Customer123!", "customer")
        # Inspectors for various tests
        ins_a_email = f"chaos-ins-a-{uuid.uuid4().hex[:6]}@t.local"
        ins_b_email = f"chaos-ins-b-{uuid.uuid4().hex[:6]}@t.local"
        ins_a = await register(client, ins_a_email, "Inspector123!", "provider_owner")
        ins_b = await register(client, ins_b_email, "Inspector123!", "provider_owner")

        # 50 inspectors for race test
        inspector_tokens = []
        for i in range(50):
            email = f"chaos-race-{i}-{uuid.uuid4().hex[:5]}@t.local"
            tok = await register(client, email, "Inspector123!", "provider_owner")
            if tok:
                inspector_tokens.append(tok)
        print(f"[targeted] registered {len(inspector_tokens)} race inspectors")

        results = []
        city = "berlin"

        results.append(await test_race_for_jobs(client, inspector_tokens, cust, city))
        results.append(await test_skip_lifecycle(client, ins_a, cust, city))
        results.append(await test_anon_claim(client, ins_a, cust, city))
        results.append(await test_cross_owner(client, ins_a, ins_b, cust, city))
        results.append(await test_duplicate_submit(client, ins_a, cust, city))
        results.append(await test_bad_checklist_key(client, ins_b, cust, city))
        results.append(await test_oversize_photo(client, inspector_tokens[0] if inspector_tokens else ins_a, cust, city))

        ok_cnt = sum(1 for r in results if r.get("ok") is True)
        fail_cnt = sum(1 for r in results if r.get("ok") is False)
        skipped = sum(1 for r in results if r.get("skipped"))

        out = {
            "tests_total": len(results),
            "ok": ok_cnt, "failed": fail_cnt, "skipped": skipped,
            "details": results,
        }
        with open("/app/tests/chaos_targeted_report.json", "w") as f:
            json.dump(out, f, indent=2)
        print(json.dumps(out, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
