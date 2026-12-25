---
venue: IROS
year: 2024
repo: SMARTlab-Purdue__SMART-LLM
url: https://github.com/SMARTlab-IU/SMART-LLM
commit: be42930
paper: "SMART-LLM: Smart Multi-Agent Robot Task Planning using Large Language Models"
languages: Python
ros: none
upstream_docker: none
replication_files: CLAUDE.md, Dockerfile, .dockerignore, docker/README.md, docker/smartllm_demo.py, docker/files_check.py, docker/dataset.py, docker/score.py, docker/hook/sitecustomize.py, docker/plans/, docker/novideo/ffmpeg, docker/start.sh
base_image: python:3.9-slim-bookworm
gpu_required: "yes (Vulkan rendering in AI2-THOR; about 1 GB)"
data: "bundled benchmark (36 tasks, repaired); AI2-THOR 5.0.0 build (836 MB) in the image; two generated plans from the project page; optional stand-in model Qwen2.5-Coder-7B-Instruct Q4_K_M (4.7 GB)"
demo: "Two plans published by the authors, replayed in place of GPT-4 through the unchanged run_llm.py and execute_plan.py in AI2-THOR, and scored by the upstream scorer"
run_command: "docker build -t smartllm . && docker run --rm --gpus all -e NVIDIA_DRIVER_CAPABILITIES=all --network none smartllm"
result: partial
result_detail: "GPT-4 (paid) not used, so Table I is not reproduced. The first version of the demo printed FAIL: of the authors' two recorded plans the upstream scorer passes one (fork 5/5) and never the other (microwave 0/5: GCR 2.0 for a fulfilled goal). Hand-written plans, 36 tasks: TCR 0.64 upstream scorer, 0.78 with each condition counted once (paper, GPT-4: 0.87). Local 7B stand-in for GPT-4: SR 2/36, TCR 5/36. Repeated for the pull request: fork 4/5, microwave 0/5 (goal reached 4/5), 36 tasks TCR 0.75 and 0.86"
fixes: "requirements resolved as of 2023-10-11 (openai 0.28.1); headless Vulkan build of AI2-THOR; Xvfb for cv2.imshow; 24 of 36 dataset lines repaired (invalid JSON), names in 5 tasks; one task per file (robot renaming bug); 300 px images; time limit per plan; local server in place of api.openai.com"
image_size: 2.19 GB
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
  the final state of the benchmark. The upstream scorer accepts one and rejects the other, because the scorer does not
  count two objects in one goal. The pass criterion, fixed before the first run, asked for both: **FAIL**.
- **B. Hand-written plans** for the other 34 tasks, to check the released skills, dataset and scorer. They are not answers
  of a language model. The upstream scorer accepts 23 of 36 tasks (28 when each condition counts once): **FAIL**.
- **C. A free 7B model in place of GPT-4**, all 36 tasks. The three prompts run end to end, but most of the code is not
  executable: 2 of 36 tasks succeed. This says nothing about GPT-4.

The result is **partial**.

The sections "Steps" to "Limitations / notes" describe the first replication, with the files of the branch `osrr-replication` of our fork.
The files of this pull request are a shorter version of them, and the main results were repeated; see "Checks for the pull request" at the end.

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
3. **Criteria, written before the first run**: A passes if the upstream scorer prints SR:1 in at least 4 of 5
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
7. **Part A at the upstream image size** (1000 x 1000, 10 runs): 3 runs reached the 600 s limit. In the fork run the last
   picture shows the working robot shut in a corner by the two idle robots. The microwave runs were still moving.
8. **Part B, first attempt**, stopped after 5 tasks. In 15.2 the light was never switched off, although the plan asks for it.
   Upstream stops the action thread about 2.5 s after the plan and drops what is still queued. Here steps with five 1000 x 1000
   pictures were slower than the robots add actions (every 0.5 s). Neither the plans nor the scorer read the pictures, so the
   demo now uses 300 x 300 and prints the number of lost actions. The same plan then scored SR:1.
9. **Final runs at 300 x 300**: part A again, then B and C, one run per task.
10. **Part C.** llama.cpp b13636 with Qwen2.5-Coder-7B-Instruct Q4_K_M on a laptop GPU with 6 GB (about 20 tokens/s, 646,185 prompt and
    55,711 answer tokens in total). The model wraps code in Markdown; the demo keeps the content of all code blocks. This rule was set before
    the first answer. 13 of the 36 answers have several blocks, often with an unallocated copy of the plan first, so
    another rule could rescue some of them. That was not tested.

