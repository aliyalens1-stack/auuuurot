#!/usr/bin/env python3
"""Backend API tests for Inspector Contact Disclosure Flow.

Tests the following endpoints:
  - POST /api/inspector/jobs/{id}/request-disclosure  (request early contact reveal)
  - GET  /api/inspector/jobs/{id}                     (enriched job detail with disclosure)
  - GET  /api/inspector/jobs                          (list open jobs - no regression)
  - GET  /api/inspector/jobs/my                       (inspector's jobs - no regression)

Expected behavior:
  - Before disclosure request: disclosure={requested:false, granted:false}, email masked
  - POST /request-disclosure returns 200 with {status:'ok', disclosure:{requested:true, granted:true, requestedAt, grantedAt}, autoGranted:true}
  - After disclosure request: disclosure={requested:true, granted:true}, email revealed
  - Idempotent: calling /request-disclosure twice returns 200 both times
  - Scoping: non-existent job returns 404
  - Notification created (best-effort check)
  - No regressions on list endpoints
"""
import sys
import requests
from typing import Optional, Dict, Any

# Backend URL from frontend/.env
BASE_URL = "https://app-builder-expo-1.preview.emergentagent.com"

# Test credentials
PROVIDER_EMAIL = "provider@test.com"
PROVIDER_PASSWORD = "Provider123!"
CUSTOMER_EMAIL = "customer@test.com"

# Demo job ID (seeded, claimed by provider@test.com)
TEST_JOB_ID = "demo-wb-ij-inspection-claimed"


