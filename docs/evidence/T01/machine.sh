#!/usr/bin/env bash
# Records the machine the project is built and measured on. Run inside WSL:
#   docs/evidence/T01/machine.sh > docs/evidence/T01/machine.txt
run() { printf '\n$ %s\n' "$1"; bash -c "$1" 2>&1 | tr -d '\r\0'; }
echo "Recorded: $(date -Is)"
run 'uname -r; . /etc/os-release; echo "$PRETTY_NAME"'
run 'wsl.exe --version'
run 'nproc; free -g | head -2'
run 'df -h / /mnt/c | cat'
run 'nvidia-smi --query-gpu=name,driver_version,memory.total,memory.used --format=csv'
run 'docker version --format "client {{.Client.Version}}, server {{.Server.Version}}"; docker compose version'
run 'docker info --format "memory {{.MemTotal}}, cpus {{.NCPU}}"'
run 'docker run --rm --gpus all ubuntu:24.04 nvidia-smi --query-gpu=name,memory.total,memory.used --format=csv'
run 'powershell.exe -NoProfile -Command "if (Get-Command ollama -ErrorAction SilentlyContinue) { ollama --version } else { \"ollama: not installed on Windows\" }"'
run 'command -v ollama || echo "ollama: not installed in WSL"'
run 'curl -s -m 5 http://localhost:11434/api/version || echo "port 11434: no answer"'
