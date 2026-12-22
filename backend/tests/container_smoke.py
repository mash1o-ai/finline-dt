"""Exercise the deployed M0 stack through Nginx with a synthetic account."""
import json
import sys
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
    call("/api/v1/auth/session", "DELETE", 204, headers={"X-CSRF-Token": session["csrf_token"], "Origin": origin})
    call("/api/v1/me", expected=401)
    print("Nginx UI, proxied sessions, protected record, diagnostics and sign-out passed.")


if __name__ == "__main__":
    verify(*sys.argv[1:])