Other jobs shared the computer (8 threads): load average 0.5 to 1.5 in step 7, 6 to 20 in the final A and B, up to 25 in C.
These plans run on wall time, so this can change results. `work_minutes` is the real elapsed time, mostly waiting for the shared
GPU and for the simulator, without a pause of 73 minutes.

## Result

Part A, final run (5 runs per plan, the rows shown are typical):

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
both then scored SR:1 with no lost actions. They are not counted above. 201.2 and 303.5 were **not repeated**.

In 21.3 RU is 0 because of our plan: upstream counts its two helper lines as robot transitions.

Part C: 24 plans raise an error, 2 have no valid syntax, 1 reached the time limit and 9 were scored. Frequent errors are a
missing robot argument (`GoToObject() missing 1 required positional argument`) and functions that are not defined. SR:1 only
for "Pick up the Pillow" and "Turn on the laptop". One of the five TC:1 is false: in 21.3 one of the two vegetables is in the
fridge, which the upstream scorer counts as 1.0.

## How to reproduce

First replication, with the local model of part C (`docker/run_llm.sh`), in the branch `osrr-replication-first` of our fork:

```bash
git clone -b osrr-replication https://github.com/OpenSourceRoboticsRepos/SMARTlab-Purdue__SMART-LLM.git
cd SMARTlab-Purdue__SMART-LLM
docker build -t smartllm:first .
docker run --rm --gpus all -e NVIDIA_DRIVER_CAPABILITIES=all --network none smartllm:first     # part A, exit code 1
```

Files of this pull request: see `docker/README.md`. Generated code should only be run in the container.

## Limitations / notes

- With an OpenAI key the upstream way still needs the dataset repairs. GPT-4 of 2023 may no longer be available.
- Start positions are random upstream and one run per task was made in B and C, so single results can change.
- Not covered: the other language models, baselines, ablations (Table III), variability (Table II) and real robots.
- Findings in the upstream code:
  - `end_thread.py` adds one completion per matching object and content, and then tests `gcr == 1.0`. A goal with two contents
    fails when fulfilled and passes when half fulfilled. With the shipped names, 13 of the 36 ground truths cannot be scored
    as complete by a correct plan, and 8 with repaired names. So the released scorer and dataset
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

## Checks for the pull request (2026-12-25)

The files of this pull request differ from those of the first replication:

- New: `docker/files_check.py` (`--part files`), checks of the task files, the robot names, the scorer and `PutObject`, which run in a second without GPU or simulator.
- The default demo runs these checks and each recorded plan once. Each criterion is printed with the same limits. The exit code only covers the working parts
  (the repaired files load; at least one run of a recorded plan reaches the goal); `STRICT=1` asks for all criteria.
- `SR2` is no longer printed. `TC_split` is new: the released scorer on the same final state, with one goal for each expected content.
- The local model of part C and its script are not included. `--source llm` now sends the requests of the released script directly to OpenAI, with the key of the user, or to the
  server in `OPENAI_API_BASE`.
- `docker/dataset.py DIR` writes the repaired task files.

The runs below were made on another computer (NVIDIA RTX 3090, containers with 2 CPU cores, load average 4 to 10 on 16 threads), with images of 300 pixels. The GPU stayed at or below 40 °C in all
readings. During a part of the runs another program used the same GPU.

- **Recorded plans, 5 runs each.** The generated code was compared with the two PDFs of the project page: it is the same.

  | Recorded plan | Upstream SR | Goal reached (`TC_split`) | Time limit of 600 s reached |
  | --- | --- | --- | --- |
  | Microwave a plate (15.5) | 0/5 (GCR 2.0 in 4 runs) | 4/5 | 1/5 |
  | Wash the fork (21.4) | 4/5 | 4/5 | 1/5 |

  The first replication had 5/5 goals for both. In the two runs that stopped, a robot was on its way to an object, and did not arrive. The scored runs took 77 to 178 s. In 1 of the 4 scored fork runs
  the fork could not be put in the sink (5 of 9 in the first replication).
