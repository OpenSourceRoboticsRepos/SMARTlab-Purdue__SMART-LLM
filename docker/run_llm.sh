#!/bin/bash
# Whole SMART-LLM pipeline with a free local language model instead of GPT-4: starts a llama.cpp
# server and lets the unmodified scripts/run_llm.py ask it for the three stages.
#
#   docker run --rm --gpus all -e NVIDIA_DRIVER_CAPABILITIES=all -v "$PWD/models:/models" \
#       -v "$PWD/out:/out" -e DEMO_OUT=/out --user "$(id -u):$(id -g)" \
#       osrr/smartlab-purdue__smart-llm:demo docker/run_llm.sh [--tasks 6]
#
# It only generates the plans. Run them afterwards in a container without network or GPU:
#   docker run --rm --network none ... docker/start.sh --source llm --stage execute
# MODEL_FILE is downloaded into /models on first use (4.7 GB). Without a GPU, llama.cpp uses the CPU.
set -euo pipefail
MODEL_FILE="${MODEL_FILE:-qwen2.5-coder-7b-instruct-q4_k_m.gguf}"
MODEL_URL="${MODEL_URL:-https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct-GGUF/resolve/main/$MODEL_FILE}"
if [ ! -f "/models/$MODEL_FILE" ]; then
  curl -fL --retry 20 --retry-all-errors -C - -o "/models/$MODEL_FILE.part" "$MODEL_URL"
  mv "/models/$MODEL_FILE.part" "/models/$MODEL_FILE"
fi
LOG="${DEMO_OUT:-$(mktemp -d)}/llama_server.log"
# 8-bit key/value cache, so that the 4-bit model and 12288 tokens of context fit in 6 GB.
/opt/llama/llama-server -m "/models/$MODEL_FILE" --host 127.0.0.1 --port 8081 --seed 0 \
  -c 12288 -np 1 -fa on -ctk q8_0 -ctv q8_0 -ngl "${GPU_LAYERS:-99}" >> "$LOG" 2>&1 &
SERVER=$!
trap 'kill $SERVER' EXIT
for _ in $(seq 300); do
  curl -fs http://127.0.0.1:8081/health > /dev/null && break
  kill -0 "$SERVER" || { tail -20 "$LOG"; exit 1; }
  sleep 1
done
export DEMO_LLM_URL=http://127.0.0.1:8081
xvfb-run -a -s "-screen 0 1280x1100x24" python docker/smartllm_demo.py --source llm --stage generate "$@"
