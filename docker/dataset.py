"""Loads the 36 benchmark tasks of data/final_test, with the repairs they need.

As released, 24 of the 36 lines are not valid JSON and one more has no goal, so scripts/run_llm.py can only
load FloorPlan6. Repairs (nothing else is changed):
  * `None` -> `null`; two missing `]`
  * missing keys: FloorPlan209 line 1 (goal and transitions), FloorPlan21 line 6 (transitions); the values are ours
  * names that can never match an AI2-THOR object, see NAMES; "cabinet" has no expected content

    python docker/dataset.py DIR            writes the seven repaired files to DIR
    python docker/dataset.py DIR --split    the same, with one goal per expected content (see files_check.py)
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FLOORS = (6, 15, 21, 201, 209, 303, 414)
NAMES = {"CoffeeTable,": "CoffeeTable", "CellPhone ": "CellPhone", "GarbageCan ": "GarbageCan",
         "trash": "GarbageCan", "cloth": "Cloth", "cabinet": "Cabinet"}


def lines(root):
    """Yields (floor plan, line number, text) of the released files."""
    for floor in FLOORS:
        text = (Path(root) / f"data/final_test/FloorPlan{floor}.json").read_text()
        for number, line in enumerate((x for x in text.splitlines() if x.strip()), 1):
            yield floor, number, line


def load(root, repair_names=True):
    """Returns a list of dicts: id ("15.5" = FloorPlan15, line 5), floor, entry, renamed."""
    tasks = []
    for floor, number, line in lines(root):
        text = re.sub(r": None\b", ": null", line)
        text = text.replace('}, "trans"', '}], "trans"').replace("}]], ", "}], ")
        entry = json.loads(text)
        if "object_states" not in entry:
            entry["object_states"] = [{"name": "FloorLamp", "contains": [], "state": "OFF"}]
        entry.setdefault("trans", 0)
        entry.setdefault("max_trans", entry["trans"])
        renamed = False
        for goal in entry["object_states"] if repair_names else ():
            before = json.dumps(goal)
            goal["name"] = NAMES.get(goal["name"], goal["name"])
            goal["contains"] = [NAMES.get(x, x) for x in goal["contains"]]
            if goal["name"] == "Cabinet" and not goal["contains"]:
                goal["contains"] = ["Plunger"]
            renamed = renamed or json.dumps(goal) != before
        tasks.append({"id": f"{floor}.{number}", "floor": floor, "entry": entry, "renamed": renamed})
    return tasks


def split(goals):
    """One goal per expected content: with this form the released scorer counts every condition once."""
    return [dict(goal, contains=[x]) for goal in goals for x in goal["contains"]
            if len(goal["contains"]) > 1] + [goal for goal in goals if len(goal["contains"]) < 2]


def write(folder, one_content):
    tasks = load(ROOT)
    for floor in FLOORS:
        with open(Path(folder) / f"FloorPlan{floor}.json", "w") as out:
            for task in (t for t in tasks if t["floor"] == floor):
                if one_content:
                    task["entry"]["object_states"] = split(task["entry"]["object_states"])
                out.write(json.dumps(task["entry"]) + "\n")
    print(f"{len(tasks)} tasks written to {folder}")


if __name__ == "__main__":
    write(sys.argv[1], "--split" in sys.argv)
