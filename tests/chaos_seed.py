"""Batch seeder — direct Mongo inserts (bypass /api/auth/register + bcrypt).

Creates N inspectors + M customers + their accounts + capabilities in one pass.
Uses a SHARED pre-computed bcrypt hash for every chaos user (same password) so
we only hash ONCE rather than N+M times.

Login endpoint accepts these synthetic users normally — same `passwordHash`
field, same `accounts` row, same `account_capabilities`.

Usage:
    /root/.venv/bin/python tests/chaos_seed.py
Env:
    SEED_INSPECTORS (default 3000)
    SEED_CUSTOMERS  (default 50000)
    SEED_CLEANUP    (default 0)   set to 1 to delete previous chaos.* users
"""
from __future__ import annotations
import asyncio
import os
import time
import uuid
from datetime import datetime, timezone

import bcrypt
from motor.motor_asyncio import AsyncIOMotorClient
from bson import ObjectId


MONGO_URL = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
DB_NAME = os.environ.get("DB_NAME", "test_database")
N_INSPECTORS = int(os.environ.get("SEED_INSPECTORS", "3000"))
N_CUSTOMERS = int(os.environ.get("SEED_CUSTOMERS", "50000"))
CLEANUP = os.environ.get("SEED_CLEANUP", "0") == "1"

PASSWORD = "Chaos123!"
PWD_HASH = bcrypt.hashpw(PASSWORD.encode(), bcrypt.gensalt()).decode()


async def main():
    client = AsyncIOMotorClient(MONGO_URL)
    db = client[DB_NAME]

    if CLEANUP:
        print("[seed] cleanup previous chaos.* users + their accounts/capabilities...")
        # find all chaos users
        cursor = db.users.find({"email": {"$regex": r"^chaos\."}}, {"_id": 1})
        user_ids: list[str] = [str(d["_id"]) async for d in cursor]
        print(f"[seed]   {len(user_ids)} chaos users to remove")
        if user_ids:
            await db.accounts.delete_many({"userId": {"$in": user_ids}})
            # account_capabilities references accountId — clean by walking once more
            acc_ids = [str(d["_id"]) async for d in db.accounts.find({"userId": {"$in": user_ids}}, {"_id": 1})]
            if acc_ids:
                await db.account_capabilities.delete_many({"accountId": {"$in": acc_ids}})
            await db.users.delete_many({"email": {"$regex": r"^chaos\."}})
            await db.credit_balances.delete_many({"userId": {"$in": user_ids}})
            await db.car_requests.delete_many({"userId": {"$in": user_ids}})
        print("[seed]   cleanup done")

    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()

    # ── Inspectors ──────────────────────────────────────────────
    print(f"[seed] generating {N_INSPECTORS} inspectors...")
    t0 = time.perf_counter()
    insp_users: list[dict] = []
    insp_run_id = uuid.uuid4().hex[:6]
    for i in range(N_INSPECTORS):
        insp_users.append({
            "_id": ObjectId(),
            "email": f"chaos.insp.{insp_run_id}.{i}@chaos.local",
            "passwordHash": PWD_HASH,
            "firstName": "ChaosInspector",
            "lastName": str(i),
            "role": "provider_owner",  # auto-derives capability "inspect"
            "isActive": True,
            "createdAt": now_iso,
        })
    # bulk insert in chunks of 5000
    CHUNK = 5000
    for k in range(0, len(insp_users), CHUNK):
        await db.users.insert_many(insp_users[k:k + CHUNK], ordered=False)
    print(f"[seed]   inserted {len(insp_users)} inspector users in {time.perf_counter()-t0:.1f}s")

    # ── Customers ───────────────────────────────────────────────
    print(f"[seed] generating {N_CUSTOMERS} customers...")
    t0 = time.perf_counter()
    cust_users: list[dict] = []
    cust_run_id = uuid.uuid4().hex[:6]
    for i in range(N_CUSTOMERS):
        cust_users.append({
            "_id": ObjectId(),
            "email": f"chaos.cust.{cust_run_id}.{i}@chaos.local",
            "passwordHash": PWD_HASH,
            "firstName": "ChaosCustomer",
            "lastName": str(i),
            "role": "customer",
            "isActive": True,
            "createdAt": now_iso,
        })
    for k in range(0, len(cust_users), CHUNK):
        await db.users.insert_many(cust_users[k:k + CHUNK], ordered=False)
    print(f"[seed]   inserted {len(cust_users)} customer users in {time.perf_counter()-t0:.1f}s")

    # ── Accounts + Capabilities ────────────────────────────────
    print("[seed] creating accounts + capabilities...")
    t0 = time.perf_counter()

    insp_accounts: list[dict] = []
    insp_caps: list[dict] = []
    for u in insp_users:
        uid_str = str(u["_id"])
        acc_id = ObjectId()
        insp_accounts.append({
            "_id": acc_id, "userId": uid_str, "kind": "inspector", "status": "active",
            "displayName": f"{u['firstName']} {u['lastName']}",
            "legacyRole": "provider_owner", "isPrimary": True,
            "stats": {"rating": 0.0, "reviewsCount": 0, "completedJobs": 0,
                      "cancelledJobs": 0, "earningsTotalCents": 0},
            "createdAt": now, "updatedAt": now,
        })
        insp_caps.append({
            "accountId": str(acc_id), "capability": "inspect", "status": "verified",
            "specializations": [], "verifiedAt": now, "verifiedBy": "system:chaos-seed",
            "createdAt": now, "updatedAt": now,
        })

    cust_accounts: list[dict] = []
    for u in cust_users:
        uid_str = str(u["_id"])
        cust_accounts.append({
            "_id": ObjectId(), "userId": uid_str, "kind": "customer", "status": "active",
            "displayName": f"{u['firstName']} {u['lastName']}",
            "legacyRole": "customer", "isPrimary": True,
            "stats": {"rating": 0.0, "reviewsCount": 0, "completedJobs": 0,
                      "cancelledJobs": 0, "earningsTotalCents": 0},
            "createdAt": now, "updatedAt": now,
        })

    for k in range(0, len(insp_accounts), CHUNK):
        await db.accounts.insert_many(insp_accounts[k:k + CHUNK], ordered=False)
    for k in range(0, len(cust_accounts), CHUNK):
        await db.accounts.insert_many(cust_accounts[k:k + CHUNK], ordered=False)
    for k in range(0, len(insp_caps), CHUNK):
        await db.account_capabilities.insert_many(insp_caps[k:k + CHUNK], ordered=False)

    print(f"[seed]   accounts: {len(insp_accounts)+len(cust_accounts)}, "
          f"caps: {len(insp_caps)} ({time.perf_counter()-t0:.1f}s)")

    # ── Save user_id files for chaos runner ────────────────────
    out_dir = "/app/tests"
    os.makedirs(out_dir, exist_ok=True)
    insp_path = f"{out_dir}/chaos_inspector_ids.txt"
    cust_path = f"{out_dir}/chaos_customer_ids.txt"
    with open(insp_path, "w") as f:
        f.write("\n".join(u["email"] for u in insp_users))
    with open(cust_path, "w") as f:
        f.write("\n".join(u["email"] for u in cust_users))
    print(f"[seed]   wrote {insp_path} + {cust_path}")
    print(f"[seed]   chaos password = {PASSWORD}")

    print("[seed] DONE")


if __name__ == "__main__":
    asyncio.run(main())
