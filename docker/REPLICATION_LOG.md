---
venue: IROS
year: 2024
repo: SMARTlab-Purdue__SMART-LLM
url: https://github.com/SMARTlab-Purdue/SMART-LLM
commit: be42930
paper: "SMART-LLM: Smart Multi-Agent Robot Task Planning using Large Language Models"
languages: Python
ros: none
upstream_docker: none
replication_files: CLAUDE.md, Dockerfile, .dockerignore, docker/smartllm_demo.py, docker/dataset.py, docker/score.py, docker/hook/sitecustomize.py, docker/plans/, docker/novideo/ffmpeg, docker/start.sh, docker/run_llm.sh
base_image: python:3.9-slim-bookworm
gpu_required: "yes (Vulkan rendering in AI2-THOR; about 1 GB)"
data: "bundled benchmark (36 tasks, repaired); AI2-THOR 5.0.0 build (836 MB) in the image; two generated plans from the project page; optional stand-in model Qwen2.5-Coder-7B-Instruct Q4_K_M (4.7 GB)"
demo: "Two plans published by the authors, replayed in place of GPT-4 through the unchanged run_llm.py and execute_plan.py in AI2-THOR, and scored by the upstream scorer"
run_command: "docker build -t osrr/smartlab-purdue__smart-llm:demo . && docker run --rm --gpus all -e NVIDIA_DRIVER_CAPABILITIES=all --network none osrr/smartlab-purdue__smart-llm:demo"
result: partial
result_detail: "GPT-4 (paid) not used, so Table I is not reproduced. Demo prints FAIL: of the authors' two recorded plans the upstream scorer passes one (fork 5/5) and never the other (microwave 0/5: GCR 2.0 for a fulfilled goal). Hand-written plans, 36 tasks: TCR 0.64 upstream scorer, 0.78 with each condition counted once (paper, GPT-4: 0.87). Local 7B stand-in for GPT-4: SR 2/36, TCR 5/36"
fixes: "requirements resolved as of 2023-10-11 (openai 0.28.1); headless Vulkan build of AI2-THOR; Xvfb for cv2.imshow; 24 of 36 dataset lines repaired (invalid JSON), names in 5 tasks; one task per file (robot renaming bug); 300 px images; time limit per plan; local server in place of api.openai.com"
image_size: 2.27 GB
build_minutes: 5
work_minutes: 405
date: "2026-12-23"
---

## Summary

SMART-LLM turns one instruction into Python code for a team of robots with three GPT-4 prompts, and runs the code in
AI2-THOR. GPT-4 is a paid service, and the repository has no recorded answers. It was not used, so **the results of
the paper are not reproduced**. What was run instead, always through the unchanged `scripts/run_llm.py` and
`scripts/execute_plan.py`:

- **A. Recorded answers.** The project page publishes the generated code of two benchmark tasks. Both plans run and reach
  the final state of the benchmark. The upstream scorer accepts one and rejects the other, because of a defect in the
  scorer. The pass criterion, fixed before the first run, asked for both: **FAIL**.
- **B. Hand-written plans** for the other 34 tasks, to check the released skills, dataset and scorer. They are not answers
  of a language model. The upstream scorer accepts 23 of 36 tasks (28 when each condition counts once): **FAIL**.
- **C. A free 7B model in place of GPT-4**, all 36 tasks. The three prompts run end to end, but most of the code is not
  executable: 2 of 36 tasks succeed. This says nothing about GPT-4.

The result is **partial**.

## Repository

- `scripts/run_llm.py` (three prompts), `scripts/execute_plan.py` (builds and runs `executable_plan.py`),
  `data/pythonic_plans/` (few-shot examples), `data/final_test/` (36 tasks), `resources/robots.py` (28 robots).
- `data/aithor_connect/`: the skills (`aithor_connect.py`) and the scorer (`end_thread.py`: SR, TC, GCR, Exec, RU).
- The two baselines (random and rule-based allocation), the ablations and the real-robot code are not included.

## Steps

1. **Paper.** arXiv 2309.10062v2. Target: Table I, SMART-LLM (GPT-4). Weighted by the 6/8/14/8 tasks per category: SR 0.731,
   TCR 0.873. The dataset does not say which task belongs to which category, so only the total can be compared.
2. **Recorded answers.** None in the repository. The project page has two PDFs with generated code, for FloorPlan15 task 5
   (egg and tomato on a plate in the microwave) and FloorPlan21 task 4 (wash the fork). The page does not name the model.
3. **Criteria, written before the first run** (`criterion.txt`): A passes if the upstream scorer prints SR:1 in at least 4 of 5
   runs of both plans. B passes if the mean TCR is at least 0.873. C is only reported. They were not changed. Reading
   the code later, but before any scored run, showed that the microwave plan was expected to fail A. A count made
   before part B showed that B could not pass with the upstream scorer.
