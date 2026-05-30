"""Phase 7 — Offer-package inbox fan-out e2e.

Validates the unified-inbox projection (one collection, one endpoint
group) for Phase 6 commercial events:

    delivered → customer + admin
    accepted  → provider + admin
    declined  → provider + admin
    revoked   → provider + customer    (admin actor — no self-notify)

Discipline checks:
  * notification rows carry eventType="offer_package.*" + messageId=None
    (NOT fake thread messages)
  * recipient set matches the spec exactly per transition
  * actor is never their own recipient
  * thread itself is unchanged (no synthetic messages injected)
"""
import json
import sys
import urllib.error
import urllib.request

BASE = "http://localhost:8001/api"


def _req(method, path, *, token=None, body=None):
    url = BASE + path
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(r, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode() or "null")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode() or "null")
        except Exception:
            return e.code, None


def login(email, password):
    code, b = _req("POST", "/auth/login", body={"email": email, "password": password})
    assert code == 200, f"login {email}: {code} {b}"
    return b["accessToken"], b.get("user", {}).get("id")


def step(label, cond, *, extra=""):
    mark = "OK " if cond else "FAIL"
    print(f"  {mark}  {label}" + (f"  // {extra}" if extra else ""))
    if not cond:
        sys.exit(1)


def fetch_inbox(tok):
    code, body = _req("GET", "/car-selection/notifications/me?limit=200", token=tok)
    assert code == 200, f"inbox: {code} {body}"
    if isinstance(body, dict) and "items" in body:
        return body["items"] or []
    return body or []


def count_for_request_and_package(rows, rid, pid):
    """Return {eventType: count} restricted to the (rid, pid) pair."""
    out = {}
    for r in rows:
        if r.get("requestId") != rid:
            continue
        if r.get("offerPackageId") != pid:
            continue
        et = r.get("eventType")
        out[et] = out.get(et, 0) + 1
    return out


