"""Generate the Linear import snapshot from the delivery plan and tracker."""

import argparse
import csv
import io
import re
from pathlib import Path

PLAN = Path(__file__).resolve().parents[1] / "docs" / "02-plan"
EXPORT = PLAN / "linear-issues.csv"
STATUS = {"Planned": "Backlog", "In progress": "In Progress", "Blocked": "Blocked", "Complete": "Done"}
FEATURE_ORDER = (12, 10, 1, 4, 3, 8, 11, 9, 2, 5, 14, 13, 6, 7, 15, 16)


def render():
    output = io.StringIO(newline="")
    writer = csv.writer(output, quoting=csv.QUOTE_ALL, lineterminator="\n")
    writer.writerow(("Title", "Description", "Status", "Priority", "Assignee", "Estimate", "Labels"))
    tasks = re.findall(
        r"^\| (M0-\d+) ([^|]+) \| (.+?) \| (.+?) \|$",
        (PLAN / "README.md").read_text(encoding="utf-8"), re.M,
    )
    if [task[0] for task in tasks] != [f"M0-{number:02}" for number in range(1, 7)]:
        raise ValueError("Expected M0-01 through M0-06 in the delivery plan")
    with (PLAN / "m0-progress.csv").open(encoding="utf-8", newline="") as source:
        progress_rows = list(csv.DictReader(source))
    progress = {row["work_item_id"]: row for row in progress_rows}
    if len(progress_rows) != len(tasks) or set(progress) != {task[0] for task in tasks}:
        raise ValueError("M0 progress must contain one row per foundation task")
    for key, name, scope, acceptance in tasks:
        scope = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", scope)
        handoff = ("After M0-01 through M0-05 pass, record M0 acceptance before M1."
                   if key == "M0-06" else "Required for M0-06 handoff.")
        description = f"{scope}\n\n**Acceptance**\n{acceptance}\n\n{handoff} Branch `phase-0-foundation`."
        record = progress[key]
        if record["status"] not in STATUS or (record["status"] == "Complete" and not record["evidence"].strip()):
            raise ValueError(f"{key} has invalid status or missing completion evidence")
        if record["evidence"]:
            description += f"\n\n**Evidence**\n{record['evidence']}"
        if record["remaining"]:
            description += f"\n\n**Remaining**\n{record['remaining']}"
        writer.writerow((f"{key} · {name}", description, STATUS[record["status"]],
                         "No priority", "", "", "FinLife M0"))

    with (PLAN / "completion-tracker.csv").open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))
    ranks = {f"BR-{number:02}": index for index, number in enumerate(FEATURE_ORDER)}
    rows.sort(key=lambda row: (row["milestone"], ranks.get(row["feature_id"], len(ranks)), row["story_id"]))
    for row in rows:
        story = row["user_story"].removeprefix("As a FinLife user, I want to ").rstrip(".")
        title = f"{row['story_id']} · {story[:1].upper()}{story[1:]}"
        milestone = row["milestone"]
        previous = {"M1": "M0", "M2": "M1"}[milestone]
        description = (
            f"{row['feature_id']} · {row['feature']}\n\n{row['user_story']}\n\n"
            f"**{row['test_id']} · {row['test_level']}**\n{row['steps']}\n\n"
            f"**Expected result**\n{row['expected_result']}\n\n"
            f"Requires {previous} acceptance and integration into `{row['branch']}`."
        )
        writer.writerow((title, description, STATUS[row["status"]], "No priority",
                         "", "", f"FinLife {milestone}, {row['feature_id']}"))
    return output.getvalue()


def check():
    if EXPORT.read_bytes() != render().encode("utf-8"):
        raise ValueError("Linear CSV is stale. Run python3 scripts/export_linear_issues.py")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify the committed export")
    args = parser.parse_args()
    if args.check:
        check()
    else:
        EXPORT.write_bytes(render().encode("utf-8"))