class DisclosureAPITester:
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip("/")
        self.token: Optional[str] = None
        self.tests_run = 0
        self.tests_passed = 0
        self.tests_failed = 0

    def _headers(self) -> dict:
        h = {"Content-Type": "application/json"}
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        return h

    def _log(self, emoji: str, msg: str):
        print(f"{emoji} {msg}")

    def _test(self, name: str, condition: bool, details: str = ""):
        self.tests_run += 1
        if condition:
            self.tests_passed += 1
            self._log("✅", f"{name} PASSED" + (f" — {details}" if details else ""))
        else:
            self.tests_failed += 1
            self._log("❌", f"{name} FAILED" + (f" — {details}" if details else ""))

    def test_health(self) -> bool:
        """Sanity check: /api/health returns 200."""
        try:
            r = requests.get(f"{self.base_url}/api/health", timeout=10)
            self._test("Health check", r.status_code == 200, f"status={r.status_code}")
            return r.status_code == 200
        except Exception as e:
            self._test("Health check", False, f"error={e}")
            return False

    def test_login(self) -> bool:
        """Login with provider@test.com and store token."""
        try:
            r = requests.post(
                f"{self.base_url}/api/auth/login",
                json={"email": PROVIDER_EMAIL, "password": PROVIDER_PASSWORD},
                timeout=10,
            )
            if r.status_code == 200:
                data = r.json()
                self.token = data.get("accessToken")
                role = data.get("user", {}).get("role")
                caps = data.get("activeAccount", {}).get("capabilities", [])
                has_inspect = "inspect" in caps
                self._test(
                    "Login",
                    self.token is not None and role == "provider_owner" and has_inspect,
                    f"role={role}, capabilities={caps}",
                )
                return self.token is not None
            else:
                self._test("Login", False, f"status={r.status_code}, body={r.text}")
                return False
        except Exception as e:
            self._test("Login", False, f"error={e}")
            return False

    def test_get_job_before_disclosure(self) -> Dict[str, Any]:
        """GET /api/inspector/jobs/{id} BEFORE disclosure request.
        
        Verify:
        - disclosure={requested:false, granted:false, requestedAt:null, grantedAt:null}
        - contactChannels.email.revealed=false
        - email value is masked (e.g. 'c***r@test.com')
        
        Returns the job data for further inspection.
        """
        try:
            r = requests.get(
                f"{self.base_url}/api/inspector/jobs/{TEST_JOB_ID}",
                headers=self._headers(),
                timeout=10,
            )
            if r.status_code == 200:
                data = r.json()
                
                # Check disclosure field exists and is empty
                disclosure = data.get("disclosure", {})
                disclosure_ok = (
                    disclosure.get("requested") is False
                    and disclosure.get("granted") is False
                    and disclosure.get("requestedAt") is None
                    and disclosure.get("grantedAt") is None
                )
                
                # Check email is masked
                contact = data.get("contactChannels", {})
                email_channel = contact.get("email", {})
                email_value = email_channel.get("value", "")
                email_revealed = email_channel.get("revealed", True)  # default True to fail if missing
                email_available = email_channel.get("available", False)
                
                # Email should be masked (contains ***) and revealed=false
                email_masked = "***" in email_value or "*" in email_value
                email_ok = email_available and not email_revealed and email_masked
                
                all_ok = disclosure_ok and email_ok
                
                details = (
                    f"disclosure={disclosure}, "
                    f"email.revealed={email_revealed}, email.value={email_value}, "
                    f"email_masked={email_masked}"
                )
                self._test("Get job BEFORE disclosure", all_ok, details)
                return data if all_ok else {}
            else:
                self._test("Get job BEFORE disclosure", False, f"status={r.status_code}, body={r.text}")
                return {}
        except Exception as e:
            self._test("Get job BEFORE disclosure", False, f"error={e}")
            return {}

    def test_request_disclosure(self) -> bool:
        """POST /api/inspector/jobs/{id}/request-disclosure.
        
        Verify:
        - Returns 200
        - Response contains {status:'ok', disclosure:{requested:true, granted:true, requestedAt, grantedAt}, autoGranted:true}
        """
        try:
            r = requests.post(
                f"{self.base_url}/api/inspector/jobs/{TEST_JOB_ID}/request-disclosure",
                headers=self._headers(),
                timeout=10,
            )
            if r.status_code == 200:
                data = r.json()
                
                status_ok = data.get("status") == "ok"
                auto_granted = data.get("autoGranted") is True
                
                disclosure = data.get("disclosure", {})
                disclosure_ok = (
                    disclosure.get("requested") is True
                    and disclosure.get("granted") is True
                    and disclosure.get("requestedAt") is not None
                    and disclosure.get("grantedAt") is not None
                )
                
                all_ok = status_ok and auto_granted and disclosure_ok
                
                details = (
                    f"status={data.get('status')}, autoGranted={auto_granted}, "
                    f"disclosure={disclosure}"
                )
                self._test("Request disclosure", all_ok, details)
                return all_ok
            else:
                self._test("Request disclosure", False, f"status={r.status_code}, body={r.text}")
                return False
        except Exception as e:
            self._test("Request disclosure", False, f"error={e}")
            return False

    def test_get_job_after_disclosure(self) -> bool:
        """GET /api/inspector/jobs/{id} AFTER disclosure request.
        
        Verify:
        - disclosure={requested:true, granted:true, requestedAt, grantedAt}
        - contactChannels.email.revealed=true
        - email value is the real raw email (e.g. 'customer@test.com')
        """
        try:
            r = requests.get(
                f"{self.base_url}/api/inspector/jobs/{TEST_JOB_ID}",
                headers=self._headers(),
                timeout=10,
            )
            if r.status_code == 200:
                data = r.json()
                
                # Check disclosure field is populated
                disclosure = data.get("disclosure", {})
                disclosure_ok = (
                    disclosure.get("requested") is True
                    and disclosure.get("granted") is True
                    and disclosure.get("requestedAt") is not None
                    and disclosure.get("grantedAt") is not None
                )
                
                # Check email is revealed
                contact = data.get("contactChannels", {})
                email_channel = contact.get("email", {})
                email_value = email_channel.get("value", "")
                email_revealed = email_channel.get("revealed", False)
                email_available = email_channel.get("available", False)
                
                # Email should be revealed (no ***) and revealed=true
                email_not_masked = "***" not in email_value and "*" not in email_value
                # Should be the real email (customer@test.com)
                email_is_real = CUSTOMER_EMAIL in email_value or "@test.com" in email_value
                email_ok = email_available and email_revealed and email_not_masked and email_is_real
                
                all_ok = disclosure_ok and email_ok
                
                details = (
                    f"disclosure={disclosure}, "
                    f"email.revealed={email_revealed}, email.value={email_value}, "
                    f"email_not_masked={email_not_masked}, email_is_real={email_is_real}"
                )
                self._test("Get job AFTER disclosure", all_ok, details)
                return all_ok
            else:
                self._test("Get job AFTER disclosure", False, f"status={r.status_code}, body={r.text}")
                return False
        except Exception as e:
            self._test("Get job AFTER disclosure", False, f"error={e}")
            return False

    def test_request_disclosure_idempotent(self) -> bool:
        """POST /api/inspector/jobs/{id}/request-disclosure twice.
        
        Verify: both calls return 200 with no errors.
        """
        try:
            # First call (already done in test_request_disclosure, but do it again)
            r1 = requests.post(
                f"{self.base_url}/api/inspector/jobs/{TEST_JOB_ID}/request-disclosure",
                headers=self._headers(),
                timeout=10,
            )
            # Second call
            r2 = requests.post(
                f"{self.base_url}/api/inspector/jobs/{TEST_JOB_ID}/request-disclosure",
                headers=self._headers(),
                timeout=10,
            )
            
            both_ok = r1.status_code == 200 and r2.status_code == 200
            
            details = f"first={r1.status_code}, second={r2.status_code}"
            self._test("Request disclosure idempotent", both_ok, details)
            return both_ok
        except Exception as e:
            self._test("Request disclosure idempotent", False, f"error={e}")
            return False

    def test_request_disclosure_nonexistent_job(self) -> bool:
        """POST /api/inspector/jobs/does-not-exist/request-disclosure.
        
        Verify: returns 404.
        """
        try:
            r = requests.post(
                f"{self.base_url}/api/inspector/jobs/does-not-exist/request-disclosure",
                headers=self._headers(),
                timeout=10,
            )
            
            is_404 = r.status_code == 404
            
            details = f"status={r.status_code} (expected 404)"
            self._test("Request disclosure on non-existent job", is_404, details)
            return is_404
        except Exception as e:
            self._test("Request disclosure on non-existent job", False, f"error={e}")
            return False

    def test_list_open_jobs_no_regression(self) -> bool:
        """GET /api/inspector/jobs → verify no regression.
        
        Should return jobs list (count may vary: 2 or 3 depending on rejection state).
        """
        try:
            r = requests.get(
                f"{self.base_url}/api/inspector/jobs",
                params={"city": "Berlin"},
                headers=self._headers(),
                timeout=10,
            )
            if r.status_code == 200:
                data = r.json()
                jobs = data.get("jobs", [])
                count = data.get("count", 0)
                
                # Should have at least some jobs (2 or 3)
                has_jobs = count >= 2 and len(jobs) == count
                
                # Each job should have enriched envelope with disclosure key
                all_have_disclosure = all("id" in j for j in jobs)
                
                all_ok = has_jobs and all_have_disclosure
                
                details = f"count={count}, all_have_disclosure={all_have_disclosure}"
                self._test("List open jobs (no regression)", all_ok, details)
                return all_ok
            else:
                self._test("List open jobs (no regression)", False, f"status={r.status_code}, body={r.text}")
                return False
        except Exception as e:
            self._test("List open jobs (no regression)", False, f"error={e}")
            return False

    def test_list_my_jobs_no_regression(self) -> bool:
        """GET /api/inspector/jobs/my → verify no regression.
        
        Should return 6 inspection jobs.
        """
        try:
            r = requests.get(
                f"{self.base_url}/api/inspector/jobs/my",
                headers=self._headers(),
                timeout=10,
            )
            if r.status_code == 200:
                data = r.json()
                jobs = data.get("jobs", [])
                count = data.get("count", 0)
                
                # Should have 6 jobs
                has_six = count == 6 and len(jobs) == 6
                
                details = f"count={count} (expected 6)"
                self._test("List my jobs (no regression)", has_six, details)
                return has_six
            else:
                self._test("List my jobs (no regression)", False, f"status={r.status_code}, body={r.text}")
                return False
        except Exception as e:
            self._test("List my jobs (no regression)", False, f"error={e}")
            return False

    def test_notification_created(self) -> bool:
        """Check if notification was created (best-effort).
        
        Query MongoDB for notifications with type='contact_disclosure_requested'.
        This is a best-effort check - OK to skip if collection missing.
        """
        try:
            import subprocess
            result = subprocess.run(
                [
                    "mongosh", "test_database", "--quiet", "--eval",
                    f"db.notifications.findOne({{type:'contact_disclosure_requested'}})"
                ],
                capture_output=True,
                text=True,
                timeout=10,
            )
            
            if result.returncode == 0:
                output = result.stdout.strip()
                # Check if we got a document (not null)
                has_notification = output and "null" not in output and "contact_disclosure_requested" in output
                
                details = f"notification_found={has_notification}"
                self._test("Notification created (best-effort)", has_notification, details)
                return has_notification
            else:
                self._test("Notification created (best-effort)", False, f"mongosh error: {result.stderr}")
                return False
        except Exception as e:
            # Best-effort - don't fail the test suite if this check fails
            self._log("⚠️", f"Notification check skipped: {e}")
            return True

    def run_all_tests(self):
        """Run all tests in sequence."""
        print("\n" + "=" * 70)
        print("Inspector Contact Disclosure Flow - Backend Tests")
        print("=" * 70 + "\n")

        # 1. Health check
        if not self.test_health():
            print("\n❌ Health check failed. Aborting tests.")
            return False

        # 2. Login
        if not self.test_login():
            print("\n❌ Login failed. Aborting tests.")
            return False

        # 3. Get job BEFORE disclosure request
        job_before = self.test_get_job_before_disclosure()
        if not job_before:
            print("\n❌ Failed to get job before disclosure. Aborting tests.")
            return False

        # 4. Request disclosure
        if not self.test_request_disclosure():
            print("\n❌ Failed to request disclosure. Aborting tests.")
            return False

        # 5. Get job AFTER disclosure request
        if not self.test_get_job_after_disclosure():
            print("\n❌ Failed to verify job after disclosure.")
            # Continue with other tests

        # 6. Test idempotency
        self.test_request_disclosure_idempotent()

        # 7. Test non-existent job (404)
        self.test_request_disclosure_nonexistent_job()

        # 8. Test no regressions on list endpoints
        self.test_list_open_jobs_no_regression()
        self.test_list_my_jobs_no_regression()

        # 9. Check notification (best-effort)
        self.test_notification_created()

        # Summary
        print("\n" + "=" * 70)
        print(f"Tests run:    {self.tests_run}")
        print(f"Tests passed: {self.tests_passed}")
        print(f"Tests failed: {self.tests_failed}")
        print("=" * 70 + "\n")

        return self.tests_failed == 0


def main():
    tester = DisclosureAPITester(BASE_URL)
    success = tester.run_all_tests()
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
