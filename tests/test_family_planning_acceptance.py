"""M1 joint ownership and funding acceptance at the authenticated API boundary."""

from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.storage import migrate, provision


class FamilyPlanningAcceptanceTest(TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        database = Path(directory) / "planning.sqlite"
        migrate(database)
        password = "synthetic family plan passphrase"
        for username in ("admin", "member", "outsider"):
            provision(database, username, password)
        now = datetime(2027, 1, 5, tzinfo=UTC).timestamp()
        self.app = create_app(database, clock=lambda: now)
        for username in ("admin", "member", "outsider"):
            client = self.enterContext(TestClient(self.app))
            login = self.call(client, "POST", "/auth/session", {"username": username, "password": password})
            client.headers["X-CSRF-Token"] = login["csrf_token"]
            setattr(self, username, client)
            setattr(self, username + "_id", login["id"])
        self.family = self.call(self.admin, "POST", "/families", {"name": "Synthetic family"}, 201)["id"]
        self.base = f"/families/{self.family}/planning"
        self.invite(self.member, "member", accept=True)
        self.invite(self.outsider, "outsider")

    def call(self, client, method, path, data=None, status=200):
        result = client.request(method, "/api/v1" + path, json=data)
        self.assertEqual(result.status_code, status, result.text)
        return result.json() if result.content else None

    def invite(self, client, name, accept=False):
        invite = self.call(self.admin, "POST", f"/families/{self.family}/invitations", {"username": name}, 201)
        if accept:
            self.call(client, "POST", f"/invitations/{invite['id']}/accept")

    def create(self, kind, amount, **fields):
        return self.call(self.admin, "POST", self.base + "/records", {
            "label": "Shared " + kind, "kind": kind, "amount_paise": amount, **fields,
        }, 201)

    def instrument(self, client, kind, label):
        return self.call(client, "POST", "/instruments", {
            "category": kind, "kind": kind, "label": label, "notes": "Private bank reference",
        }, 201)["id"]

    def pledge(self, client, record, amount, date="2027-01-06", key=None):
        key = key or str(uuid4())
        self.call(client, "PUT", f"{self.base}/records/{record}/contributions/{key}",
                  {"amount_paise": amount, "pledged_on": date}, 204)
        return key

    def test_joint_records_count_once_and_payer_is_separate(self):
        asset = self.create("asset", 100_000_000, observed_on="2027-01-05")["id"]
        debt = self.create("liability", 30_000_000, observed_on="2027-01-05")["id"]
        for record, kind in ((asset, "asset"), (debt, "liability")):
            for client in (self.admin, self.member):
                item = self.instrument(client, kind, "Private duplicate")
                self.call(client, "PUT", f"{self.base}/records/{record}/link", {"instrument_id": item}, 204)
        for account in (self.admin_id, self.member_id):
            self.call(self.admin, "PUT", f"{self.base}/records/{debt}/ownership/{account}",
                      {"share_bps": 5000, "can_edit": False}, 204)
        bill = self.create("bill", 4_500_000, due_on="2027-01-10", payer_id=self.member_id, joint_record_id=debt)
        self.call(self.admin, "POST", self.base + "/records", {
            "kind": "bill", "label": "Duplicate", "amount_paise": 4_500_000,
            "joint_record_id": debt, "due_on": "2027-01-10",
        }, 409)
        payment = {"revision": bill["revision"], "amount_paise": 4_500_000}
        path = f"{self.base}/records/{bill['id']}/payments"
        self.call(self.member, "POST", path, payment, 204)
        self.call(self.member, "POST", path, payment, 409)
        result = self.call(self.member, "GET", self.base)
        self.assertEqual(result["joint_totals"], {
            "assets_paise": 100_000_000, "liabilities_paise": 30_000_000, "net_worth_paise": 70_000_000,
            "missing_count": 0,
        })
        rows = {row["id"]: row for row in result["records"]}
        self.assertEqual(rows[asset]["linked_count"], 2)
        self.assertEqual(rows[debt]["linked_count"], 2)
        self.assertEqual([row["share_bps"] for row in rows[debt]["ownership"]], [5000, 5000])
        self.assertEqual((rows[bill["id"]]["payer_id"], rows[bill["id"]]["paid_paise"]), (self.member_id, 4_500_000))
        self.assertNotIn("Private duplicate", str(result))

    def test_shared_edit_enforces_permission_and_audits(self):
        record = self.create("asset", 100_000, observed_on="2027-01-05")
        path = f"{self.base}/records/{record['id']}"
        body = {"kind": "asset", "label": "Shared asset", "amount_paise": 120_000,
                "observed_on": "2027-01-05", "revision": record["revision"]}
        self.call(self.member, "PATCH", path, body, 403)
        self.call(self.outsider, "PATCH", path, body, 404)
        self.call(self.admin, "PUT", path + "/ownership/" + self.member_id,
                  {"share_bps": 5000, "can_edit": True}, 204)
        result = self.call(self.member, "PATCH", path, body)
        self.assertEqual(result["amount_paise"], 120_000)
        self.call(self.member, "PATCH", path, body, 409)
        self.call(self.outsider, "GET", path + "/history", status=404)
        history = self.call(self.admin, "GET", path + "/history")
        self.assertEqual((history[0]["actor"], history[0]["changed_at"]), ("member", 1799107200))
        self.assertEqual(history[0]["details"]["before"]["amount_paise"], 100_000)
        self.assertEqual(history[0]["details"]["after"]["amount_paise"], 120_000)

    def test_pledge_never_exposes_private_source(self):
        private = self.instrument(self.member, "income", "Private gig earnings")
        bill = self.create("bill", 1_000_000, due_on="2027-01-10")["id"]
        key = self.pledge(self.member, bill, 500_000)
        self.pledge(self.member, bill, 500_000, key=key)
        self.call(self.member, "PUT", f"{self.base}/records/{bill}/contributions/{uuid4()}",
                  {"amount_paise": 500_000, "pledged_on": "2027-01-06", "source_id": private}, 422)
        result = self.call(self.admin, "GET", self.base)
        row, = result["records"]
        self.assertEqual(row["projected_gap_paise"], 500_000)
        self.assertEqual(len(row["contributions"]), 1)
        self.assertNotIn(private, str(result))
        self.assertNotIn("Private gig earnings", str(result))

    def test_goal_review(self):
        private = self.instrument(self.member,"income","Private salary")
        goal = self.create("goal",5000000,due_on="2027-01-10")["id"]
        received = self.pledge(self.member,goal,2000000)
        pending = self.pledge(self.member,goal,1500000)
        root = f"{self.base}/records/{goal}/contributions/{self.member_id}"
        self.call(self.admin,"POST",f"{root}/{received}/receive",status=204)
        path = "/planning/report?family="+self.family
        report = self.call(self.admin,"GET",path)
        row, = report["data"]["goals"]
        self.assertEqual([row[k] for k in ("received_paise","eligible_pledged_paise","received_gap_paise",
                                            "projected_gap_paise")],[2000000,1500000,3000000,1500000])
        self.assertNotIn(private,str(report))
        self.assertNotIn("Private salary",str(report))
        self.call(self.member,"POST",f"{root}/{pending}/withdraw",status=204)
        self.call(self.admin,"GET",path+"&preview="+report["preview"],status=409)
        self.assertEqual(self.call(self.admin,"GET",path)["data"]["goals"][0]["eligible_pledged_paise"],0)

    def test_shared_bill_funding_and_membership_continuity(self):
        bill = self.create("bill", 4_500_000, due_on="2027-01-10", payer_id=self.member_id)["id"]
        savings = self.instrument(self.admin, "account", "Visibility only savings")
        self.call(self.admin, "POST", f"/instruments/{savings}/valuations",
                  {"observed_on": "2027-01-05", "amount_paise": 10_000_000}, 201)
        grant_path = f"/families/{self.family}/grants/{savings}"
        preview = self.call(self.admin, "GET", grant_path)
        self.call(self.admin, "PUT", grant_path, preview)
        self.call(self.outsider, "GET", self.base, status=404)
        received = self.pledge(self.admin, bill, 2_000_000)
        receive_path = f"{self.base}/records/{bill}/contributions/{self.admin_id}/{received}/receive"
        self.call(self.member, "POST", receive_path, status=204)
        self.call(self.member, "POST", receive_path, status=204)
        self.pledge(self.member, bill, 1_500_000)
        self.pledge(self.admin, bill, 9_000_000, "2027-01-11")
        row, = self.call(self.member, "GET", self.base)["records"]
        self.assertEqual((row["received_paise"], row["received_gap_paise"], row["projected_gap_paise"]),
                         (2_000_000, 2_500_000, 1_000_000))
        goal = self.create("goal", 500_000, due_on="2027-01-10")["id"]
        goal_pledge = self.pledge(self.member, goal, 200_000)
        self.call(self.member, "POST", f"{self.base}/records/{goal}/contributions/{self.member_id}/{goal_pledge}/withdraw",
                  status=204)
        self.call(self.member, "DELETE", f"/families/{self.family}/members/{self.member_id}", status=204)
        self.call(self.member, "GET", self.base, status=404)
        self.invite(self.member, "member", accept=True)
        records = {row["id"]: row for row in self.call(self.admin, "GET", self.base)["records"]}
        self.assertIsNone(records[bill]["payer"])
        self.assertEqual(records[bill]["projected_gap_paise"], 2_500_000)
        self.assertEqual(records[goal]["projected_gap_paise"], 500_000)

    def profile(self, model):
        path = "/model-profiles"
        p = self.call(self.admin, "POST", path, {"model": model}, 201)
        url = path + "/" + p["id"]
        self.call(self.admin, "POST", url+"/actions", {"action":"activate"}, 409)
        checked = self.call(self.admin, "POST", url+"/actions", {"action":"test"})
        self.assertEqual(checked["status"], "tested")
        self.call(self.admin, "POST", url+"/actions", {"action":"activate"})
        return url

    def test_model_switch(self):
        account = self.instrument(self.admin, "account", "Bank")
        self.call(self.admin, "POST", "/instruments/"+account+"/valuations",
                  {"observed_on":"2027-01-05", "amount_paise": 123400}, 201)
        before = self.call(self.admin, "GET", "/forecast")
        decision = {"scope":"forecast", "decision":"allow_once"}
        first = self.profile("brief")
        a = self.call(self.admin, "POST", first+"/consents", decision)
        second = self.profile("detailed")
        b = self.call(self.admin, "POST", second+"/consents", decision)
        self.assertEqual(a["facts"], b["facts"])
        self.assertEqual(a["facts"]["opening_paise"], 123400)
        self.assertNotEqual(a["summary"], b["summary"])
        self.assertEqual(b["model"], "detailed")
        record = self.call(self.admin, "POST", second+"/consents",
                           dict(decision, scope="record", resource_id=account))
        self.assertEqual(record["facts"], {"value_paise":123400})
        file = self.admin.post("/api/v1/documents", data={"instrument_id":account, "kind":"Statement"},
                               files={"file":("private.txt",b"Balance: 1234","text/plain")}).json()
        doc = dict(decision, scope="document", resource_id=file["id"])
        evidence = self.call(self.admin, "POST", second+"/consents", doc)
        self.assertEqual(evidence["facts"], {"extracted_fields":1})
        self.assertNotIn("private.txt", str(evidence))
        self.call(self.admin, "DELETE", "/documents/"+file["id"], status=204)
        self.call(self.admin, "POST", second+"/consents", doc, 404)
        self.assertEqual(before, self.call(self.admin, "GET", "/forecast"))
        self.call(self.admin, "POST", first+"/consents", decision, 409)
        self.assertEqual(self.call(self.member, "GET", "/model-profiles"), [])
        self.call(self.member, "DELETE", second, status=404)
        self.call(self.admin, "POST", second+"/actions", {"action":"disable"})
        self.call(self.admin, "POST", second+"/consents", decision, 409)
        self.call(self.admin, "DELETE", second, status=204)

    def test_hosted_decline(self):
        from unittest.mock import patch
        with patch("socket.socket.connect", side_effect=AssertionError("unexpected network")) as connect:
            url = self.profile("hosted-demo")
            result = self.call(self.admin, "POST", url+"/consents", {"decision":"decline","scope":"forecast"})
            self.assertEqual(result["facts"], {})
            self.call(self.admin, "POST", url+"/consents", {"decision":"allow_once","scope":"forecast"}, 403)
            self.call(self.admin, "POST", "/model-profiles", {"model":"brief","api_key":"disallowed"}, 422)
            connect.assert_not_called()

    def test_model_family_scope(self):
        private = self.instrument(self.member, "account", "Secret bank")
        bill = self.create("bill", 1000000, due_on="2027-01-10")["id"]
        self.pledge(self.member, bill, 500000)
        path = self.profile("brief")+"/consents"
        decision = {"decision":"allow_once","scope":"family","resource_id":self.family}
        result = self.call(self.admin, "POST", path, decision)
        self.assertEqual(result["facts"], {"pledged_paise":500000,"projected_gap_paise":500000})
        self.assertNotIn(private, str(result))
        self.assertNotIn("Secret bank", str(result))
        self.call(self.admin, "POST", path, dict(decision,scope="record",resource_id=private), 404)
        self.call(self.admin, "POST", path, dict(decision,resource_id="other"), 404)
        self.call(self.admin, "POST", path, {"decision":"revoke"}, 200)
        self.assertEqual(self.call(self.admin, "GET", "/model-profiles")[0]["decision"], "revoke")