4. **Dataset.** `run_llm.py` stops with a JSON error on 24 of 36 lines (`None`, missing `]`), so only FloorPlan6 loads.
   `docker/dataset.py` repairs the lines in a copy and lists every change. Two tasks also lacked keys; the values are ours.
5. **Image.** The build of AI2-THOR for X11 with software OpenGL did not return from the top-view camera at the upstream size
   within 2.5 minutes. With low quality and 300 px it ran, but the robot had not reached the first object after 124 steps. The
   headless Vulkan build refuses software renderers (segmentation fault in `Player.log`). So a GPU is needed.
6. **Replacing GPT-4.** A small server on localhost answers the OpenAI requests: it replays a plan, or forwards to a local model.
   Each task gets its own test file, because of the renaming defect below.
7. **Part A at the upstream image size** (1000 x 1000, 10 runs, `evalA`): 3 runs reached the 600 s limit. In the fork run the last
   picture shows the working robot shut in a corner by the two idle robots. The microwave runs were still moving.
8. **Part B, first attempt**, stopped after 5 tasks (`slow1000/`). In 15.2 the light was never switched off, although the plan asks for it.
   Upstream stops the action thread about 2.5 s after the plan and drops what is still queued. Here steps with five 1000 x 1000
   pictures were slower than the robots add actions (every 0.5 s). Neither the plans nor the scorer read the pictures, so the
   demo now uses 300 x 300 and prints the number of lost actions. The same plan then scored SR:1.
9. **Final runs at 300 x 300**: part A again (`evalA300`), then B and C (`evalB_*`, `evalC_*`), one run per task.
10. **Part C.** llama.cpp b13636 with Qwen2.5-Coder-7B-Instruct Q4_K_M on a Quadro P3000 (about 20 tokens/s, 646,185 prompt and
    55,711 answer tokens in total). The model wraps code in Markdown; the demo keeps the content of all code blocks. This rule was set before
    the first answer. 13 of the 36 answers have several blocks, often with an unallocated copy of the plan first, so
    another rule could rescue some of them. That was not tested.

Other jobs shared the machine (8 threads): load average 0.5 to 1.5 in `evalA`, 6 to 20 in the final A and B, up to 25 in C.
These plans run on wall time, so this can change results. `work_minutes` is the real elapsed time, mostly waiting for the shared
GPU and for the simulator, without a pause of 73 minutes (about 17:00 to 18:13).

## Result

Part A, final run (`evalA300/run.log`; 5 runs per plan, the rows shown are typical):

```
[demo]  15.5 run 2 scored   SR=0.00 TC=0.00 GCR=2.00 Exec=0.86 RU=1.00 GCR2=1.00 SR2=1.00     161 s, 0 lost  Microwave a plate containg a egg and a tomato
[demo]  21.4 run 2 scored   SR=1.00 TC=1.00 GCR=1.00 Exec=0.67 RU=1.00 GCR2=1.00 SR2=1.00      73 s, 0 lost  Wash the fork and put it in the bowl
[demo] mean of 10 runs: SR=0.500 TC=0.500 GCR=1.500 Exec=0.795 RU=1.000 GCR2=1.000 SR2=1.000 TC2=1.000
[demo] RESULT: FAIL (SR:1 in at least 80 % of the runs of both recorded plans)
```

SR, TC, GCR, Exec and RU come from the upstream scorer. GCR2, TC2 and SR2 are ours (`docker/score.py`): each expected
content and each state is one condition, and `BROKEN` is checked.

| Recorded plan | Images | Upstream SR | SR2 (ours) | Time limit reached |
| --- | --- | --- | --- | --- |
| Microwave a plate (15.5) | 1000 px | 0/5 | 3/5 | 2/5 |
| Microwave a plate (15.5) | 300 px | 0/5 | 5/5 | 0/5 |
| Wash the fork (21.4) | 1000 px | 4/5 | 4/5 | 1/5 |
| Wash the fork (21.4) | 300 px | 5/5 | 5/5 | 0/5 |

**A fulfilled goal is not always a completed task.** The benchmark only checks that egg and tomato are on the plate, and that the
fork is in the bowl. In every scored microwave run the plate could not be put in the microwave (`No valid positions to place object
found`). In 5 of the 9 scored fork runs the fork was not put in the sink (`This target object is NOT a receptacle!`).

All 36 tasks, one run each, unfinished plans count as 0. The columns do not measure the same thing:

| | Paper, GPT-4 | B: given plans, upstream scorer | B: conditions counted once | C: local 7B model, upstream scorer |
| --- | --- | --- | --- | --- |
| SR | 0.731 | 0.639 (23/36) | 0.750 (27/36) | 0.056 (2/36) |
| TCR | 0.873 | 0.639 (23/36) | 0.778 (28/36) | 0.139 (5/36) |

