"""M1 family dashboard, current-permission exports and offline checks."""

import os
from datetime import UTC, datetime
from pathlib import Path
from socket import AF_INET, AF_INET6, socket
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.storage import migrate, provision


class FamilyDashboardAcceptanceTest(TestCase):
    password = "synthetic family dashboard passphrase"

    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.path = Path(directory) / "family-dashboard.sqlite"
        migrate(self.path)
        self.now = datetime(2027, 1, 5, tzinfo=UTC).timestamp()
        self.app = create_app(self.path, clock=lambda: self.now)
        for name in ("owner", "member", "outsider"):
            provision(self.path, name, self.password)
            setattr(self, name, self.sign_in(name))
        self.initialize_family()

    def sign_in(self, username):
        client = self.enterContext(TestClient(self.app))
        login = self.api(client, "POST", "/auth/session", {"username": username, "password": self.password})
        client.headers["X-CSRF-Token"] = login["csrf_token"]
        return client

    def initialize_family(self):
        self.family = self.api(self.owner, "POST", "/families", {"name": "Test family"}, 201)["id"]
        self.group = "/families/" + self.family
        self.invite = self.api(self.owner, "POST", self.group + "/invitations", {"username": "member"}, 201)["id"]

    def accept(self):
        self.api(self.member, "POST", f"/invitations/{self.invite}/accept")

    def api(self, client, method, path, body=None, status=200):
        response = client.request(method, "/api/v1" + path, json=body)
        self.assertEqual(response.status_code, status, response.text)
        return response.json() if response.content else None

    def item(self, name, amount, category="account"):
        item = self.api(self.owner, "POST", "/instruments", {
            "label": name, "category": category, "kind": name, "notes": "private notes",
        }, 201)["id"]
        for day in ("2026-12-01", "2027-01-05"):
            self.api(self.owner, "POST", f"/instruments/{item}/valuations", {"observed_on": day, "amount_paise": amount}, 201)
        return item

    def share(self, item, history=False):
        path = f"{self.group}/grants/{item}"
        disclosure = self.api(self.owner, "GET", path)
        self.api(self.owner, "PUT", path + ("?include_history=true" if history else ""), disclosure)
        return path

    def report(self, client=None, horizon=30):
        return self.api(client or self.member, "GET", self.group + f"/dashboard?horizon_days={horizon}")

    def request_export(self, client, family_id=None):
        return self.api(client, "POST", "/me/exports", {
            "password": self.password, "family_id": family_id,
        }, 201)["id"]

    def test_scope_switch_requires_membership(self):
        self.item("Private cash", 100_000)
        self.api(self.member, "GET", self.group + "/dashboard", status=404)
        self.accept()
        self.assertEqual(self.report()["scope"], "family")
        self.assertEqual(self.report()["positions"], [])
        own = self.api(self.owner, "GET", "/dashboard")
        self.assertEqual(own["scope"], "individual")
        self.assertEqual(own["current"]["net_worth_paise"], 100_000)
        self.api(self.outsider, "GET", self.group + "/dashboard", status=404)

    def test_received_and_projected_bill_gaps(self):
        self.accept()
        shared = self.item("Visibility only", 5_000_000)
        self.share(shared)
        payer = self.api(self.member, "GET", "/me")["id"]
        bill = self.api(self.owner, "POST", self.group + "/planning/records", {
            "kind": "bill", "label": "Family bill", "amount_paise": 4_500_000, "due_on": "2027-01-10", "payer_id": payer,
        }, 201)["id"]
        root = self.group + f"/planning/records/{bill}/contributions"
        keys = [str(uuid4()), str(uuid4())]
        for key, amount in zip(keys, (2_000_000, 1_500_000), strict=True):
            self.api(self.member, "PUT", f"{root}/{key}", {"amount_paise": amount, "pledged_on": "2027-01-06"}, 204)
        self.api(self.owner, "POST", f"{root}/{payer}/{keys[0]}/receive", status=204)
        result = self.report()
        self.assertEqual(result["current"]["net_worth_paise"], 5_000_000)
        row, = result["bills"]
        self.assertEqual((row["received_gap_paise"], row["projected_gap_paise"]), (2_500_000, 1_000_000))
        self.assertEqual(result["reminders"], [row])
        self.assertEqual(result["first_gap"], {"date": "2027-01-10", "projected_gap_paise": 1_000_000})
        self.assertEqual(result["recorded_activity"][-1]["received_paise"], 2_000_000)

    def test_private_balances_stay_in_individual_view(self):
        self.accept()
        self.item("Private deposit", 2_000_000, "investment")
        grant = self.share(self.item("Shared account", 5_000_000))
        self.assertEqual([row["label"] for row in self.report()["positions"]], ["Shared account"])
        self.api(self.owner, "DELETE", grant, status=204)
        self.assertEqual(self.report()["positions"], [])
        self.assertEqual(self.api(self.owner, "GET", "/dashboard")["current"]["net_worth_paise"], 7_000_000)

    def test_history_requires_explicit_consent_and_revokes(self):
        self.accept()
        shared = self.item("Shared account", 5_000_000)
        self.api(self.owner, "POST", f"/instruments/{shared}/events", {
            "label": "Private projected receipt", "kind": "earned_income",
            "due_on": "2027-01-10", "gross_paise": 250_000,
        }, 201)
        self.share(shared)
        self.assertIsNone(self.report()["history"][-2]["net_worth_paise"])
        grant = self.share(shared, history=True)
        self.assertEqual(self.report()["history"][-2]["net_worth_paise"], 5_000_000)
        self.assertEqual(self.report()["projection"], [])
        self.assertNotIn("Private projected receipt", str(self.report()))
        self.api(self.owner, "DELETE", grant, status=204)
        result = self.report()
        self.assertTrue(all(row["net_worth_paise"] is None for row in result["history"]))
        self.assertIsNone(result["current"]["net_worth_paise"])
        self.assertEqual(result["projection"], [])
        self.assertEqual(self.api(self.owner, "GET", "/dashboard")["history"][-2]["net_worth_paise"], 5_000_000)

    def test_revocation_excludes_item_from_family_outputs_and_deduplicates(self):
        self.accept()
        shared = self.item("Shared account", 5_000_000)
        grant = self.share(shared, history=True)
        joint = self.api(self.owner, "POST", self.group + "/planning/records", {
            "kind": "account", "label": "Canonical account", "amount_paise": 5_000_000, "observed_on": "2027-01-05",
        }, 201)["id"]
        self.api(self.owner, "PUT", self.group + f"/planning/records/{joint}/link", {"instrument_id": shared}, 204)
        self.assertEqual(self.report()["current"]["net_worth_paise"], 5_000_000)
        self.api(self.owner, "DELETE", grant, status=204)
        updated = self.report(horizon=90)
        self.assertEqual([row["label"] for row in updated["positions"]], ["Canonical account"])
        self.assertEqual((updated["reminders"], updated["projection"]), ([], []))
        self.assertNotIn("Shared account", str(self.api(self.member, "GET", "/me/exports/" + self.request_export(self.member, self.family))))
        self.assertEqual(self.api(self.owner, "GET", "/dashboard")["current"]["net_worth_paise"], 5_000_000)

    def test_export_rechecks_grants_membership_and_request_owner(self):
        self.accept()
        self.item("Private deposit", 123_000)
        grant = self.share(self.item("Shared account", 5_000_000), history=True)
        url = "/planning/report?family="+self.family
        preview = self.api(self.member,"GET",url)
        self.assertNotIn("Private deposit",str(preview))
        request_id = self.request_export(self.member, self.family)
        route = f"/me/exports/{request_id}"
        self.api(self.outsider, "GET", route, status=404)
        self.api(self.owner, "DELETE", grant, status=204)
        self.api(self.member,"GET",url+"&preview="+preview["preview"],status=409)
        regenerated = self.api(self.member, "GET", route)
        self.assertEqual(regenerated["positions"], [])
        self.assertNotIn("Private deposit", str(regenerated))
        personal = self.api(self.owner, "GET", "/me/exports/" + self.request_export(self.owner))
        self.assertIn("Private deposit", str(personal))
        self.assertNotIn("password_hash", str(personal))
        member_id = self.api(self.member, "GET", "/me")["id"]
        self.api(self.member, "DELETE", self.group + f"/members/{member_id}", status=204)
        self.api(self.member, "GET", route, status=404)
        self.now += 901
        self.api(self.owner, "GET", "/me/exports/" + request_id, status=404)

    def test_deletion_request_requires_passphrase_and_stays_pending(self):
        self.api(self.owner, "PUT", "/me/deletion-request", {"password": "wrong"}, 403)
        request = self.api(self.owner, "PUT", "/me/deletion-request", {"password": self.password})
        self.assertEqual(request["status"], "pending_policy_review")
        self.assertEqual(self.api(self.owner, "GET", "/me/deletion-request"), request)
        self.assertEqual(self.api(self.member, "GET", "/me/deletion-request")["status"], "not_requested")
        self.api(self.owner, "DELETE", "/me/deletion-request", status=204)
        self.assertEqual(self.api(self.owner, "GET", "/me/deletion-request")["status"], "not_requested")

    def test_local_two_account_workflow_with_network_blocked(self):
        real_connect = socket.connect
        real_connect_ex = socket.connect_ex

        def reject_ip(connect):
            def guarded(sock, address):
                if sock.family in {AF_INET, AF_INET6}:
                    raise AssertionError("Offline workflow attempted an IP connection")
                return connect(sock, address)
            return guarded

        with (patch.dict(os.environ, {"FINLIFE_DB": str(self.path)}, clear=True),
              patch.object(socket, "connect", reject_ip(real_connect)),
              patch.object(socket, "connect_ex", reject_ip(real_connect_ex))):
            self.app = create_app(self.path, clock=lambda: self.now)
            self.owner, self.member = self.sign_in("owner"), self.sign_in("member")
            self.initialize_family()
            self.accept()
            path = self.share(self.item("Offline savings", 200_000))
            self.assertEqual(self.report()["current"]["net_worth_paise"], 200_000)
            self.api(self.owner, "DELETE", path, status=204)
            self.assertEqual(self.report()["positions"], [])
            self.api(self.member, "DELETE", "/auth/session", status=204)
            self.api(self.member, "GET", "/me", status=401)

    def test_family_explanation(self):
        self.accept()
        self.item("Private salary",123456,"income")
        payer = self.api(self.member,"GET","/me")["id"]
        bill = self.api(self.owner,"POST",self.group+"/planning/records",{
            "kind":"bill","label":"Rent","amount_paise":500000,"due_on":"2027-01-10","payer_id":payer},201)["id"]
        self.api(self.member,"PUT",self.group+f"/planning/records/{bill}/contributions/{uuid4()}",
                 {"amount_paise":200000,"pledged_on":"2027-01-06"},204)
        path = "/assistant/explain?family_id="+self.family
        self.api(self.outsider,"GET",path,status=404)
        result = self.api(self.member,"GET",path)
        self.assertEqual(result["gap_paise"],300000)
        self.assertEqual(result["inputs"][0]["eligible_pledged_paise"],200000)
        self.assertNotIn("salary",str(result))
        self.assertNotIn("123456",str(result))

    def test_map_and_recovery_versions(self):
        self.accept()
        path = "/me/finances"
        self.api(self.owner,"POST",path+"/demo",status=204)
        original = self.api(self.owner,"GET","/dashboard")
        nodes = {n["label"]:n for n in original["map_records"]}
        home = nodes["Demo · Rental flat"]["id"]
        self.assertEqual(nodes["Demo · Rent received"]["parent"],home)
        self.assertIsNone(nodes["Demo · Rent paid"]["parent"])
        self.share(home)
        branches = self.report()["branches"]
        self.assertEqual({b["name"] for b in branches},{"owner","member","Shared household"})
        self.assertNotIn("Mortgage",str(branches))
        self.assertNotIn(home,str(branches))
        self.assertIn("Rental flat",str(branches))
        doc = self.owner.post("/api/v1/documents",data={"instrument_id":home,"kind":"Statement"},
                              files={"file":("fixture.txt",b"Balance: 1000","application/octet-stream")})
        self.assertEqual(doc.status_code,201)
        def reset():
            state = self.api(self.owner,"GET",path)
            self.api(self.owner,"POST",path+"/reset",dict(password=self.password,confirmation="RESET",
                     snapshot=state["snapshot"]),204)
        reset()
        version, = self.api(self.owner,"GET",path)["versions"]
        self.assertEqual(version["expires"]-version["created"],30*86400)
        route = path + "/versions/" + version["id"] + "/restore"
        body = dict(password=self.password,confirmation="RESTORE")
        self.assertEqual(self.api(self.member,"GET",path)["versions"],[])
        self.api(self.member,"POST",route,body,404)
        self.item("New cash",1000)
        self.api(self.owner,"POST",route,body,409)
        reset()
        self.assertEqual(len(self.api(self.owner,"GET",path)["versions"]),2)
        self.api(self.owner,"POST",route,body,204)
        recovered = self.api(self.owner,"GET","/dashboard")
        for field in ("monthly_cash_flow","current","components","map_records"):
            self.assertEqual(recovered[field],original[field])
        self.assertEqual(self.report()["positions"],[])
        self.assertEqual(self.api(self.owner,"GET","/documents")[0]["id"],doc.json()["id"])
        reset()
        self.now = version["expires"]
        self.owner = self.sign_in("owner")
        self.assertEqual(self.api(self.owner,"GET",path)["versions"],[])
        self.api(self.owner,"POST",route,body,404)
