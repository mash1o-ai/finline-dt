"""Optional offline response audit. Run from the repository root with the test dependencies."""
import csv
import re
import sys
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from openapi_schema_validator import OAS30Validator
from openapi_spec_validator import validate

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.main import create_app


def main():
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as directory:
        app = create_app(Path(directory) / "audit.sqlite")
        spec = app.openapi()
    validate(spec)
    validator = OAS30Validator(spec)
    operations = {(method.upper(), path): op for path, methods in spec["paths"].items()
                  for method, op in methods.items()}
    patterns = [(method, path, re.compile(re.sub(r"\{[^}]+\}", "[^/]+", path)))
                for method, path in operations]
    observed = Counter()
    failures = set()
    send = TestClient.send

    def check(client, request, **kwargs):
        response = send(client, request, **kwargs)
        if not request.url.path.startswith("/api/v1/"):
            return response
        key = next(((verb, path) for verb, path, regex in patterns
                    if request.method == verb and regex.fullmatch(request.url.path)), None)
        if not key:
            failures.add(("unmatched", request.method))
            return response
        status = str(response.status_code)
        observed[key, status] += 1
        contract = operations[key]["responses"].get(status)
        if status.startswith("4"):
            shape = spec["components"]["schemas"]["ApiError"]
        elif not contract:
            failures.add((*key, status, "undocumented status"))
            return response
        elif status == "204":
            if response.content:
                failures.add((*key, status, "unexpected body"))
            return response
        elif "application/octet-stream" in contract.get("content", {}):
            if not response.content or response.headers.get("content-type") != "application/octet-stream":
                failures.add((*key, status, "invalid download"))
            return response
        else:
            shape = contract["content"]["application/json"]["schema"]
        for error in validator.evolve(schema=shape).iter_errors(response.json()):
            failures.add((*key, status, str(error.path), str(error.validator)))
        return response

    with (ROOT / "docs/02-plan/completion-tracker.csv").open() as tracker:
        names = [r["automation_test"] for r in csv.DictReader(tracker) if r["automation_test"]]
    names.append("tests.test_inventory_acceptance.InventoryAcceptanceTest.test_model_replay")
    names.append("tests.test_inventory_acceptance.InventoryAcceptanceTest.test_processing_choice")
    names.append("tests.test_inventory_acceptance.InventoryAcceptanceTest.test_entry_review")
    names.append("tests.test_inventory_acceptance.InventoryAcceptanceTest.test_credit_review")
    names.append("tests.test_inventory_acceptance.InventoryAcceptanceTest.test_guidance")
    names.append("tests.test_inventory_acceptance.InventoryAcceptanceTest.test_advanced_planning")
    names.append("tests.test_inventory_acceptance.InventoryAcceptanceTest.test_review_tools")
    names.append("tests.test_inventory_acceptance.InventoryAcceptanceTest.test_inbox")
    names.append("tests.test_inventory_acceptance.InventoryAcceptanceTest.test_convert_and_compare")
    names.append("tests.test_family_planning_acceptance.FamilyPlanningAcceptanceTest.test_goal_review")
    names.append("tests.test_m1_api_contract")
    names.append("tests.test_inventory_acceptance.InventoryAcceptanceTest.test_portfolio_import")
    names.append("tests.test_inventory_acceptance.InventoryAcceptanceTest.test_nsdl_layout")
    names.append("tests.test_inventory_acceptance.InventoryAcceptanceTest.test_document_ai")
    names.append("tests.test_inventory_acceptance.InventoryAcceptanceTest.test_private_chat")
    names.append("tests.test_inventory_acceptance.InventoryAcceptanceTest.test_saved_hosted_rag")
    names.append("tests.test_dashboard_acceptance.DashboardAcceptanceTest.test_personal_impact")
    names.append("tests.test_dashboard_acceptance.DashboardAcceptanceTest.test_asset_groups")
    names.append("tests.test_dashboard_acceptance.DashboardAcceptanceTest.test_demo_reset")
    names.append("tests.test_family_dashboard_acceptance.FamilyDashboardAcceptanceTest.test_map_and_recovery_versions")
    names.append("tests.test_inventory_acceptance.InventoryAcceptanceTest.test_payslip_import")
    names.append("tests.test_inventory_acceptance.InventoryAcceptanceTest.test_document_plans")
    names.append("tests.test_inventory_acceptance.InventoryAcceptanceTest.test_saved_payslip")
    with patch.object(TestClient, "send", check):
        result = unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromNames(names))
    covered = {key for key, status in observed if status.startswith("2")}
    print(f"{sum(observed.values())} responses, {len(covered)}/{len(operations)} operations with success")
    for key in sorted(operations.keys() - covered):
        print("No observed success", *key)
    for issue in sorted(failures):
        print("Mismatch", *issue)
    return int(not result.wasSuccessful() or bool(failures) or covered != operations.keys())


if __name__ == "__main__":
    raise SystemExit(main())
