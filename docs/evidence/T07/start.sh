#!/bin/bash
# Starts the containers in four ways and asks one question in each. The models must be downloaded.
set -euo pipefail
cd "$(dirname "$0")/../../.."
export COMPOSE_FILE=docker-compose.yml # the settings in .env do not count here
gpu="-f docker-compose.yml -f docker-compose.gpu.yml"

check() {
    docker compose ps --format '  {{.Service}}: {{.Status}}'
    docker compose exec -T app python - <docs/evidence/T07/ask.py
    docker compose down 2>/dev/null
}

start() {
    echo "\$ $1"
    local began=$SECONDS
    eval "$2" 2>/dev/null
    echo "healthy after $((SECONDS - began)) s"
}

docker compose down 2>/dev/null
echo "=== 1. CPU"
start "docker compose up" "docker compose up -d --wait app ollama"
docker compose up --no-log-prefix models 2>/dev/null | grep -E 'already|done|WARNING'
check

echo
echo "=== 2. NVIDIA GPU, first start on this machine (the driver's cache is emptied before)"
docker compose run --rm -T --no-deps --entrypoint rm ollama -rf /root/.ollama/cuda-cache 2>/dev/null
start "docker compose $gpu up" "docker compose $gpu up -d --wait app ollama"
check

echo
echo "=== 2b. The same, after docker compose down"
start "docker compose $gpu up" "docker compose $gpu up -d --wait app ollama"
check

echo
echo "=== 3. Ollama on the host, here a container that publishes its port"
image=$(docker compose config --images | grep '^ollama/' | sort -u)
docker run -d --rm --name host-ollama --gpus all -p 127.0.0.1:11436:11434 \
    -e CUDA_CACHE_PATH=/root/.ollama/cuda-cache \
    -v annual-report-analyst_models:/root/.ollama "$image" >/dev/null
trap 'docker stop host-ollama >/dev/null' EXIT
start "OLLAMA_BASE_URL=http://host.docker.internal:11436 docker compose up --no-deps app" \
    "OLLAMA_BASE_URL=http://host.docker.internal:11436 docker compose up -d --wait --no-deps app"
check

echo
echo "=== 4. Recorded answers, no Ollama"
start "LLM_MODE=replay docker compose up --no-deps app" \
    "LLM_MODE=replay docker compose up -d --wait --no-deps app"
check