Part B contains the two recorded plans and 34 hand-written ones. The 13 tasks without upstream TC:1:

| Tasks | Reason |
| --- | --- |
| 15.5, 21.3, 209.4, 303.2 | Goal fulfilled, but two contents give GCR 2.0 |
| 209.2 | Goal fulfilled, but the scorer has no rule for `BROKEN` |
| 201.1 | "Open" and "put" choose different drawers: the target is closed |
| 21.5 | "Bread" is always the end piece `Bread_0`, which the toaster does not accept |
| 414.3 | "Put in Sink" chose an object that is not a receptacle. The ground truth also expects a scrub brush, the task says dish sponge |
| 414.4 | The cabinet is closed, and neither robot of the task has the skill to open it |
| 15.4, 201.2 | 600 s limit |
| 15.3, 303.5 | 3 and 33 actions still queued at the end |

The last four tasks were to be repeated once at a lower load. Only 15.3 and 15.4 were repeated, with the load still at 14 to 22:
both then scored SR:1 with no lost actions (`evalB_rerun`). They are not counted above. 201.2 and 303.5 were **not repeated**.

In 21.3 RU is 0 because of our plan: upstream counts its two helper lines as robot transitions.

Part C: 24 plans raise an error, 2 have no valid syntax, 1 reached the time limit and 9 were scored. Frequent errors are a
missing robot argument (`GoToObject() missing 1 required positional argument`) and functions that are not defined. SR:1 only
for "Pick up the Pillow" and "Turn on the laptop". One of the five TC:1 is false: in 21.3 one of the two vegetables is in the
fridge, which the upstream scorer counts as 1.0.

## How to reproduce

```bash
git clone -b osrr-replication https://github.com/OpenSourceRoboticsRepos/SMARTlab-Purdue__SMART-LLM.git
cd SMARTlab-Purdue__SMART-LLM
docker build -t osrr/smartlab-purdue__smart-llm:demo .

# Part A (NVIDIA GPU with Vulkan). For the five runs reported here add: docker/start.sh --repeats 5 --no-video
docker run --rm --gpus all -e NVIDIA_DRIVER_CAPABILITIES=all --network none osrr/smartlab-purdue__smart-llm:demo

# Part B, about 80 minutes; --tasks 6 runs one floor plan, --size 1000 uses the upstream image size
mkdir -p out models
RUN="docker run --rm --gpus all -e NVIDIA_DRIVER_CAPABILITIES=all --user $(id -u):$(id -g) -v $PWD/out:/out -e DEMO_OUT=/out"
$RUN --network none osrr/smartlab-purdue__smart-llm:demo docker/start.sh --source reference --no-video

# Part C: downloads the model (4.7 GB, 6 GB of GPU memory), then runs the plans without network
$RUN -v "$PWD/models:/models" osrr/smartlab-purdue__smart-llm:demo docker/run_llm.sh
$RUN --network none osrr/smartlab-purdue__smart-llm:demo docker/start.sh --source llm --stage execute --no-video
```

The demo ends with exit code 1, because the criterion is not met. Each run leaves its logs, the plan, `final_objects.json` and the
last top view in the output folder. Generated code should only be run in the container.

## Limitations / notes

- With an OpenAI key the upstream way still needs the dataset repairs. GPT-4 of 2023 may no longer be available.
- Start positions are random upstream and one run per task was made in B and C, so single results can change.
- Not covered: the other language models, baselines, ablations (Table III), variability (Table II) and real robots.
- Findings in the upstream code:
  - `end_thread.py` adds one completion per matching object and content, and then tests `gcr == 1.0`. A goal with two contents
    fails when fulfilled and passes when half fulfilled. With the shipped names, 13 of the 36 ground truths cannot be scored
    as complete by a correct plan, and 8 with repaired names (`dataset_checks.txt`). So the released scorer and dataset
    cannot give the TCR of Table I with correct plans. Did the authors use another version? Not known.
  - Five ground truths have names that match no object: `"CoffeeTable,"`, `"CellPhone "`, `"GarbageCan "`, `"trash"`/`"cloth"`, `"cabinet"`.
  - `run_llm.py` renames shared robot dictionaries. When a file has several tasks, 12 of the 36 tasks get wrong robot
    names, and in 8 of them two robots have the same name and so the same simulator agent. The demo avoids it.
  - `PutObject` takes the names from a `set` and the distances from a list, so the distances belong to other objects. This probably
    explains the wrong drawer and sink.
  - `GoToObject` never gives up when idle robots block the way.
- In Table I, SR and TCR for GPT-4 fit 13 compound and 7 complex tasks (9/13, 10/13, 5/7, 6/7), not the 14 and 8 in the text.
- The published image recipe downloads the simulator from the AI2-THOR server. The builds here used a local copy of that
  file with the same SHA-256, because the line was slow.
- The simulator tries to contact Unity's analytics server; `--network none` prevents it.