- **All 36 tasks, one run each** (the first run of the two recorded plans, and the 34 hand-written plans; 76 minutes). They say nothing about a language model.

  | | First replication | This computer |
  | --- | --- | --- |
  | SR = 1, released scorer | 23/36 | 27/36 |
  | TC = 1, released scorer | 23/36 (0.64) | 27/36 (0.75) |
  | TC = 1, released scorer, one goal per content | - | 30/36 (0.83) |
  | All conditions hold, each counted once (`docker/score.py`) | 28/36 (0.78) | 31/36 (0.86) |

  The criterion (mean TC of 0.873) fails again. The 9 tasks without TC:1 are 15.5, 21.3, 209.4, 303.2 (goal reached, GCR 2.0), 209.2 (goal reached, `BROKEN`), and four in which the goal was not reached: 21.5 (end piece of the
  bread), 303.5 (the action that closes the blinds did not return before the end of the plan, and 161 actions were still queued), 414.3 (`Sink` is not a receptacle) and 414.4 (closed cabinet).
  One TC:1 is false: in 201.1 only one of watch and key chain was in a drawer, and the scorer gave GCR 1.0 and SR:1. 15.3, 15.4 and 201.2, which failed in the first replication, passed here.
  No run stopped at the limit, but five took 296 to 597 s; in those that we watched a robot was on its way to an object.
- **Way with a key** (`--source llm`), task 303.1: tested with a server inside the container and a dummy key, not with OpenAI. The key arrived with the three requests, no result file contained it, the Markdown
  fences of the answer were removed, and the plan then ran without the key and scored SR:1. Without a key file the demo stops with a message.

Remarks on the code, checked again:

- **Scorer.** `end_thread.py` was run unchanged on final states made from the ground truth, once with one object per name and once with the real list of objects of the seven scenes. Both give the
  same answer: with the goal fulfilled, 13 of the 36 released ground truths get `TC:0`, and 8 with corrected names: six with two contents in one entry (15.5, 21.3, 201.1, 209.4, 303.2, 414.3) and two with
  `BROKEN` (209.2, 303.5). The same six get `TC:1` with only one of the two contents. The scorer is right when every condition has its own entry, as in 201.5 (laptop opened, laptop on). With the
  contents split in this way only the two `BROKEN` tasks are left, and with a rule for `BROKEN` none. On the final state of our run of 209.2 the scorer with this rule gives TC:1.
- **Same scorer elsewhere.** LaMMA-P (ICRA 2025) uses the same `end_thread.py` and the same skills, and still has five of the six double entries in the files that its scripts load. We found no version with another count.
- **Task files.** 24 of 36 lines are not valid JSON (`None`; also a missing `]` in 303.5 and 303.6), as reported in issue #4. 209.1 is valid but has no goal, and 21.6 has no transition counts. The seven repaired files were loaded with
  the released `run_llm.py`: 36 tasks.
- **Robot names.** In that test, with the robots printed in `log.txt`, 12 of the 36 tasks had wrong names, and in 8 two robots had the same name. With `.copy()`, the change of the closed pull request #1
  (closed by its author, not merged), all names were right. As released only floor plan 6 loads, and its names are right.
- **`PutObject`.** Tested with the real object lists: a robot at one of the drawers (2 in floor plan 201), countertops (4 in 6), or cabinets (9 in 414) gets this one in 38 of 80, 47 of 160 and 44 of 360 cases,
  so the choice is random. In floor plans 15, 21 and 414 the object `Sink` is not a receptacle, only `SinkBasin` is; this explains the message in the fork runs. With one line changed
  (names in the order of the list, only receptacles), and without the `set` in the other skills, 21.4 and 201.1 ran three times each: all 6 runs reached the goal, and no action failed (Exec 1.00).
- **Fresh clone.** The branch of this pull request was cloned and built, and the default demo ran in this image: 15.5 with GCR 2.0 (goal reached, 171 s), 21.4 with SR:1 (78 s), exit code 0. With `STRICT=1` the same
  scores give exit code 1 (tested with these scores, without the simulator).
- **Not repeated**: images of 1000 pixels, and part C.

## Reviewer note (main session, 2026-12-25)

- `partial`: the released scripts, skills and scorer run, but no number of Table I was reproduced, because GPT-4 was not used. The numbers for the 36 tasks come from 34 hand-written plans and two published ones, and are not a
  result of SMART-LLM.
- The counts of the robot names (12 and 8 tasks) and of the scorer (13, 8 and 6 tasks) were computed again with separate scripts during the preparation of the pull request, not by the reviewer.
- Known before this work: the JSON errors (issue #4) and the shared robot objects (pull request #1). New: the count of two contents, the missing rule for `BROKEN`, and the order in `PutObject`.
- PR branch checked (2026-12-25): the 10 recorded runs and the 34 other tasks were counted again from the result files, the 24 invalid lines of the task files with an own script, and the counting rule of `end_thread.py` and the order in `PutObject` were read in the source.
