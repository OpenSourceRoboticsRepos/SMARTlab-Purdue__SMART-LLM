"""Checks of the released benchmark files that need no simulator, GPU or language model.

The released data/aithor_connect/end_thread.py (scorer) and aithor_connect.py (skills) run unchanged, with a
small stand-in for AI2-THOR that only holds a list of objects.
"""
import contextlib
import copy
import importlib.util
import io
import json
import math
import random
import re
import runpy
import shutil
import tempfile
from types import SimpleNamespace

import dataset

ROOT = dataset.ROOT
STATES = {"SLICED": ("isSliced", True), "BROKEN": ("isBroken", True), "ON": ("isToggled", True),
          "OFF": ("isToggled", False), "HOT": ("temperature", "Hot"), "COOKED": ("isCooked", True),
          "OPENED": ("isOpen", True), "CLOSED": ("isOpen", False), "PICKED": ("isPickedUp", True)}
NO_WAIT = SimpleNamespace(sleep=lambda _seconds: None)


def released_scorer(goals, objects):
    """Runs end_thread.py on a list of objects and returns (GCR, TC)."""
    given = {"ground_truth": goals, "c": SimpleNamespace(last_event=SimpleNamespace(metadata={"objects": objects})),
             "action_queue": [], "time": NO_WAIT, "success_exec": 1, "total_exec": 1,
             "no_trans_gt": 0, "max_trans": 0, "no_trans": 1, "generate_video": lambda: None}
    with contextlib.redirect_stdout(io.StringIO()):
        end = runpy.run_path(str(ROOT / "data/aithor_connect/end_thread.py"), init_globals=given)
    return end["gcr"], end["tc"]


def fulfilled(goals, skip=0):
    """One object per name, in the state that the goals ask for; `skip` contents per goal are left out."""
    objects = {}
    for goal in goals:
        thing = objects.setdefault(goal["name"], {
            "name": goal["name"] + "_1", "receptacleObjectIds": [], "isSliced": False, "isBroken": False,
            "isToggled": goal["state"] == "OFF", "temperature": "RoomTemp", "isCooked": False,
            "isOpen": goal["state"] == "CLOSED", "isPickedUp": False})
        thing["receptacleObjectIds"] += [f"{x}|1|1|1" for x in goal["contains"][skip:]]
        if goal["state"] in STATES:
            key, value = STATES[goal["state"]]
            thing[key] = value
    return list(objects.values())


def scorer():
    """Which goals can a correct plan reach? Returns True if one goal per content solves all but BROKEN."""
    repaired = {t["id"]: t["entry"]["object_states"] for t in dataset.load(ROOT)}
    released = {t["id"]: t["entry"]["object_states"] for t in dataset.load(ROOT, repair_names=False)}
    ends = {i: fulfilled(g) for i, g in repaired.items()}

    def rejected(goals):
        return [i for i in goals if not released_scorer(goals[i], ends[i])[1]]

    print("[files] scorer: goal fulfilled, but TC:0")
    print("[files]   released goals:                 ", *rejected(released))
    print("[files]   object names corrected:         ", *rejected(repaired))
    left = rejected({i: dataset.split(g) for i, g in repaired.items()})
    print("[files]   and one goal per content:       ", *left)
    two = [i for i, g in repaired.items() if any(len(x["contains"]) > 1 for x in g)]
    half = [i for i in two if released_scorer(repaired[i], fulfilled(repaired[i], skip=1))[1]]
    print("[files] scorer: only one of the two contents in place, but TC:1:", *half)
    gcr, done = released_scorer(repaired["15.5"], ends["15.5"])
    print(f"[files]   example 15.5, plate with egg and tomato: GCR:{gcr} TC:{done}; "
          "as two goals: GCR:{} TC:{}".format(*released_scorer(dataset.split(repaired["15.5"]), ends["15.5"])))
    return all(any(x["state"] == "BROKEN" for x in repaired[i]) for i in left)


def task_files():
    unreadable, keys = [], []
    for floor, number, line in dataset.lines(ROOT):
        try:
            if len(json.loads(line)) < 5:
                keys.append(f"{floor}.{number}")
        except json.JSONDecodeError:
            unreadable.append(f"{floor}.{number}")
    tasks = dataset.load(ROOT)
    print(f"[files] tasks: {len(tasks)}; lines that json.loads cannot read: {len(unreadable)}; "
          f"readable, but without a goal: {' '.join(keys)}")
    return len(tasks) == 36


def robot_names():
    """The loop of run_llm.py (lines 104 to 113), on the repaired files."""
    spec = importlib.util.spec_from_file_location("robots", ROOT / "resources/robots.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    tasks, wrong, double = dataset.load(ROOT), [], []
    for floor in dataset.FLOORS:
        robots, teams = copy.deepcopy(module.robots), {}
        for task in (t for t in tasks if t["floor"] == floor):
            teams[task["id"]] = [robots[r - 1] for r in task["entry"]["robot list"]]
            for number, robot in enumerate(teams[task["id"]], 1):
                robot["name"] = f"robot{number}"
        for i, team in teams.items():
            names = [r["name"] for r in team]
            if names != [f"robot{n}" for n in range(1, len(team) + 1)]:
                wrong.append(i)
            if len(set(names)) < len(names):
                double.append(i)
    print(f"[files] robot names after loading a whole file: wrong in {len(wrong)} tasks, "
          f"two robots with one name in {len(double)}: {' '.join(double)}")


def put_object(cases=100, drawers=4):
    """The robot stands at one of four drawers. Does PutObject choose this one?"""
    good = 0
    draw = random.Random(0)
    with tempfile.TemporaryDirectory() as folder:  # a copy: the script deletes folders next to itself
        script = shutil.copy(ROOT / "data/aithor_connect/aithor_connect.py", folder)
        for _ in range(cases):
            places = [[round(draw.uniform(-3, 3), 2) for _ in "xyz"] for _ in range(drawers)]
            near = draw.randrange(drawers)
            objects = [{"objectId": "Drawer|" + "|".join(f"{v:+06.2f}" for v in p), "distance": math.dist(p, places[near]),
                        "axisAlignedBoundingBox": {"center": dict(zip("xyz", p))}} for p in places]
            data = {"objects": objects, "agent": {"position": dict(zip("xyz", places[near]))}}
            event = SimpleNamespace(metadata=data)
            event.events = [event]

            class Controller:
                last_event = event

                def __init__(self, **_size):
                    """Nothing to start."""

                def reset(self, _scene):
                    """Only one scene."""

                def step(self, *_args, action=None, **_kwargs):
                    points = [{"x": 0, "y": 0, "z": 0}] if action == "GetReachablePositions" else {}
                    return SimpleNamespace(metadata={"actionReturn": points})

            idle = SimpleNamespace(Thread=lambda target: SimpleNamespace(start=lambda: None))
            skills = runpy.run_path(script, init_globals={
                "Controller": Controller, "floor_no": 1, "robots": [{"name": "robot1"}], "random": draw, "re": re,
                "time": NO_WAIT, "threading": idle})
            skills["PutObject"]({"name": "robot1"}, "Mug", "Drawer")
            good += skills["action_queue"][-1]["objectId"] == objects[near]["objectId"]
    print(f"[files] PutObject with {drawers} drawers, robot next to one of them: this one chosen in {good} of {cases} cases")


def main():
    """Prints the checks. True if the repaired files load and the scorer accepts them as described."""
    print("[files] a task 15.5 is line 5 of data/final_test/FloorPlan15.json")
    loaded = task_files()
    robot_names()
    accepted = scorer()
    put_object()
    return loaded and accepted
