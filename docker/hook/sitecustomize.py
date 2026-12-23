"""Loaded by Python at start (PYTHONPATH), so that the upstream scripts can stay unchanged.

DEMO_THOR   JSON with extra arguments for ai2thor's Controller, e.g. {"platform": "CloudRendering"}.
            Upstream passes only the size (1000 x 1000). Images are never used by the plans or the
            scorer, they only end up in the videos.
DEMO_STATE  file that receives the final objects of the simulator, for docker/score.py, and the
            actions of the plan that were still queued when upstream stopped its action thread.
            The upstream script keeps them in the globals `c` and `action_queue`.
"""
import atexit
import json
import os
import sys


def add_arguments(extra):
    from ai2thor.controller import Controller
    upstream_init = Controller.__init__

    def init(self, *args, **kwargs):
        upstream_init(self, *args, **{**kwargs, **extra})

    Controller.__init__ = init


def save_state():
    script = sys.modules.get("__main__")
    controller = getattr(script, "c", None)
    path = os.environ.get("DEMO_STATE")
    if path and hasattr(controller, "last_event"):
        with open(path, "w") as out:
            queued = [x["action"] for x in getattr(script, "action_queue", []) if x["action"] != "Done"]
            json.dump({"objects": controller.last_event.metadata["objects"], "lost": queued}, out)


if os.environ.get("DEMO_THOR"):
    add_arguments(json.loads(os.environ["DEMO_THOR"]))
atexit.register(save_state)
