"""Validate feature traceability and run registered application tests."""

import csv
import re
import sys
import unittest
from datetime import date
from pathlib import Path

from export_linear_issues import check as check_linear_export

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
REQUIREMENTS = DOCS / "01-requirements-gathering"
TRACKER = DOCS / "02-plan" / "completion-tracker.csv"
MILESTONES = {
    "M1": ("phase-1-personal-family-planning", date(2026, 12, 20)),
    "M2": ("phase-2-intelligence", date(2026, 12, 30)),
}
FIELDS = (
    "milestone branch target_date feature_id feature story_id user_story test_id "
    "test_level steps expected_result automation_test status completion_evidence"
).split()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate():
    brd = (REQUIREMENTS / "BRD.md").read_text(encoding="utf-8")
    feature_ids = set(re.findall(r"^\| (BR-\d+) \|", brd, re.M))
    specs = list((REQUIREMENTS / "features").glob("[0-9]*.md"))
    require(feature_ids == {f"BR-{p.name[:2]}" for p in specs}
            and len(feature_ids) == len(specs), "BRD and feature spec IDs differ")
    for spec in specs:
        content = spec.read_text(encoding="utf-8")
        require(f"**BR-{spec.name[:2]} " in content
                and "## Acceptance criteria" in content, f"Incomplete spec: {spec.name}")

    with TRACKER.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        require(reader.fieldnames == FIELDS, "Unexpected tracker columns")
        rows = list(reader)

    seen_stories, seen_tests, covered, automated = set(), set(), set(), {}
    for row in rows:
        story = row["story_id"]
        test = row["test_id"]
        feature = row["feature_id"]
        require(None not in row and all(v is not None for v in row.values()),
                f"Bad CSV row: {story}")
        require(feature in feature_ids, f"{story}: unknown feature")
        suffix = feature.removeprefix("BR-")
        require(re.fullmatch(rf"US-{suffix}-\d{{2}}", story)
                and test == story.replace("US-", "TC-", 1), f"{story}: ID mismatch")
        require(story not in seen_stories and test not in seen_tests, f"{story}: duplicate ID")
        seen_stories.add(story)
        seen_tests.add(test)
        covered.add(feature)
        require(all(row[k].strip() for k in ("feature", "user_story", "steps", "expected_result")),
                f"{story}: missing story or test detail")
        require(row["test_level"] in {"unit", "integration", "e2e", "access-control"},
                f"{story}: invalid test level")
        expected_phase = "M2" if feature in {"BR-05", "BR-06", "BR-07", "BR-13", "BR-14", "BR-15", "BR-16"} else "M1"
        branch, deadline = MILESTONES[expected_phase]
        require(row["milestone"] == expected_phase and row["branch"] == branch,
                f"{story}: invalid phase or branch")
        start = date(2026, 12, 4 if expected_phase == "M1" else 21)
        require(start <= date.fromisoformat(row["target_date"]) <= deadline,
                f"{story}: target outside milestone")
        require(row["status"] in {"Planned", "In progress", "Blocked", "Complete"},
                f"{story}: invalid status")
        selector = row["automation_test"].strip()
        if row["status"] == "Complete":
            require(selector and row["completion_evidence"].strip(),
                    f"{story}: completion requires an automated test and evidence")
        if selector:
            require(selector.startswith("tests.") and selector.count(".") >= 3,
                    f"{story}: use a dotted unittest test method under tests")
            automated[selector] = story

    require(covered == feature_ids, "Tracker omits a BRD feature")
    check_linear_export()
    print(f"Validated {len(covered)} features and {len(rows)} stories/test cases.", flush=True)
    suite = unittest.TestSuite()
    automated["tests.test_inventory_acceptance.InventoryAcceptanceTest.test_portfolio_import"] = "US-05-02"
    automated["tests.test_inventory_acceptance.InventoryAcceptanceTest.test_nsdl_layout"] = "US-05-02"
    automated["tests.test_inventory_acceptance.InventoryAcceptanceTest.test_document_ai"] = "US-05-05"
    automated["tests.test_inventory_acceptance.InventoryAcceptanceTest.test_private_chat"] = "US-07-02"
    automated["tests.test_dashboard_acceptance.DashboardAcceptanceTest.test_personal_impact"] = "US-02-01"
    automated["tests.test_dashboard_acceptance.DashboardAcceptanceTest.test_asset_groups"] = "US-01-01"
    automated["tests.test_dashboard_acceptance.DashboardAcceptanceTest.test_demo_reset"] = "US-12-04"
    automated["tests.test_family_dashboard_acceptance.FamilyDashboardAcceptanceTest.test_map_and_recovery_versions"] = "US-12-04"
    automated["tests.test_inventory_acceptance.InventoryAcceptanceTest.test_payslip_import"] = "US-05-05"
    automated["tests.test_inventory_acceptance.InventoryAcceptanceTest.test_document_plans"] = "US-05-05"
    automated["tests.test_inventory_acceptance.InventoryAcceptanceTest.test_saved_payslip"] = "US-05-05"
    automated["tests.test_inventory_acceptance.InventoryAcceptanceTest.test_model_replay"] = "US-M3-00-02"
    automated["tests.test_inventory_acceptance.InventoryAcceptanceTest.test_processing_choice"] = "US-M3-00-01"
    automated["tests.test_inventory_acceptance.InventoryAcceptanceTest.test_saved_hosted_rag"] = "US-M3-00-03"
    automated["tests.test_inventory_acceptance.InventoryAcceptanceTest.test_entry_review"] = "US-M3-01-01"
    automated["tests.test_inventory_acceptance.InventoryAcceptanceTest.test_credit_review"] = "US-M3-13-03"
    automated["tests.test_inventory_acceptance.InventoryAcceptanceTest.test_guidance"] = "US-M3-05-01"
    automated["tests.test_inventory_acceptance.InventoryAcceptanceTest.test_advanced_planning"] = "US-M3-16-02"
    automated["tests.test_inventory_acceptance.InventoryAcceptanceTest.test_review_tools"] = "US-M3-08-01"
    automated["tests.test_inventory_acceptance.InventoryAcceptanceTest.test_inbox"] = "US-M3-02-01"
    automated["tests.test_inventory_acceptance.InventoryAcceptanceTest.test_convert_and_compare"] = "US-M3-06-02"
    automated["tests.test_family_planning_acceptance.FamilyPlanningAcceptanceTest.test_goal_review"] = "US-M3-12-01"
    for selector, story in automated.items():
        tests = unittest.defaultTestLoader.loadTestsFromName(selector)
        require(tests.countTestCases() == 1, f"{story}: selector must identify one test method")
        suite.addTests(tests)
    if automated:
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        require(result.wasSuccessful() and not result.skipped and not result.expectedFailures
                and result.testsRun == len(automated), "Registered tests must all run and pass")
    else:
        print("No application tests are registered during requirements gathering.")


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    try:
        validate()
    except (OSError, ValueError) as error:
        sys.exit(str(error))
