"""Individual dashboard cases for the M1 feature gate."""

from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.storage import migrate, provision


class DashboardAcceptanceTest(TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        path = Path(directory) / "dashboard.sqlite"
        migrate(path)
        self.password = "synthetic dashboard test passphrase"
        for name in ("dashboard", "other"):
            provision(path, name, self.password)
        self.app = create_app(path, clock=lambda: datetime(2027, 12, 4, tzinfo=UTC).timestamp())
        self.client = self.sign_in("dashboard")

    def sign_in(self, username):
        client = self.enterContext(TestClient(self.app))
        response = client.post("/api/v1/auth/session", json={"username": username, "password": self.password})
        self.assertEqual(response.status_code, 200)
        client.headers["X-CSRF-Token"] = response.json()["csrf_token"]
        return client

    def post(self, path, body, headers=None):
        response = self.client.post("/api/v1" + path, json=body, headers=headers)
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def item(self, category, kind, **terms):
        return self.post("/instruments", {"label": kind, "category": category, "kind": kind, **terms})["id"]

    def value(self, item, amount, day="2027-12-04"):
        self.post(f"/instruments/{item}/valuations", {"observed_on": day, "amount_paise": amount})

    def event(self, item, kind, amount, due="2027-12-05", **terms):
        return self.post(f"/instruments/{item}/events", {
            "label": kind, "kind": kind, "due_on": due, "gross_paise": amount, **terms,
        })

    def settle(self, occurrence, amount):
        self.post(f"/occurrences/{occurrence['id']}/settlements", {
            "revision": occurrence["revision"], "settled_on": "2027-12-04", "amount_paise": amount,
        }, {"Idempotency-Key": occurrence["id"]})

    def report(self, days=30):
        response = self.client.get(f"/api/v1/dashboard?horizon_days={days}")
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_net_worth_and_monthly_cash_flow(self):
        self.value(self.item("asset", "Property"), 385_000_000)
        self.value(self.item("liability", "Home loan"), 136_500_000)
        income = self.item("income", "Income")
        for item, kind, amount in [(income, "earned_income", 8_000_000), (income, "passive_income", 1_500_000),
                                   (self.item("bill", "Household"), "bill", 6_240_000)]:
            self.settle(self.event(item, kind, amount), amount)
        result = self.report()
        self.assertEqual(result["current"]["net_worth_paise"], 248_500_000)
        month = result["monthly_cash_flow"][-1]
        self.assertEqual((month["income_paise"], month["passive_paise"], month["surplus_paise"]),
                         (9_500_000, 1_500_000, 3_260_000))

    def test_gap_excludes_illiquid_assets_and_private_records(self):
        self.value(self.item("account", "Cash"), 500_000)
        self.value(self.item("asset", "Property"), 100_000_000)
        expected = self.event(self.item("bill", "Rent"), "bill", 1_000_000)
        result = self.report()
        self.assertEqual(result["forecast"]["first_gap"], {"date": "2027-12-05", "amount_paise": 500_000})
        self.assertEqual(result["forecast"]["series"][0]["events"][0]["id"], expected["id"])
        self.assertEqual(len(result["forecast"]["opening_observations"]), 1)
        second = self.sign_in("other").get("/api/v1/dashboard").json()
        self.assertEqual(second["items"], [])
        self.assertIsNone(second["forecast"]["starting_cash_paise"])

    def test_history_keeps_missing_month(self):
        account = self.item("account", "Cash")
        self.value(account, 20_000_000, "2027-10-01")
        self.value(account, 24_000_000)
        history = self.report()["history"][-3:]
        self.assertEqual([row["net_worth_paise"] for row in history], [20_000_000, None, 24_000_000])
        self.assertEqual(history[-1]["observed_on"], "2027-12-04")

    def test_projected_gap_matches_forecast(self):
        self.value(self.item("account", "Cash"), 2_000_000)
        self.event(self.item("bill", "Bill"), "bill", 3_000_000)
        self.event(self.item("income", "Salary"), "earned_income", 1_500_000, "2027-12-06")
        near, full = self.report(30), self.report(90)
        self.assertEqual(near["forecast"]["first_gap"], {"date": "2027-12-05", "amount_paise": 1_000_000})
        self.assertEqual(near["forecast"]["series"], full["forecast"]["series"])
        expected = self.client.get("/api/v1/forecast?horizon_days=30").json()
        self.assertEqual(near["forecast"], expected)

    def test_investments_show_contribution_and_unknown_holding(self):
        holding = self.item("investment", "Mutual fund", cost_basis_paise=4_000_000)
        self.value(holding, 5_000_000)
        contribution = self.event(holding, "investment_contribution", 500_000)
        bond = self.item("investment", "Custom bond")
        items = {item["id"]: item for item in self.report()["items"]}
        self.assertEqual(len(items), 2)
        self.assertEqual(items[bond]["value_status"], "missing")
        self.assertEqual(items[holding]["unrealized_gain_paise"], 1_000_000)
        self.assertEqual([entry["id"] for entry in items[holding]["upcoming"]], [contribution["id"]])

    def test_liabilities_separate_minimum_credit_and_schedule(self):
        card = self.item("liability", "Credit card", credit_limit_paise=10_000_000, minimum_due_paise=250_000)
        self.value(card, 5_000_000)
        loan = self.item("liability", "Home loan", rate_type="floating", next_reset_on="2028-01-01")
        self.event(loan, "debt_payment", 2_000_000)
        items = {item["id"]: item for item in self.report()["items"]}
        self.assertEqual((items[card]["amount_paise"], items[card]["minimum_due_paise"],
                          items[card]["available_credit_paise"]), (5_000_000, 250_000, 5_000_000))
        self.assertEqual((items[loan]["rate_type"], items[loan]["next_reset_on"]), ("floating", "2028-01-01"))
        self.assertEqual(items[loan]["upcoming"][0]["certainty"], "estimated")

    def test_asset_groups(self):
        home = self.item("asset", "Property")
        car = self.item("asset", "Vehicle")
        self.value(home, 1000000)
        rent = self.item("income", "Rent", asset_id=home)
        policy = self.item("insurance", "Insurance")
        link = f"/api/v1/assets/{home}/parts/{policy}"
        other = self.sign_in("other")
        self.assertEqual(other.post(link).status_code, 404)
        self.assertEqual(self.client.post(link).status_code, 204)
        move = f"/api/v1/assets/{car}/parts/{policy}"
        self.assertEqual(self.client.post(move).status_code, 409)
        self.assertEqual(self.client.post(link+"?remove=true").status_code, 204)
        self.assertEqual(self.client.post(move).status_code, 204)
        plan = dict(asset_id=home, kind="Home loan", label="Mortgage", rate_type="floating", principal=300000,
                    percent="0", months=3, effective_on="2027-12-04", first_due="2027-12-31", source="Statement")
        def loan(body):
            result = self.client.post("/api/v1/loan-plans", json=body, headers={"Idempotency-Key":"mortgage"})
            self.assertEqual(result.status_code, 200, result.text)
            return result.json()
        debt = loan(dict(plan, approved=loan(plan)["schedule"]))["instrument_id"]
        def cost(root, kind, repeat):
            return self.post(f"/assets/{root}/expenses", dict(kind=kind,label=kind,frequency=repeat,
                             starts_on="2027-12-20",amount_paise=1000,estimated=True))["id"]
        painting = cost(home, "Planned work", "once")
        cover = cost(home, "Home insurance", "yearly")
        service = cost(car, "Maintenance", "monthly")
        summary = self.client.get("/api/v1/inventory/summary").json()
        groups = {g["asset_id"]:g for g in summary["components"]}
        self.assertEqual(groups[home]["equity_paise"], 700000)
        self.assertEqual(set(groups[home]["part_ids"]), {debt,painting,cover,rent})
        self.assertEqual(set(groups[car]["part_ids"]), {service,policy})
        self.assertIsNone(groups[car]["equity_paise"])
        self.assertEqual(summary["net_worth_paise"], 700000)
        self.assertCountEqual(self.report()["components"], summary["components"])
        self.assertEqual(other.post("/api/v1/instruments",json=dict(label="Other",category="bill",
                         kind="Maintenance",asset_id=home)).status_code,404)
        self.assertEqual(other.get("/api/v1/instruments").json(),[])
        self.assertEqual(other.get("/api/v1/inventory/summary").json()["components"], [])
        self.assertEqual(sum(d["cash_change_paise"] for d in self.report()["forecast"]["series"]), -103000)

    def test_personal_impact(self):
        from unittest.mock import patch
        self.value(self.item("account","Cash"), 1000000)
        self.value(self.item("liability","Home loan",rate_type="floating",next_reset_on="2028-02-12"),400000)
        path = "/api/v1/assistant/"
        bill = dict(label="Streaming", kind="OTT subscription", starts_on="2027-12-05",
                    amount_paise=10000, frequency="monthly")
        cid = self.post("/assistant/subscriptions", bill)["id"]
        self.assertEqual(self.client.post(path+"subscriptions",json=bill).status_code,409)
        event = min(self.client.get("/api/v1/occurrences").json(),key=lambda e:e["due_on"])
        self.settle(event, 2000)
        baseline = self.report()
        self.assertEqual(baseline["recurring"][0]["due_paise"], 8000)
        def preview(**body):
            response = self.client.post(path+"impact-preview",json=body)
            self.assertEqual(response.status_code, 200, response.text)
            return response.json()
        offer = dict(topic="offer",subscription_id=cid,amount_paise=80000)
        self.assertEqual(preview(**offer)["facts"]["annual_saving_paise"],40000)
        self.assertEqual(self.sign_in("other").post(path+"impact-preview",json=offer).status_code,422)
        for topic,delta in [("trip",1000),("emi",2000)]:
            facts = preview(topic=topic,amount_paise=1000,months=2,starts_on="2027-12-31")["facts"]
            self.assertEqual(facts["closing_paise"]-facts["revised_closing_paise"],delta)
        from io import BytesIO
        with patch("backend.app.impact.build_opener") as opener:
            item = ("<item><title>India income tax changes</title><source>Example</source>"
                    "<link>https://news.google.com/example</link><pubDate>Fri, 03 Dec 2027 00:00:00 GMT</pubDate></item>")
            raw = "<rss><channel>"+item+item.replace("2027","2025")+item.replace("news.google.com","other.example")+"</channel></rss>"
            opener.return_value.open.side_effect = lambda *a,**kw: BytesIO(raw.encode())
            results = self.client.post(path+"india-news-preview").json()
            self.assertEqual([row["title"] for row in results],["India income tax changes"])
            self.assertNotIn("Streaming",str(opener.call_args_list))
        with patch("backend.app.impact.document_ai.provider_json",return_value={"answer":"Check your terms."}) as ask:
            self.assertEqual(preview(topic="audit")["perspectives"],{})
            provider = dict(provider="openai",model="example",api_key="test-only",allow_once=False)
            self.assertEqual(self.client.post(path+"impact-preview",json=dict(topic="audit",provider=provider)).status_code,403)
            ask.assert_not_called()
            self.assertEqual(self.client.put("/api/v1/hosted-model/mode",json={"mode":"hosted"}).status_code,200)
            pending = preview(topic="news",headline="RBI rate and tax",provider=dict(provider,preview_only=True))
            ask.assert_not_called()
            result = preview(topic="news",headline="RBI rate and tax",
                             provider=dict(provider,allow_once=True,approval=pending["approval"]))
            self.assertEqual(result["facts"],pending["evidence"])
            self.assertEqual(result["facts"]["rate_sensitive_loans"],1)
            self.assertEqual(result["facts"]["illustrative_25bp_annual_interest_paise"],1000)
            self.assertIn("2028-02-12"," ".join(result["tips"]))
            self.assertEqual(len(result["perspectives"]),2)
            self.assertEqual(ask.call_count,2)
            self.assertNotIn("Streaming",ask.call_args.args[-1])
        self.assertEqual(self.report(),baseline)
        self.assertEqual(self.client.post(f"/api/v1/commitments/{cid}/close").status_code,204)
        self.assertEqual(self.report()["recurring"],[])

    def test_demo_reset(self):
        path = "/api/v1/me/finances"
        demo, reset = path + "/demo", path + "/reset"
        other = self.sign_in("other")
        other.post("/api/v1/instruments", json=dict(label="Private", category="account", kind="Cash"))
        before = other.get("/api/v1/instruments").json()
        self.assertEqual(len(before), 1)
        self.assertEqual(other.post(demo).status_code, 409)
        family = self.post("/families", {"name":"Household"})
        self.assertEqual(self.client.post(demo,headers={"X-CSRF-Token":"invalid"}).status_code,403)
        self.assertEqual(self.client.post(demo).status_code,204)
        self.assertEqual(self.client.post(demo).status_code,409)
        report = self.report()
        self.assertEqual(report["monthly_cash_flow"][-1]["income_paise"],9500000)
        self.assertEqual(report["current"]["liabilities_paise"],180000000)
        self.assertTrue(any(len(g["part_ids"]) >= 4 for g in report["components"]))
        snapshot = self.client.get(path).json()["snapshot"]
        mortgage = next(i for i in report["items"] if i["kind"]=="Home loan")
        doc = self.client.post("/api/v1/documents",data={"instrument_id":mortgage["id"],"kind":"Statement"},
                               files={"file":("fixture.txt",b"EMI: 2000","application/octet-stream")})
        self.assertEqual(doc.status_code,201)
        body = dict(confirmation="RESET",password=self.password,snapshot=snapshot)
        self.assertEqual(self.client.post(reset,json=body).status_code,409)
        review = self.client.get(path).json()
        self.assertEqual(review["documents"],1)
        body.update(snapshot=review["snapshot"])
        self.assertEqual(self.client.post(reset,json=dict(body,confirmation="no")).status_code,422)
        self.assertEqual(self.client.post(reset,json=dict(body,password="incorrect")).status_code,403)
        self.assertEqual(self.client.post(reset,json=dict(body,owner_id="other")).status_code,422)
        self.assertEqual(self.client.post(reset,json=body,headers={"X-CSRF-Token":"invalid"}).status_code,403)
        self.assertEqual(self.client.get(path).json(),review)
        self.assertEqual(self.client.post(reset,json=body).status_code,204)
        for url in ("instruments","documents","occurrences","commitments"):
            self.assertEqual(self.client.get("/api/v1/"+url).json(),[])
        self.assertEqual(self.client.get("/api/v1/families").json()[0]["id"],family["id"])
        self.assertEqual(other.get("/api/v1/instruments").json(),before)
        self.assertEqual(self.client.post(demo).status_code,204)
        self.assertEqual(self.client.post(reset,json=body).status_code,409)
