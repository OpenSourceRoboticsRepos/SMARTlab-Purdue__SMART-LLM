# CLAUDE.md

Guidance for Claude Code (claude.ai/code) when working in this repository.

## What it is

SMART-LLM (IROS 2024, arXiv 2309.10062): an LLM turns one instruction into Python code for a team of 1 to 4
robots, in three prompts (task decomposition, coalition formation, task allocation). The code runs in AI2-THOR.
There is no package, no test suite and no recorded LLM output in the repository.

## Running it (upstream way, needs an OpenAI key in `api_key.txt`)

```
pip install -r requirments.txt                      # openai (needs < 1), ai2thor, scipy; unpinned
python3 scripts/run_llm.py --floor-plan 6           # writes logs/<task>_plans_<date>/
python3 scripts/execute_plan.py --command <folder>  # builds executable_plan.py and runs it
```

Run both from the repository root. The second needs a display (`cv2.imshow`) and `ffmpeg`.

## Architecture

- `scripts/run_llm.py`: loads `data/final_test/FloorPlan<N>.json` (one JSON object per line), asks AI2-THOR for the
  objects of the scene, sends the three prompts, writes `log.txt`, `decomposed_plan.py`, `allocated_plan.py`, `code_plan.py`.
- `data/pythonic_plans/`: few-shot examples of the three prompts. `resources/`: skills and the 28 robots.
- `scripts/execute_plan.py`: concatenates `imports_aux_fn.py`, lines 8-11 of `log.txt` (fixed line numbers), the
  connector, `code_plan.py` and `end_thread.py` from `data/aithor_connect/`.
- `aithor_connect.py`: the skills. They push actions to `action_queue`; one thread executes them and saves a PNG per
  camera and step. Skills wait with `time.sleep`, so a slow renderer changes the behaviour.
- `end_thread.py`: the scorer (SR, TC, GCR, Exec, RU).

## Known problems (upstream files are not changed)

- 24 of 36 dataset lines are not valid JSON (`None`, missing `]`): `run_llm.py` stops on every file except FloorPlan6.
- The scorer adds one completion per matching object and content but tests `gcr == 1.0`: a goal with two contents
  gives 2.0 and fails. There is no rule for `BROKEN`. Five ground truths have names that match no object.
- `end_thread.py` stops the action thread about 2.5 s after the plan ends: on a slow machine queued actions are lost.
  The demo prints how many ("lost") and uses 300 x 300 images by default (`--size 1000` for the upstream size).
- `GoToObject` waits for ever when idle robots block the way; the demo stops a plan after 600 s (`--limit`).
- `run_llm.py` renames shared robot dicts: with several tasks per file, two robots can get the same name.

## Docker

```
docker build -t smartllm .
docker run --rm --gpus all -e NVIDIA_DRIVER_CAPABILITIES=all --network none smartllm
docker run --rm --network none smartllm docker/start.sh --part files   # no GPU, a few seconds
```

- `docker/smartllm_demo.py`: a server on localhost replaces api.openai.com, then the two upstream scripts run unchanged.
  `--source recorded` (two plans published by the authors), `reference` (hand-written plans), `llm` (the user's own key, see `docker/README.md`).
- `docker/files_check.py`: checks of the task files and the scorer without a simulator. `docker/dataset.py DIR [--split]`: writes repaired task files. `docker/score.py`: second score in which each condition counts once.
- `docker/hook/sitecustomize.py`: adds arguments to the AI2-THOR controller and saves the final objects.
- The first replication, with a local model (`docker/run_llm.sh`), is in the branch `osrr-replication-first`.
