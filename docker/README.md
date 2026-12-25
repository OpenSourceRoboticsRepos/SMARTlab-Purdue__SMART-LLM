# SMART-LLM in Docker

The image contains the headless build of AI2-THOR 5.0.0 and the repository. An NVIDIA GPU with Vulkan and the NVIDIA
container toolkit are needed, except for the checks of the files.

```bash
docker build -t smartllm .
```

## Without a key

GPT-4 is **not** used here. A small server inside the container answers the unchanged scripts with plans that already exist:
the generated code of two tasks from the project page (`--source recorded`), or plans that we wrote by hand
(`--source reference`). This tests the task files, the robot skills and the scorer. It says nothing about the language
model or about Table I of the paper.

```bash
# checks of the task files, the scorer and PutObject (CPU, a few seconds)
docker run --rm --network none smartllm docker/start.sh --part files

# the same, and the two recorded plans in AI2-THOR (about 5 minutes)
docker run --rm --gpus all -e NVIDIA_DRIVER_CAPABILITIES=all --network none smartllm

# the recorded plans, five runs each (about 20 minutes)
docker run --rm --gpus all -e NVIDIA_DRIVER_CAPABILITIES=all --network none smartllm docker/start.sh --part plans --repeats 5

# hand-written plans for all 36 tasks (about 80 minutes); --tasks 6 runs one floor plan, --tasks 15.5 one task
docker run --rm --gpus all -e NVIDIA_DRIVER_CAPABILITIES=all --network none smartllm docker/start.sh --part plans --source reference
```

Start positions are random, and a plan can stop at its limit of 600 s because one robot blocks another. The exit code
tells if the working parts work: the repaired files load, and at least one recorded plan reaches the goal of the benchmark. With
`-e STRICT=1` the criterion must pass too; this fails at present, because the scorer rejects a plate with two objects.

## Repaired task files

`run_llm.py` can read `FloorPlan6.json`, but not the other six files. This writes repaired copies of the seven files to `fixed/`; with
`--split` every expected content is a goal of its own, so that the scorer counts it once:

```bash
mkdir -p fixed
docker run --rm --user $(id -u):$(id -g) -v "$PWD/fixed:/fixed" smartllm python docker/dataset.py /fixed --split
```

## With GPT-4 and your own key

We have no key, so we tested these commands only with a local server in place of OpenAI.

Write the key to a file outside the repository, here `~/openai_key.txt`, without a line break at the end
(`printf %s "$KEY" > ~/openai_key.txt`). It is mounted when the container starts. It is not stored in the image, and the
results only hold a link to `/run/api_key.txt`. The requests (three per task) are paid by your account.

```bash
mkdir -p out
RUN="docker run --rm --gpus all -e NVIDIA_DRIVER_CAPABILITIES=all --user $(id -u):$(id -g) -v $PWD/out:/out -e DEMO_OUT=/out"

# 1. the plans, with the released script and prompts (needs the network and the key)
$RUN -v "$HOME/openai_key.txt:/run/api_key.txt:ro" smartllm docker/start.sh --part plans --source llm --stage generate --tasks 6

# 2. run the generated code in AI2-THOR (no key, no network)
$RUN --network none smartllm docker/start.sh --part plans --source llm --stage execute --tasks 6
```

`--gpt-version` takes the names that `run_llm.py` accepts (`gpt-4` by default). Any other server with the OpenAI
interface can be used with `-e OPENAI_API_BASE=http://.../v1`; it receives the same model name.

## What the demo changes

The files in `scripts/`, `data/` and `resources/` are not modified. In the copy used for each task:

- `dataset.py` repairs the task lines, and each task gets its own file.
- `hook/sitecustomize.py` starts AI2-THOR without a display, with images of 300 pixels (`--size 1000`: as released).
- `novideo/ffmpeg` skips the videos (`--video` keeps them).
- With `--source llm`, Markdown fences are removed from `code_plan.py`.

`files_check.py` holds the checks without a simulator, and `score.py` a second score, which counts every goal condition once.
