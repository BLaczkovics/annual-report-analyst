"""Load the main model and the embedding model together and measure them.

    python3 docs/evidence/T03/models.py http://127.0.0.1:11434

Fails if one of them is not completely on the GPU. Needs only the standard library.
"""

import json
import subprocess
import sys
import time
import urllib.request
from typing import Any

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:11434"
CHAT, EMBED = "qwen3:8b", "bge-m3:latest"
PASSAGE = "Operating profit fell because of lower refining margins and higher energy taxes. " * 60


def call(path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(URL + path, data, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request) as response:
        answer: dict[str, Any] = json.load(response)
    return answer


def gpu_memory() -> str:
    query = ["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader"]
    return subprocess.run(query, check=True, capture_output=True, text=True).stdout.strip()


def embed(text: str) -> None:
    call("/api/embed", {"model": EMBED, "input": text, "keep_alive": "30m"})


def chat(text: str) -> dict[str, Any]:
    options = {"temperature": 0, "seed": 7, "num_ctx": 8192, "num_predict": 60}
    message = {"role": "user", "content": text}
    return call(
        "/api/chat",
        {
            "model": CHAT,
            "messages": [message],
            "options": options,
            "stream": False,
            "think": False,
            "keep_alive": "30m",
        },
    )


def main() -> int:
    print("Ollama", call("/api/version")["version"])
    for model in (EMBED, CHAT):  # unload both, to measure the start as well
        call("/api/generate", {"model": model, "keep_alive": 0})
    time.sleep(5)
    print("GPU memory, no model loaded:", gpu_memory())

    started = time.perf_counter()
    embed("start")
    print(f"first embedding, loading included: {time.perf_counter() - started:.1f} s")
    started = time.perf_counter()
    chat("Say hello.")
    print(f"first answer, loading included: {time.perf_counter() - started:.1f} s")

    print("\ncall  embedding s  answer s  prompt tokens/s  output tokens/s")
    for number in range(1, 11):
        started = time.perf_counter()
        embed(f"query {number}: operating margin")
        embedded = time.perf_counter()
        r = chat(f"{number}. {PASSAGE} Summarise.")
        done = time.perf_counter()
        prompt = r["prompt_eval_count"] / r["prompt_eval_duration"] * 1e9
        output = r["eval_count"] / r["eval_duration"] * 1e9
        print(
            f"{number:4}  {embedded - started:11.2f}  {done - embedded:8.2f}"
            f"  {prompt:15.0f}  {output:15.1f}"
        )

    print("\nGPU memory, both loaded:", gpu_memory())
    loaded = {m["name"]: m for m in call("/api/ps")["models"]}
    for name, m in loaded.items():
        share = m["size_vram"] / m["size"]
        print(f"{name}: {m['size'] / 1e9:.1f} GB, {share:.0%} on the GPU,", end=" ")
        print(f"context {m['context_length']}, digest {m['digest'][:12]}")
    passed = set(loaded) >= {CHAT, EMBED} and all(
        m["size_vram"] == m["size"] for m in loaded.values()
    )
    print("\nresult:", "both models are completely on the GPU" if passed else "FAILED")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
