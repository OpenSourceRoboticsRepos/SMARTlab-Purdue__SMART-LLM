"""Headless demo of SMART-LLM: unmodified run_llm.py and execute_plan.py, with GPT-4 replaced.

    python docker/smartllm_demo.py                        checks of the files, and the two recorded plans
    python docker/smartllm_demo.py --part files           checks of the files only, no GPU
    python docker/smartllm_demo.py --part plans --repeats 5        the recorded plans, five runs each
    python docker/smartllm_demo.py --part plans --source reference     hand-written plans for all 36 tasks
    python docker/smartllm_demo.py --part plans --source llm --stage generate    GPT-4, see docker/README.md
    python docker/smartllm_demo.py --part plans --source llm --stage execute     run those plans, no key needed

"Recorded" is the generated code of two tasks that the authors show on the project page. The hand-written
plans are ours, so they say nothing about a language model. A small HTTP server on localhost returns both in
place of api.openai.com. Every task gets its own workspace (a copy of scripts/, data/ and resources/, with a
test file that holds only that task). Results go to DEMO_OUT, or to a temporary directory.

The exit code only tells whether the working parts work; STRICT=1 asks for the criterion.
"""
import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import dataset
import files_check
import score

ROOT = dataset.ROOT
KEY = Path("/run/api_key.txt")  # mounted by the user, only for --source llm --stage generate
PLANS = ROOT / "docker/plans"
RECORDED = {"15.5": "recorded_microwave_plate.py", "21.4": "recorded_wash_fork.py"}
STAGES = {"# SOLUTION": "allocation", "# CODE Solution": "code"}
# Headless Vulkan renderer of AI2-THOR; it needs a GPU. Images are never read by the plans or the
# scorer. Upstream renders and saves 1000 x 1000 pixels per camera and step; on a slow machine a step
# then takes longer than the 0.5 s at which GoToObject adds actions, and the actions that are still
# in the queue 2.5 s after the end of the plan are lost. The default here is therefore smaller.
THOR = {"platform": "CloudRendering"}
SCORE = re.compile(r"SR:(\S+), TC:(\S+), GCR:(\S+), Exec:(\S+), RU:(\S+)")
KEYS = ("SR", "TC", "GCR", "Exec", "RU", "TC_split", "GCR2")


def given_plan(task_id, source):
    """Recorded plan of the authors, or the hand-written one (reference_plans.txt, "#### id")."""
    if task_id in RECORDED:
        return (PLANS / RECORDED[task_id]).read_text()
    text = (PLANS / "reference_plans.txt").read_text()
    return text.split(f"#### {task_id}\n")[1].split("####")[0].strip()


def remove_fences(work):
    """Chat models may wrap code in Markdown fences, which the released script writes to code_plan.py."""
    for plan in work.glob("logs/*/code_plan.py"):
        text = plan.read_text()
        blocks = re.findall(r"```[a-zA-Z]*\n(.*?)(?:```|\Z)", text, re.S)
        if blocks:
            plan.with_name("code_plan_raw.txt").write_text(text)
            plan.write_text("\n\n".join(x.strip() for x in blocks))


class Server(ThreadingHTTPServer):
    """Answers POST /v1/chat/completions with `code` in the last of the three stages."""
    code = ""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        """Keep the demo output readable."""

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        prompt = request["messages"][-1]["content"]
        stage = STAGES.get(prompt.rstrip().rsplit("\n", 1)[-1].strip(), "decomposition")
        text = self.server.code if stage == "code" else "# (this stage is not replayed)"
        answer = {"id": "replay", "object": "chat.completion", "created": 0, "model": "replay",
                  "choices": [{"index": 0, "finish_reason": "stop",
                               "message": {"role": "assistant", "content": text}}]}
        body = json.dumps(answer).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def run(command, cwd, log, env, limit):
    """Runs an upstream script; returns 'ok', 'crashed' or 'timeout'.

    When the generated plan raises, the simulator thread of the upstream script never ends, so the
    process is stopped 15 s after a traceback of the main thread.
    """
    with open(log, "w") as out:
        process = subprocess.Popen(command, cwd=cwd, stdout=out, stderr=subprocess.STDOUT, env=env,
                                   start_new_session=True)
        end, state = time.time() + limit, "ok"
        while process.poll() is None:
            time.sleep(1)
            text = log.read_text(errors="replace")
            if state == "ok" and re.search(r"(?<!:\n)Traceback \(most recent call last\)", text):
                state, end = "crashed", min(end, time.time() + 15)
            if time.time() > end:
                state = "timeout" if state == "ok" else state
                break
        try:
            os.killpg(process.pid, signal.SIGKILL)  # also ends a simulator left behind
        except ProcessLookupError:
            pass
        process.wait()
    if state == "ok" and process.returncode:
        state = "crashed"
    return state