def main():
    print("== login")
    admin_tok, admin_id = login("admin@autoservice.com", "Admin123!")
    cust_tok, cust_id = login("customer@test.com", "Customer123!")
    prov_tok, prov_id = login("provider@test.com", "Provider123!")

    # Snapshot pre-existing inbox sizes so we can compare deltas.
    pre_cust = len(fetch_inbox(cust_tok))
    pre_prov = len(fetch_inbox(prov_tok))
    pre_admin = len(fetch_inbox(admin_tok))
    print(f"  pre_inbox: cust={pre_cust} prov={pre_prov} admin={pre_admin}")

    # ── Create request, assign, deliver, accept ─────────────────────
    print("== set up Car-Selection + delivered offer")
    code, req = _req("POST", "/car-selection/requests",
                     token=cust_tok,
                     body={"serviceType": "budget_search", "countryCode": "DE",
                           "cityId": "berlin",
                           "description": "Phase-7 inbox fanout test"})
    step("CS create 200", code == 200)
    rid = req.get("_id") or req["id"]

    code, _ = _req("POST", f"/admin/car-selection/{rid}/status",
                   token=admin_tok, body={"status": "reviewing"})
    step("→ reviewing", code == 200)
    code, _ = _req("POST", f"/admin/car-selection/{rid}/assign",
                   token=admin_tok, body={"providerId": prov_id})
    step("assigned provider", code == 200)

    # Provider creates draft and delivers.
    code, pkg = _req("POST", f"/provider/car-selection/{rid}/offer-packages",
                     token=prov_tok,
                     body={"title": "Inbox fanout test",
                           "summary": "Verifying projection.",
                           "priceCents": 5000, "currency": "EUR"})
    step("draft 201", code == 201)
    pid = pkg["id"]

    code, _ = _req("POST",
                   f"/provider/car-selection/{rid}/offer-packages/{pid}/deliver",
                   token=prov_tok)
    step("deliver 200", code == 200)

    # ── After deliver: customer + admin should each have +1 ────────
    cust_rows = fetch_inbox(cust_tok)
    prov_rows = fetch_inbox(prov_tok)
    admin_rows = fetch_inbox(admin_tok)

    cust_d = count_for_request_and_package(cust_rows, rid, pid)
    prov_d = count_for_request_and_package(prov_rows, rid, pid)
    admin_d = count_for_request_and_package(admin_rows, rid, pid)
    print(f"  after deliver:  cust={cust_d}  prov={prov_d}  admin={admin_d}")

    step("customer got offer_package.delivered",
         cust_d.get("offer_package.delivered") == 1, extra=str(cust_d))
    step("admin got offer_package.delivered",
         admin_d.get("offer_package.delivered") == 1, extra=str(admin_d))
    step("provider did NOT get delivered (actor)",
         "offer_package.delivered" not in prov_d, extra=str(prov_d))

    # Verify shape of a delivered row.
    sample = next(r for r in cust_rows
                  if r.get("offerPackageId") == pid
                  and r.get("eventType") == "offer_package.delivered")
    step("eventType is offer_package.delivered",
         sample["eventType"] == "offer_package.delivered")
    step("messageId is None (NOT a thread message)",
         sample["messageId"] is None,
         extra=f"messageId={sample.get('messageId')}")
    step("preview carries title",
         sample["preview"] == "Inbox fanout test",
         extra=f"preview={sample.get('preview')!r}")
    step("recipientRole=customer", sample["recipientRole"] == "customer")
    step("actorRole=provider", sample["actorRole"] == "provider")

    # ── Thread is NOT polluted ─────────────────────────────────────
    code, thread = _req("GET",
                        f"/car-selection/requests/{rid}/thread",
                        token=cust_tok)
    step("thread 200", code == 200)
    step("thread has zero messages (no synthetic offer_package row)",
         thread["total"] == 0,
         extra=f"total={thread['total']} items={thread.get('items')}")

    # ── Customer accepts ───────────────────────────────────────────
    code, _ = _req("POST",
                   f"/car-selection/requests/{rid}/offer-packages/{pid}/accept",
                   token=cust_tok,
                   body={"note": "yes please"})
    step("accept 200", code == 200)

    prov_rows = fetch_inbox(prov_tok)
    admin_rows = fetch_inbox(admin_tok)
    cust_rows = fetch_inbox(cust_tok)
    prov_d = count_for_request_and_package(prov_rows, rid, pid)
    admin_d = count_for_request_and_package(admin_rows, rid, pid)
    cust_d = count_for_request_and_package(cust_rows, rid, pid)
    print(f"  after accept:   cust={cust_d}  prov={prov_d}  admin={admin_d}")

    step("provider got offer_package.accepted",
         prov_d.get("offer_package.accepted") == 1, extra=str(prov_d))
    step("admin got offer_package.accepted",
         admin_d.get("offer_package.accepted") == 1, extra=str(admin_d))
    step("customer did NOT get accepted (actor)",
         "offer_package.accepted" not in cust_d, extra=str(cust_d))

    # ── 2nd package — declined ─────────────────────────────────────
    code, pkg2 = _req("POST", f"/provider/car-selection/{rid}/offer-packages",
                      token=prov_tok,
                      body={"title": "second offer", "summary": "alt"})
    step("draft 2 created", code == 201)
    pid2 = pkg2["id"]
    code, _ = _req("POST",
                   f"/provider/car-selection/{rid}/offer-packages/{pid2}/deliver",
                   token=prov_tok)
    step("deliver 2", code == 200)
    code, _ = _req("POST",
                   f"/car-selection/requests/{rid}/offer-packages/{pid2}/decline",
                   token=cust_tok,
                   body={"note": "not this one"})
    step("decline 2 200", code == 200)

    prov_rows = fetch_inbox(prov_tok)
    admin_rows = fetch_inbox(admin_tok)
    prov_d2 = count_for_request_and_package(prov_rows, rid, pid2)
    admin_d2 = count_for_request_and_package(admin_rows, rid, pid2)
    step("provider got offer_package.declined",
         prov_d2.get("offer_package.declined") == 1, extra=str(prov_d2))
    step("admin got offer_package.declined",
         admin_d2.get("offer_package.declined") == 1, extra=str(admin_d2))

    # ── 3rd package — revoked by admin ─────────────────────────────
    code, pkg3 = _req("POST", f"/provider/car-selection/{rid}/offer-packages",
                      token=prov_tok,
                      body={"title": "to be revoked", "summary": "..."})
    step("draft 3 created", code == 201)
    pid3 = pkg3["id"]
    code, _ = _req("POST",
                   f"/provider/car-selection/{rid}/offer-packages/{pid3}/deliver",
                   token=prov_tok)
    step("deliver 3", code == 200)
    code, _ = _req("POST",
                   f"/admin/car-selection/{rid}/offer-packages/{pid3}/revoke",
                   token=admin_tok,
                   body={"note": "test"})
    step("admin revoke 200", code == 200)

    cust_rows = fetch_inbox(cust_tok)
    prov_rows = fetch_inbox(prov_tok)
    admin_rows = fetch_inbox(admin_tok)
    cust_d3 = count_for_request_and_package(cust_rows, rid, pid3)
    prov_d3 = count_for_request_and_package(prov_rows, rid, pid3)
    admin_d3 = count_for_request_and_package(admin_rows, rid, pid3)
    print(f"  after revoke:   cust={cust_d3}  prov={prov_d3}  admin={admin_d3}")

    step("customer got offer_package.revoked",
         cust_d3.get("offer_package.revoked") == 1, extra=str(cust_d3))
    step("provider got offer_package.revoked",
         prov_d3.get("offer_package.revoked") == 1, extra=str(prov_d3))
    step("admin did NOT get revoked (actor)",
         "offer_package.revoked" not in admin_d3, extra=str(admin_d3))

    # ── Drafts produce ZERO notifications ──────────────────────────
    print("== draft does not notify anyone")
    code, pkg4 = _req("POST", f"/provider/car-selection/{rid}/offer-packages",
                      token=prov_tok,
                      body={"title": "silent draft"})
    step("draft 4 created", code == 201)
    pid4 = pkg4["id"]
    # Patch a draft — also must not notify.
    code, _ = _req("PATCH",
                   f"/provider/car-selection/{rid}/offer-packages/{pid4}",
                   token=prov_tok, body={"summary": "edited"})
    step("draft patch 200", code == 200)
    cust_rows = fetch_inbox(cust_tok)
    admin_rows = fetch_inbox(admin_tok)
    cust_d4 = count_for_request_and_package(cust_rows, rid, pid4)
    admin_d4 = count_for_request_and_package(admin_rows, rid, pid4)
    step("draft generated zero rows for customer",
         cust_d4 == {}, extra=str(cust_d4))
    step("draft generated zero rows for admin",
         admin_d4 == {}, extra=str(admin_d4))

    # ── Mark-as-read still works on these rows ─────────────────────
    print("== mark-as-read works for commercial events")
    code, b = _req("POST", "/car-selection/notifications/me/read",
                   token=cust_tok, body={"all": True})
    step("mark-read 200", code == 200)
    step("mark-read modified > 0", (b or {}).get("modified", 0) > 0,
         extra=str(b))
    code, body = _req("GET",
                      "/car-selection/notifications/me?unread_only=true",
                      token=cust_tok)
    rows = body.get("items", []) if isinstance(body, dict) else (body or [])
    step("after mark-read, unread_only inbox is empty",
         len(rows) == 0,
         extra=f"len={len(rows)}")

    print("\nALL OK ✅")


if __name__ == "__main__":
    main()
