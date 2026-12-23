"""Loads the 36 benchmark tasks of data/final_test, with the repairs they need.

As shipped, 24 of the 36 lines are not valid JSON, so scripts/run_llm.py can only load FloorPlan6.
Repairs (nothing else is changed):
  * `None` -> `null`; two missing `]`
  * missing keys: FloorPlan209 task 1 (ground truth and transitions), FloorPlan21 task 6 (transitions)
  * names that can never match an AI2-THOR object, see NAMES; "cabinet" has no expected content
"""
import json
import re
from pathlib import Path

FLOORS = (6, 15, 21, 201, 209, 303, 414)
NAMES = {"CoffeeTable,": "CoffeeTable", "CellPhone ": "CellPhone", "GarbageCan ": "GarbageCan",
         "trash": "GarbageCan", "cloth": "Cloth", "cabinet": "Cabinet"}


def load(root, repair_names=True):
    """Returns a list of dicts: id ("15.5" = FloorPlan15, line 5), floor, entry, renamed."""
    tasks = []
    for floor in FLOORS:
        lines = (Path(root) / f"data/final_test/FloorPlan{floor}.json").read_text().splitlines()
        for number, line in enumerate((x for x in lines if x.strip()), 1):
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
