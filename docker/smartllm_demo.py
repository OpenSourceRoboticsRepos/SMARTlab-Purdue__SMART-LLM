"""Headless demo of SMART-LLM: unmodified run_llm.py and execute_plan.py, with GPT-4 replaced.

    python docker/smartllm_demo.py                        two recorded plans of the authors (default)
    python docker/smartllm_demo.py --source reference     hand-written plans for all 36 tasks
    python docker/smartllm_demo.py --source llm --stage generate   plans from a local model (run_llm.sh)
    python docker/smartllm_demo.py --source llm --stage execute    run those plans, no network needed

A small HTTP server on localhost takes the place of api.openai.com. Every task gets its own
workspace (a copy of scripts/, data/ and resources/, with a test file that holds only that task).
Results go to DEMO_OUT, or to a temporary directory.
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
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import dataset
import score

ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "docker/plans"
RECORDED = {"15.5": "recorded_microwave_plate.py", "21.4": "recorded_wash_fork.py"}
STAGES = {"# SOLUTION": "allocation", "# CODE Solution": "code"}
# Headless Vulkan renderer of AI2-THOR; it needs a GPU. Images are never read by the plans or the
# scorer. Upstream renders and saves 1000 x 1000 pixels per camera and step; on a slow machine a step
# then takes longer than the 0.5 s at which GoToObject adds actions, and the actions that are still
# in the queue 2.5 s after the end of the plan are lost. The default here is therefore smaller.
THOR = {"platform": "CloudRendering"}
SCORE = re.compile(r"SR:(\S+), TC:(\S+), GCR:(\S+), Exec:(\S+), RU:(\S+)")


def given_plan(task_id, source):
    """Recorded plan of the authors, or the hand-written one (reference_plans.txt, "#### id")."""
    if task_id in RECORDED:
        return (PLANS / RECORDED[task_id]).read_text()
    assert source == "reference"
    text = (PLANS / "reference_plans.txt").read_text()
    return text.split(f"#### {task_id}\n")[1].split("####")[0].strip()


def without_fences(text, stage):
    """Chat models wrap code in Markdown fences, which upstream would write into the .py file."""
    blocks = re.findall(r"```[a-zA-Z]*\n(.*?)(?:```|\Z)", text, re.S)
    if stage == "code" and blocks:
        return "\n\n".join(x.strip() for x in blocks)
    return "\n".join(x for x in text.split("\n") if not x.startswith("```"))


class Server(ThreadingHTTPServer):
    """Answers POST /v1/chat/completions: replays `code`, or forwards to `backend`."""
    code = ""
    backend = None
    records = None


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        """Keep the demo output readable."""

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        prompt = request["messages"][-1]["content"]
        stage = STAGES.get(prompt.rstrip().rsplit("\n", 1)[-1].strip(), "decomposition")
        if self.server.backend:
            forward = urllib.request.Request(  # local model server, address given by the user
                self.server.backend + "/v1/chat/completions", json.dumps(request).encode(),
                {"Content-Type": "application/json"})
            with urllib.request.urlopen(forward, timeout=900) as reply:
                answer = json.load(reply)
            raw = answer["choices"][0]["message"]["content"]
            answer["choices"][0]["message"]["content"] = without_fences(raw, stage)
            self.server.records.append({"stage": stage, "answer": raw, "usage": answer.get("usage"),
                                        "finish": answer["choices"][0].get("finish_reason")})
        else:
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


def generate(server, task, work, env):
    """Runs scripts/run_llm.py for one task; the plans land in <work>/logs/<name>/."""
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    for name in ("scripts", "data", "resources"):
        shutil.copytree(ROOT / name, work / name)
    (work / "api_key.txt").write_text("no-key")  # placeholder, the server ignores it
    (work / f"data/final_test/FloorPlan{task['floor']}.json").write_text(json.dumps(task["entry"]) + "\n")
    server.records = []
    state = run([sys.executable, "scripts/run_llm.py", "--floor-plan", str(task["floor"])],
                work, work / "run_llm.txt", env, 1500)
    if server.records:
        (work / "answers.json").write_text(json.dumps(server.records, indent=1))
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
        result["SR2"] = float(result["GCR2"] == 1 and result["RU"] == 1)
    # execute_plan.py ends with code 0 even when the plan failed: the score line decides.
    result["state"] = "scored" if match else ("no score" if state == "ok" else state)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", choices=("recorded", "reference", "llm"), default="recorded")
    parser.add_argument("--stage", choices=("both", "generate", "execute"), default="both")
    parser.add_argument("--tasks", default="", help="comma-separated ids or floors, e.g. 15.5,21")
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--size", type=int, default=300, help="image size in pixels (upstream: 1000)")
    parser.add_argument("--limit", type=int, default=600, help="seconds allowed for one plan")
    parser.add_argument("--no-video", action="store_true", help="do not encode the videos (faster)")
    args = parser.parse_args()
    out = Path(os.environ.get("DEMO_OUT") or tempfile.mkdtemp(prefix="smartllm_"))
    chosen = [x for x in args.tasks.split(",") if x]
    tasks = [t for t in dataset.load(ROOT)
             if (not chosen or t["id"] in chosen or str(t["floor"]) in chosen)
             and (args.source != "recorded" or t["id"] in RECORDED)]

    server = Server(("127.0.0.1", 0), Handler)
    server.backend = os.environ.get("DEMO_LLM_URL") if args.source == "llm" else None
    path = f"{ROOT / 'docker/novideo'}:{os.environ['PATH']}" if args.no_video else os.environ["PATH"]
    if args.source == "llm" and args.stage != "execute" and not server.backend:
        sys.exit("--source llm needs DEMO_LLM_URL, see docker/run_llm.sh")
    threading.Thread(target=server.serve_forever, daemon=True).start()
    env = dict(os.environ, PATH=path, OPENAI_API_BASE=f"http://127.0.0.1:{server.server_port}/v1",
               PYTHONPATH=str(ROOT / "docker/hook"), DEMO_THOR=json.dumps(
                   {**THOR, "width": args.size, "height": args.size}))

    rows, keys = [], ("SR", "TC", "GCR", "Exec", "RU", "GCR2", "SR2")
    print(f"[demo] source of the plans: {args.source}; results in {out}")
    for task in tasks:
        for repeat in range(1, args.repeats + 1):
            work = out / f"{args.source}_{task['id']}_{repeat}"
            started, row = time.time(), {"id": task["id"], "repeat": repeat, "task": task["entry"]["task"]}
            if args.stage != "execute":
                server.code = given_plan(task["id"], args.source) if args.source != "llm" else ""
                row["generate"] = generate(server, task, work, env)
            if args.stage != "generate" and (work / "logs").is_dir() and any((work / "logs").iterdir()):
                row.update(execute(work, env, task["entry"]["object_states"], args.limit))
            row["seconds"] = round(time.time() - started)
            rows.append(row)
            scores = " ".join(f"{k}={row[k]:.2f}" for k in keys if k in row)
            print(f"[demo] {task['id']:>5} run {repeat} {row.get('state', row.get('generate')):8} "
                  f"{scores:64} {row['seconds']:4} s, {row.get('lost', '-')} lost  {row['task']}", flush=True)
            (out / f"results_{args.source}.json").write_text(json.dumps(rows, indent=1))
    server.shutdown()

    if args.stage == "generate" or not rows:
        return
    means = {k: sum(r.get(k, 0) for r in rows) / len(rows) for k in keys}
    means["TC2"] = sum(r.get("GCR2", 0) == 1 for r in rows) / len(rows)
    print(f"[demo] mean of {len(rows)} runs: " + " ".join(f"{k}={v:.3f}" for k, v in means.items()))
    print("[demo] SR, TC, GCR, Exec, RU: upstream scorer. GCR2, TC2, SR2: docker/score.py")
    if args.source == "recorded":
        need = 0.8 * args.repeats
        passed = all(sum(r.get("SR", 0) == 1 for r in rows if r["id"] == i) >= need for i in RECORDED)
        text = "SR:1 in at least 80 % of the runs of both recorded plans"
    elif args.source == "reference":
        passed, text = means["TC"] >= 0.873, "hand-written plans, mean TC >= 0.873"
    else:
        print("[demo] local stand-in model, not GPT-4: reported only")
        return
    print(f"[demo] RESULT: {'PASS' if passed else 'FAIL'} ({text})")
    sys.exit(not passed)


if __name__ == "__main__":
    main()