def generate(task, work, env, version):
    """Runs scripts/run_llm.py for one task; the plans land in <work>/logs/<name>/."""
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    for name in ("scripts", "data", "resources"):
        shutil.copytree(ROOT / name, work / name)
    if version:
        (work / "api_key.txt").symlink_to(KEY)  # a link: the key itself is never copied to the results
    else:
        (work / "api_key.txt").write_text("no-key")  # placeholder, the server ignores it
    (work / f"data/final_test/FloorPlan{task['floor']}.json").write_text(json.dumps(task["entry"]) + "\n")
    state = run([sys.executable, "scripts/run_llm.py", "--floor-plan", str(task["floor"])]
                + (["--gpt-version", version] if version else []), work, work / "run_llm.txt", env, 1500)
    if version:
        remove_fences(work)
    return state


def execute(work, env, goals, limit):
    """Runs scripts/execute_plan.py on the plan and reads the line of the upstream scorer."""
    folder = next((work / "logs").iterdir())
    log, final = work / "execute.txt", work / "final_objects.json"
    env = dict(env, DEMO_STATE=str(final))
    state = run([sys.executable, "scripts/execute_plan.py", "--command", folder.name], work, log, env, limit)
    match = SCORE.search(log.read_text(errors="replace"))
    for frames in folder.glob("*/"):  # one PNG per camera and step: keep the videos and last top view
        if frames.is_dir():
            images = sorted(frames.glob("*.png"))
            if frames.name == "top_view" and images:
                shutil.copy(images[-1], folder / "last_top_view.png")
            shutil.rmtree(frames)
    result = dict(zip(("SR", "TC", "GCR", "Exec", "RU"), map(float, match.groups()))) if match else {}
    if final.is_file() and result:
        end = json.loads(final.read_text())
        result["GCR2"], result["lost"] = score.recall(goals, end["objects"]), len(end["lost"])
        # The released scorer again, on the same final state, with one goal per expected content.
        result["TC_split"] = files_check.released_scorer(dataset.split(goals), end["objects"])[1]
    # execute_plan.py ends with code 0 even when the plan failed: the score line decides.
    result["state"] = "scored" if match else ("no score" if state == "ok" else state)
    return result


