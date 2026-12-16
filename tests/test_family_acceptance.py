"""M1 account isolation, recipient-bound invites and membership acceptance."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase

from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.storage import migrate, provision

PASSWORD = "synthetic family acceptance passphrase"


class FamilyAcceptanceTest(TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.database = Path(stack.enter_context(TemporaryDirectory())) / "family.sqlite"
        self.now = 1_800_000_000
        migrate(self.database)
        for username in ("owner", "recipient", "outsider"):
            provision(self.database, username, PASSWORD)
        self.app = create_app(self.database, clock=lambda: self.now)
        self.clients = {}
        self.sessions = {}
        for username in ("owner", "recipient", "outsider"):
            self.clients[username] = stack.enter_context(TestClient(self.app))
            self.login(username)
        self.family = self.write("owner", "POST", "/families", {"name": "Acceptance family"}, 201).json()
        self.path = "/families/" + self.family["id"]

    def login(self, username):
        response = self.clients[username].post("/api/v1/auth/session", json={
            "username": username, "password": PASSWORD,
        })
        self.assertEqual(response.status_code, 200, response.text)
        self.sessions[username] = response.json()

    def write(self, username, method, path, body=None, status=200):
        response = self.clients[username].request(
            method, "/api/v1" + path, json=body,
            headers={"X-CSRF-Token": self.sessions[username]["csrf_token"]},
        )
        self.assertEqual(response.status_code, status, response.text)
        return response

    def read(self, username, path, status=200):
        response = self.clients[username].get("/api/v1" + path)
        self.assertEqual(response.status_code, status, response.text)
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        return response.json()

    def invite(self, username="recipient", by="owner"):
        return self.write(by, "POST", self.path + "/invitations", {"username": username}, 201).json()

    def accept(self, invitation, username="recipient", status=200):
        return self.write(username, "POST", "/invitations/" + invitation["id"] + "/accept", status=status)

    def test_account_isolation(self):
        expired = self.invite()
        self.now = expired["expires_at"]
        for username in self.clients:
            self.login(username)
        self.accept(expired, status=409)
        self.read("recipient", self.path, 404)
        self.assertEqual(self.read("recipient", "/invitations"), [])
        self.assertEqual(self.read("owner", self.path + "/invitations"), [])
        self.accept(self.invite())
        for caller, other in (("owner", "recipient"), ("recipient", "owner")):
            self.read(caller, "/synthetic/" + self.sessions[caller]["id"])
            self.read(caller, "/synthetic/" + self.sessions[other]["id"], 404)
        self.read("outsider", "/synthetic/" + self.sessions["recipient"]["id"], 404)
        self.assertEqual(self.clients["owner"].post("/api/v1/families", json={"name": "Denied"}).status_code, 403)
        response = self.clients["owner"].post(
            "/api/v1/families", json={"name": "Denied"},
            headers={"X-CSRF-Token": self.sessions["owner"]["csrf_token"], "Origin": "https://unrelated.test"},
        )
        self.assertEqual(response.status_code, 403)
        with TestClient(self.app) as anonymous:
            self.assertEqual(anonymous.get("/api/v1/families").status_code, 401)

    def test_recipient_bound_invitation(self):
        revoked = self.invite("  RECIPIENT  ")
        self.assertEqual(revoked["expires_at"] - self.now, 7 * 24 * 60 * 60)
        self.assertEqual(self.read("outsider", "/invitations"), [])
        self.accept(revoked, "outsider", 404)
        self.write("outsider", "DELETE", "/invitations/" + revoked["id"], status=404)
        self.write("owner", "DELETE", "/invitations/" + revoked["id"], status=204)
        self.accept(revoked, status=409)
        superseded = self.invite()
        current = self.invite()
        self.accept(superseded, status=409)
        self.assertEqual([i["id"] for i in self.read("recipient", "/invitations")], [current["id"]])
        # Two requests on the same session race using independent test clients.
        first = self.clients["recipient"]
        second = TestClient(self.app, cookies=dict(first.cookies))
        headers = {"X-CSRF-Token": self.sessions["recipient"]["csrf_token"]}
        route = "/api/v1/invitations/" + current["id"] + "/accept"
        with ThreadPoolExecutor(max_workers=2) as executor:
            pending = [executor.submit(client.post, route, headers=headers) for client in (first, second)]
            replies = [future.result(timeout=10) for future in pending]
        self.assertEqual([response.status_code for response in replies], [200, 200])
        with sqlite3.connect(self.database) as database:
            self.assertEqual(database.execute(
                "SELECT count(*) FROM family_membership WHERE family_id = ? AND account_id = ?",
                (self.family["id"], self.sessions["recipient"]["id"]),
            ).fetchone(), (1,))
        self.accept(current)
        self.assertEqual(self.read("recipient", "/invitations"), [])
        self.write("recipient", "DELETE", self.path + "/members/" + self.sessions["recipient"]["id"], status=204)
        self.accept(current, status=409)
        renewed = self.invite()
        self.accept(renewed)
        self.accept(current, status=409)

    def test_membership_departure_and_transfer(self):
        invite = self.invite()
        self.read("recipient", self.path, 404)
        self.accept(invite)
        self.assertEqual(self.read("recipient", self.path)["role"], "member")
        self.read("recipient", self.path + "/members", 403)
        self.read("recipient", self.path + "/invitations", 403)
        self.write("recipient", "POST", self.path + "/invitations", {"username": "outsider"}, 403)
        owner_path = self.path + "/members/" + self.sessions["owner"]["id"]
        self.write("recipient", "DELETE", owner_path, status=403)
        self.write("owner", "DELETE", owner_path, status=409)
        self.write("owner", "POST", self.path + "/admin-transfer",
                   {"account_id": self.sessions["outsider"]["id"]}, 404)
        self.write("owner", "POST", self.path + "/admin-transfer",
                   {"account_id": self.sessions["recipient"]["id"]})
        members = self.read("recipient", self.path + "/members")
        self.assertEqual([m["username"] for m in members if m["role"] == "admin"], ["recipient"])
        self.read("owner", self.path + "/members", 403)
        self.write("owner", "DELETE", owner_path, status=204)
        self.read("owner", self.path, 404)
        self.assertEqual(self.read("owner", "/families"), [])
        self.read("owner", "/synthetic/" + self.sessions["owner"]["id"])
        self.read("recipient", "/synthetic/" + self.sessions["owner"]["id"], 404)
        extra = self.invite("outsider", by="recipient")
        self.accept(extra, username="outsider")
        self.write("recipient", "DELETE", self.path + "/members/" + self.sessions["outsider"]["id"], status=204)
        self.read("outsider", self.path, 404)
        self.read("outsider", "/synthetic/" + self.sessions["outsider"]["id"])
