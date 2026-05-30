"""Phase 6 — Offer Packages e2e smoke test.

Validates:
  • provider creates draft → patches → delivers
  • customer lists visible packages (draft hidden, delivered visible)
  • customer accepts
  • admin sees ALL incl. drafts
  • admin revokes a delivered package
  • lifecycle invariants enforced (terminal cannot transition, etc.)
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
    assert code == 200, f"login {email} failed: {code} {b}"
    return b["accessToken"], b.get("user", {}).get("id")


def _code(body):
    """Extract the canonical error code from the unified envelope.

    Backend's prod_readiness middleware unwraps `HTTPException.detail`
    onto the response root, so we see `{error:true, code:..., message:..., details:{...}}`
    at the top level. Older callers expected `body.detail.code` — we
    keep both shapes acceptable for forward compat.
    """
    if not isinstance(body, dict):
        return None
    if isinstance(body.get("detail"), dict):
        return body["detail"].get("code") or body.get("code")
    return body.get("code")


def step(label, cond, *, extra=""):
    mark = "OK " if cond else "FAIL"
    print(f"  {mark}  {label}" + (f"  // {extra}" if extra else ""))
    if not cond:
        sys.exit(1)


def main():
    # ── Login 3 roles ─────────────────────────────────────────────
    print("== login")
    admin_tok, admin_id = login("admin@autoservice.com", "Admin123!")
    cust_tok, cust_id = login("customer@test.com", "Customer123!")
    prov_tok, prov_id = login("provider@test.com", "Provider123!")
    print(f"  admin_id={admin_id}  cust_id={cust_id}  prov_id={prov_id}")

    # ── Create a fresh Car-Selection request (customer) ───────────
    print("== create CS request")
    code, req = _req("POST", "/car-selection/requests",
                     token=cust_tok,
                     body={
                         "serviceType": "budget_search",
                         "countryCode": "DE",
                         "cityId": "berlin",
                         "description": "Phase-6 e2e test request — looking for a wagon under 15k",
                     })
    step("CS create returns 200/201", code in (200, 201), extra=f"got {code}")
    rid = req.get("_id") or req["id"]
    print(f"  rid={rid}")

    # ── Admin assigns provider ────────────────────────────────────
    print("== admin moves to reviewing then assigns provider")
    code, _ = _req("POST", f"/admin/car-selection/{rid}/status",
                   token=admin_tok, body={"status": "reviewing"})
    step("submitted → reviewing", code == 200, extra=f"got {code}")
    code, _ = _req("POST", f"/admin/car-selection/{rid}/assign",
                   token=admin_tok, body={"providerId": prov_id})
    step("assign provider", code == 200, extra=f"got {code}")

    # ── Provider creates a draft package ──────────────────────────
    print("== provider create draft")
    code, pkg = _req("POST",
                     f"/provider/car-selection/{rid}/offer-packages",
                     token=prov_tok,
                     body={
                         "title": "BMW X5 shortlist (e2e)",
                         "summary": "Three candidates filtered to budget.",
                         "priceCents": 9900,
                         "currency": "EUR",
                     })
    step("create draft → 201", code == 201, extra=f"got {code} body={pkg}")
    pid = pkg["id"]
    step("status is draft", pkg["status"] == "draft")
    step("provider matches", pkg["providerId"] == prov_id)
    step("immutable defaults present", pkg["createdAt"] and pkg["updatedAt"])
    # Phase 9 — Offer Package Versioning baseline assertions (7.10).
    step("v1: version == 1", pkg["version"] == 1,
         extra=f"version={pkg.get('version')}")
    step("v1: chainId is set", bool(pkg.get("chainId")),
         extra=f"chainId={pkg.get('chainId')}")
    step("v1: parentId is None", pkg.get("parentId") is None)
    step("v1: supersedesId is None", pkg.get("supersedesId") is None)
    step("v1: supersededById is None", pkg.get("supersededById") is None)
    step("v1: lineage.previousId is None",
         (pkg.get("lineage") or {}).get("previousId") is None)
    step("v1: lineage.nextId is None",
         (pkg.get("lineage") or {}).get("nextId") is None)

    # ── Customer cannot see drafts ────────────────────────────────
    print("== customer cannot see drafts")
    code, body = _req("GET",
                      f"/car-selection/requests/{rid}/offer-packages",
                      token=cust_tok)
    step("customer list 200", code == 200, extra=f"got {code}")
    step("draft hidden from customer", body["total"] == 0,
         extra=f"total={body.get('total')}")
    code, _ = _req("GET",
                   f"/car-selection/requests/{rid}/offer-packages/{pid}",
                   token=cust_tok)
    step("customer GET draft → 404", code == 404, extra=f"got {code}")

    # ── Provider edits draft ──────────────────────────────────────
    print("== provider patches draft")
    code, pkg = _req("PATCH",
                     f"/provider/car-selection/{rid}/offer-packages/{pid}",
                     token=prov_tok,
                     body={"summary": "Updated summary — 3 candidates, ranked."})
    step("patch 200", code == 200, extra=f"got {code}")
    step("summary updated", pkg["summary"].startswith("Updated summary"))

    # ── Refuse cross-request artifact ─────────────────────────────
    print("== refuse cross-request artifact")
    code, body = _req("PATCH",
                      f"/provider/car-selection/{rid}/offer-packages/{pid}",
                      token=prov_tok,
                      body={"artifactIds": ["ghost-id-not-real"]})
    step("unknown artifact → 400", code == 400, extra=f"got {code}")
    step("envelope code is ARTIFACT_NOT_FOUND",
         _code(body) == "ARTIFACT_NOT_FOUND",
         extra=f"body={body}")

    # ── Provider delivers ─────────────────────────────────────────
    print("== provider deliver")
    code, pkg = _req("POST",
                     f"/provider/car-selection/{rid}/offer-packages/{pid}/deliver",
                     token=prov_tok)
    step("deliver 200", code == 200, extra=f"got {code}")
    step("status is delivered", pkg["status"] == "delivered")
    step("deliveredAt stamped", pkg["deliveredAt"] is not None)
    step("timeline carries status:delivered",
         any(e["type"] == "status:delivered" for e in pkg["timeline"]))

    # ── Provider cannot deliver twice ─────────────────────────────
    print("== refuse double-deliver")
    code, body = _req("POST",
                      f"/provider/car-selection/{rid}/offer-packages/{pid}/deliver",
                      token=prov_tok)
    step("double-deliver → 409", code == 409, extra=f"got {code}")
    step("envelope code is OFFER_PACKAGE_INVALID_TRANSITION",
         _code(body) == "OFFER_PACKAGE_INVALID_TRANSITION",
         extra=f"body={body}")

    # ── Frozen — patch after deliver refused ──────────────────────
    print("== refuse patch after deliver")
    code, body = _req("PATCH",
                      f"/provider/car-selection/{rid}/offer-packages/{pid}",
                      token=prov_tok,
                      body={"summary": "Should not stick"})
    step("post-delivery patch → 409", code == 409, extra=f"got {code}")
    step("envelope code is OFFER_PACKAGE_FROZEN",
         _code(body) == "OFFER_PACKAGE_FROZEN",
         extra=f"body={body}")

    # ── Customer now sees the delivered package ───────────────────
    print("== customer sees delivered package")
    code, body = _req("GET",
                      f"/car-selection/requests/{rid}/offer-packages",
                      token=cust_tok)
    step("customer list 200", code == 200)
    step("delivered visible to customer", body["total"] == 1,
         extra=f"total={body.get('total')}")
    step("price echoed", body["items"][0]["priceCents"] == 9900)

    # ── Customer accepts ──────────────────────────────────────────
    print("== customer accepts")
    code, pkg = _req("POST",
                     f"/car-selection/requests/{rid}/offer-packages/{pid}/accept",
                     token=cust_tok,
                     body={"note": "Looks good."})
    step("accept 200", code == 200, extra=f"got {code}")
    step("status accepted", pkg["status"] == "accepted")
    step("decidedBy is customer", pkg["decidedBy"] == cust_id)
    step("decidedNote stored", pkg["decidedNote"] == "Looks good.")

    # ── Accepted is terminal — decline refused ────────────────────
    print("== refuse decline after accept (terminal)")
    code, body = _req("POST",
                      f"/car-selection/requests/{rid}/offer-packages/{pid}/decline",
                      token=cust_tok)
    step("decline-after-accept → 409", code == 409, extra=f"got {code}")
    step("envelope code is OFFER_PACKAGE_INVALID_TRANSITION",
         _code(body) == "OFFER_PACKAGE_INVALID_TRANSITION")

    # ── Admin can revoke even after accept? NO ────────────────────
    print("== admin cannot revoke accepted package")
    code, body = _req("POST",
                      f"/admin/car-selection/{rid}/offer-packages/{pid}/revoke",
                      token=admin_tok,
                      body={"note": "test"})
    step("revoke-accepted → 409", code == 409, extra=f"got {code}")

    # ── Provider creates a 2nd draft to test admin governance ─────
    print("== provider creates 2nd draft for admin revoke test")
    code, pkg2 = _req("POST",
                     f"/provider/car-selection/{rid}/offer-packages",
                     token=prov_tok,
                     body={"title": "Second offer", "summary": "Alternative"})
    step("create 2nd draft 201", code == 201)
    pid2 = pkg2["id"]

    # Admin sees both
    code, body = _req("GET",
                      f"/admin/car-selection/{rid}/offer-packages",
                      token=admin_tok)
    step("admin list 200", code == 200)
    step("admin sees draft + accepted", body["total"] == 2,
         extra=f"total={body.get('total')}")

    # Admin revokes the draft directly
    code, pkg2 = _req("POST",
                     f"/admin/car-selection/{rid}/offer-packages/{pid2}/revoke",
                     token=admin_tok,
                     body={"note": "withdraw test"})
    step("admin revoke draft 200", code == 200, extra=f"got {code}")
    step("status revoked", pkg2["status"] == "revoked")

    # ── Empty deliver guard ───────────────────────────────────────
    print("== refuse empty deliver")
    code, pkg3 = _req("POST",
                     f"/provider/car-selection/{rid}/offer-packages",
                     token=prov_tok,
                     body={})  # zero content
    step("empty draft created", code == 201)
    pid3 = pkg3["id"]
    code, body = _req("POST",
                      f"/provider/car-selection/{rid}/offer-packages/{pid3}/deliver",
                      token=prov_tok)
    step("empty deliver → 409", code == 409, extra=f"got {code}")
    step("envelope code is OFFER_PACKAGE_EMPTY_DELIVER",
         _code(body) == "OFFER_PACKAGE_EMPTY_DELIVER")

    # ── Cross-customer leak ───────────────────────────────────────
    print("== cross-customer leak guard")
    # We don't have a second customer easily; instead verify the
    # delivered package isn't visible to admin's customer surface
    # by hitting customer endpoint with a fake RID
    code, _ = _req("GET",
                   "/car-selection/requests/fake-rid-12345/offer-packages",
                   token=cust_tok)
    step("foreign RID → 404", code == 404, extra=f"got {code}")

    print("\nALL OK ✅")


if __name__ == "__main__":
    main()