def plans(args, out):
    """Every chosen task, `repeats` runs. Returns one row per run."""
    chosen = [x for x in args.tasks.split(",") if x]
    tasks = [t for t in dataset.load(ROOT)
             if (not chosen or t["id"] in chosen or str(t["floor"]) in chosen)
             and (args.source != "recorded" or t["id"] in RECORDED)]
    given = args.source != "llm"
    if not given and args.stage != "execute" and not KEY.is_file():
        sys.exit(f"--source llm needs your OpenAI key in {KEY}, see docker/README.md")
    path = f"{ROOT / 'docker/novideo'}:{os.environ['PATH']}" if not args.video else os.environ["PATH"]
    env = dict(os.environ, PATH=path, PYTHONPATH=str(ROOT / "docker/hook"),
               DEMO_THOR=json.dumps({**THOR, "width": args.size, "height": args.size}))
    server = None
    if given:
        server = Server(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        env["OPENAI_API_BASE"] = f"http://127.0.0.1:{server.server_port}/v1"
    rows = []
    print(f"[demo] source of the plans: {args.source}", flush=True)
    for task in tasks:
        for repeat in range(1, args.repeats + 1):
            work = out / f"{args.source}_{task['id']}_{repeat}"
            started, row = time.time(), {"id": task["id"], "repeat": repeat, "task": task["entry"]["task"]}
            if args.stage != "execute":
                if given:
                    server.code = given_plan(task["id"], args.source)
                row["generate"] = generate(task, work, env, None if given else args.gpt_version)
            if args.stage != "generate" and any(work.glob("logs/*/code_plan.py")):
                row.update(execute(work, env, task["entry"]["object_states"], args.limit))
            row["seconds"] = round(time.time() - started)
            rows.append(row)
            scores = " ".join(f"{k}={row[k]:.2f}" for k in KEYS if k in row)
            print(f"[demo] {task['id']:>5} run {repeat} {row.get('state', row.get('generate', 'no code')):8} "
                  f"{scores} {row['seconds']} s, {row.get('lost', '-')} lost  {row['task']}", flush=True)
            (out / f"results_{args.source}_{args.stage}.json").write_text(json.dumps(rows, indent=1))
    if server:
        server.shutdown()
    if args.stage != "generate" and rows:
        means = {k: sum(r.get(k, 0) for r in rows) / len(rows) for k in KEYS}
        means["TC2"] = sum(r.get("GCR2", 0) == 1 for r in rows) / len(rows)
        print(f"[demo] mean of {len(rows)} runs: " + " ".join(f"{k}={v:.3f}" for k, v in means.items()))
        print("[demo] SR, TC, GCR, Exec, RU: released scorer (unscored runs count as 0). TC_split: released scorer, "
              "one goal per content. GCR2, TC2: docker/score.py")
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--part", choices=("all", "files", "plans"), default="all")
    parser.add_argument("--source", choices=("recorded", "reference", "llm"), default="recorded")
    parser.add_argument("--stage", choices=("both", "generate", "execute"), default="both")
    parser.add_argument("--tasks", default="", help="comma-separated ids or floors, e.g. 15.5,21")
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--size", type=int, default=300, help="image size in pixels (released code: 1000)")
    parser.add_argument("--limit", type=int, default=600, help="seconds allowed for one plan")
    parser.add_argument("--video", action="store_true", help="encode the videos of the released code (slower)")
    parser.add_argument("--gpt-version", default="gpt-4", help="only for --source llm, passed to run_llm.py")
    args = parser.parse_args()
    out = Path(os.environ.get("DEMO_OUT") or tempfile.mkdtemp(prefix="smartllm_"))
    print(f"[demo] results in {out}", flush=True)
    working, criteria = [], []
    if args.part != "plans":
        working.append(("the repaired files load, and the released scorer accepts them with one goal per content "
                        "(except BROKEN)", files_check.main()))
    if args.part != "files":
        rows = plans(args, out)
        if args.stage == "generate" or args.source == "llm":
            return
        if args.source == "recorded":
            tested = [i for i in RECORDED if any(r["id"] == i for r in rows)]

            def accepted(task):
                """SR:1 in at least 80 % of the runs of this plan, the limit of the first replication."""
                values = [r.get("SR", 0) == 1 for r in rows if r["id"] == task]
                return sum(values) >= 0.8 * len(values)

            working.append(("at least one run of a recorded plan reaches the goal of the benchmark (TC_split:1)",
                            any(r.get("TC_split") for r in rows)))
            criteria += [(f"SR:1 from the released scorer in at least 80 % of the runs of recorded plan {i}",
                          accepted(i)) for i in tested]
        else:
            rate = sum(r.get("TC", 0) for r in rows) / max(len(rows), 1)
            working.append(("at least one plan gets TC:1", rate > 0))
            criteria.append(("hand-written plans for the 36 tasks, mean TC >= 0.873",
                             rate >= 0.873 if len({r["id"] for r in rows}) == 36 else None))
    for name, items in (("working part", working), ("criterion", criteria)):
        for text, good in items:
            print(f"[demo] {'not judged' if good is None else 'PASS' if good else 'FAIL'}: {name}: {text}")
    strict = os.environ.get("STRICT") == "1"
    good = all(good for _, good in working + (criteria if strict else []))
    print("[demo] No language model was used, so this says nothing about Table I of the paper.")
    print(f"[demo] {'working parts and criteria (STRICT=1)' if strict else 'working parts'}: {'OK' if good else 'NOT OK'}",
          flush=True)
    sys.exit(not good)


if __name__ == "__main__":
    main()
