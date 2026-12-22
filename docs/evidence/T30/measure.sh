#!/bin/bash
# What a first start takes in space, and how long answers take without a graphics card.
# Leaves the app stopped. Start it again with docker compose up.
set -euo pipefail
cd "$(dirname "$0")/../../.."
export COMPOSE_FILE=docker-compose.yml

echo "=== Sizes on the disk, in GB"
size() { docker image inspect --format '{{.Size}}' "$1" | awk -v name="$2" '{printf "%s: %.1f\n", name, $1 / 1e9}'; }
docker compose stop > /dev/null 2>&1
docker compose up --detach --wait ollama > /dev/null 2>&1
size "$(docker compose config --images | grep analyst-app)" "image of the app"
size "$(docker compose config --images | grep -m 1 ollama)" "image of Ollama"
docker compose exec -T ollama du -sb /root/.ollama/models | awk '{printf "models: %.1f\n", $1 / 1e9}'
docker compose exec -T ollama ollama list

echo "=== Without a graphics card"
LLM_TIMEOUT=1800 docker compose run --rm -T --no-deps -v "$PWD/docs/evidence/T30:/work:ro" \
  -e PYTHONPATH=/app --entrypoint python evaluate /work/cpu.py 2> /dev/null
