"""Exercise the deployed M1 and M2 stack through Nginx with a synthetic account."""
import json
import sys
import os
from datetime import datetime, timedelta, UTC
from http.cookiejar import CookieJar
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener


def verify(origin, public_origin=None):
    client = build_opener(HTTPCookieProcessor(CookieJar()))
    session_cookie = None

    def call(path, method="GET", expected=200, payload=None, headers=None):
        nonlocal session_cookie
        headers = dict(headers or {})
        if public_origin:
            headers["Origin"] = public_origin
            if session_cookie:
                headers["Cookie"] = session_cookie
        request = Request(origin + path, data=payload, method=method, headers=headers)
        try:
            with client.open(request, timeout=5) as response:
                assert response.status == expected, path
                if public_origin and path == "/api/v1/auth/session":
                    cookie = response.headers["Set-Cookie"]
                    attributes = {part.strip().lower() for part in cookie.split(";")[1:]}
                    assert {"secure", "httponly", "samesite=strict", "path=/"} <= attributes
                    session_cookie = cookie.split(";", 1)[0] if method == "POST" else None
                return response.read()
        except HTTPError as error:
            assert error.code == expected, (path, error.code)
            return error.read()

    assert b"FinLife" in call("/")
    assert b"/api/openapi.json" in call("/api/docs")
    assert "/api/v1/health" in json.loads(call("/api/openapi.json"))["paths"]
    assert call("/api/docs-assets/swagger-ui-bundle.js")
    assert json.loads(call("/api/v1/health")) == {"status": "ok"}
    call("/api/v1/me", expected=401)
    session = json.loads(call(
        "/api/v1/auth/session", "POST",
        payload=json.dumps({"username": "container-smoke", "password": "synthetic container passphrase"}).encode(),
        headers={"Origin": origin, "Content-Type": "application/json"},
    ))
    assert json.loads(call("/api/v1/me"))["id"] == session["id"]
    assert json.loads(call(f"/api/v1/synthetic/{session['id']}"))["label"] == "Protected synthetic record"
    assert json.loads(call("/api/v1/me/activity"))
    if os.getenv("FINLIFE_TEST_M1") == "1":
        # Only enable writes against an isolated smoke-test project.
        day = datetime.now(UTC).date()
        headers = {"Origin": public_origin or origin, "Content-Type": "application/json",
                   "X-CSRF-Token": session["csrf_token"], "Idempotency-Key": "smoke-loan-" + day.isoformat()}
        plan = dict(label="Smoke loan", kind="Home loan", rate_type="floating", principal=300000,
                    percent="0", months=3, effective_on=day.isoformat(),
                    first_due=(day + timedelta(days=3)).isoformat(), source="Synthetic")
        def submit():
            return json.loads(call("/api/v1/loan-plans", "POST", 200, json.dumps(plan).encode(), headers))
        result = submit()
        if "schedule" in result:
            plan["approved"] = result["schedule"]
            result = submit()
        loan = result["instrument_id"]
        rows = [row for row in json.loads(call("/api/v1/occurrences")) if row["instrument_id"] == loan]
        assert len(rows) == 3 and all(row["gross_paise"] == 100000 for row in rows)
        dashboard = json.loads(call("/api/v1/dashboard?horizon_days=90"))
        assert any(item["id"] == loan and item["amount_paise"] == 300000 for item in dashboard["items"])
        assert any(event["instrument_id"] == loan for row in dashboard["forecast"]["series"] for event in row["events"])
        # A statement can be reviewed without replacing the confirmed schedule.
        boundary = "finlife-smoke-boundary"
        parts = (f'--{boundary}\r\nContent-Disposition: form-data; name="instrument_id"\r\n\r\n{loan}\r\n'
                 f'--{boundary}\r\nContent-Disposition: form-data; name="kind"\r\n\r\nStatement\r\n'
                 f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="sample.txt"\r\n'
                 f'Content-Type: text/plain\r\n\r\nBalance: 3000\r\n--{boundary}--\r\n')
        upload = {**headers, "Content-Type": "multipart/form-data; boundary=" + boundary}
        doc = json.loads(call("/api/v1/documents", "POST", 201, parts.encode(), upload))
        assert doc["instrument_id"] == loan and doc["fields"][0]["value"] == "3000"
        assert call("/api/v1/documents/" + doc["id"] + "/content") == b"Balance: 3000"
        assert len(json.loads(call("/api/v1/documents"))) == 1
        print("M2 private upload, evidence and binary download passed.")
        print("M1 loan schedule, calendar, dashboard and forecast passed.")
    call("/api/v1/auth/session", "DELETE", 204, headers={"X-CSRF-Token": session["csrf_token"], "Origin": origin})
    call("/api/v1/me", expected=401)
    print("Nginx UI, proxied sessions, protected record, diagnostics and sign-out passed.")


if __name__ == "__main__":
    verify(*sys.argv[1:])
