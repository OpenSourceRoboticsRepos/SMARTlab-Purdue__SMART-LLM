# SMART-LLM (IROS 2024) without a display: checks of the benchmark files, and multi-robot plans in AI2-THOR.
#
#   docker build -t smartllm .
#   docker run --rm --network none smartllm docker/start.sh --part files          # a few seconds, CPU
#   docker run --rm --gpus all -e NVIDIA_DRIVER_CAPABILITIES=all --network none smartllm     # plus two plans
#
# The demo does NOT use GPT-4: it replays the generated code of the two tasks on the project page.
# docker/README.md explains the other runs, also the one with GPT-4 and your own OpenAI key.
# AI2-THOR needs a GPU with Vulkan: its headless build refuses software renderers.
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

# Vulkan driver of the NVIDIA container runtime.
RUN mkdir -p /etc/vulkan/icd.d \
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
