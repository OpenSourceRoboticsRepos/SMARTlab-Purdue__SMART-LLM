# Headless demo of SMART-LLM (IROS 2024): multi-robot plans executed and scored in AI2-THOR.
#
#   docker build -t osrr/smartlab-purdue__smart-llm:demo .
#   docker run --rm --gpus all -e NVIDIA_DRIVER_CAPABILITIES=all --network none \
#       osrr/smartlab-purdue__smart-llm:demo                     # two recorded plans, 4 to 20 minutes
#
# A GPU with Vulkan is required: the headless AI2-THOR refuses software renderers.
#
# The paper uses GPT-4 (paid API). The default demo sends no request to it: a replay server
# returns the generated code that the authors published on the project page, and the unmodified
# scripts/run_llm.py and scripts/execute_plan.py do the rest.
# More options are in docker/smartllm_demo.py; docker/run_llm.sh uses a free local model.
FROM python:3.9-slim-bookworm

RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      ca-certificates curl ffmpeg libgl1 libglib2.0-0 libegl1 libgomp1 libvulkan1 \
      libxcursor1 libxrandr2 libxinerama1 libxi6 libxext6 procps unzip xauth xvfb \
 && rm -rf /var/lib/apt/lists/*

# requirments.txt is unpinned: resolve it as of the last upstream commit (10 October 2023).
RUN pip install --no-cache-dir uv==0.5.11
ENV UV_SYSTEM_PYTHON=1 UV_NO_CACHE=1 UV_HTTP_TIMEOUT=300
COPY requirments.txt /tmp/requirements.txt
RUN uv pip install --exclude-newer 2023-10-11 -r /tmp/requirements.txt

# Local model server, used only by docker/run_llm.sh (Vulkan build: NVIDIA/AMD/Intel GPU, or CPU).
ARG LLAMA_CPP=b13636
RUN mkdir /opt/llama && curl -fsSL --retry 8 --retry-all-errors \
      "https://github.com/ggml-org/llama.cpp/releases/download/${LLAMA_CPP}/llama-${LLAMA_CPP}-bin-ubuntu-vulkan-x64.tar.gz" \
    | tar xz -C /opt/llama --strip-components=1 \
 && mkdir -p /etc/vulkan/icd.d \
 && echo '{"file_format_version": "1.0.0", "ICD": {"library_path": "libEGL_nvidia.so.0", "api_version": "1.3"}}' \
      > /etc/vulkan/icd.d/nvidia_icd.json

# AI2-THOR simulator of ai2thor 5.0.0 (800 MB), placed where the package looks for it. This is the
# headless Vulkan build, which works without an X server on the GPU.
ARG THOR_BUILD=thor-CloudRendering-f0825767cd50d69f666c7f282e54abfe58f1e917
ARG THOR_SHA256=1fd5f998644a6dd522a4cf6604c05360a75a5c27f450a7486c20e52dc2b67bb9
ARG THOR_URL=https://s3-us-west-2.amazonaws.com/ai2-thor-public/builds
RUN useradd -m thor
USER thor
RUN mkdir -p ~/.ai2thor/releases ~/.ai2thor/tmp && cd ~/.ai2thor/tmp \
 && curl -fsSL --retry 20 --retry-all-errors -C - -o b.zip "${THOR_URL}/${THOR_BUILD}.zip" \
 && echo "${THOR_SHA256}  b.zip" | sha256sum -c - \
 && unzip -q b.zip -d ~/.ai2thor/releases/${THOR_BUILD} && rm b.zip \
 && chmod 755 ~/.ai2thor/releases/${THOR_BUILD}/${THOR_BUILD} \
 && chmod a+rwx ~ ~/.ai2thor ~/.ai2thor/releases ~/.ai2thor/tmp

COPY --chown=thor . /opt/smartllm
ENV HOME=/home/thor PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 QT_LOGGING_RULES="*=false"
WORKDIR /opt/smartllm
CMD ["docker/start.sh"]
