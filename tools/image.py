"""Look into the app image: what is installed, what must not be there, and who runs it.

docker compose build app
python -m tools.image
"""

import json
import subprocess
import sys

IMAGE = "annual-report-analyst-app"
FORBIDDEN = ("docling", "docling_core", "arelle", "pdfplumber", "torch", "transformers")
OUTSIDE_THE_APP = ("ingest", "evaluation", "tools", "tests")

INSIDE = """
import importlib.metadata as m, importlib.util as u, json, os, sys
names = sys.argv[1:]
print(json.dumps({
    "user": os.getuid(),
    "found": [n for n in names if u.find_spec(n)],
    "packages": sorted(f"{d.metadata['Name']} {d.version}" for d in m.distributions()),
}))
"""


def main() -> int:
    run = ["docker", "run", "--rm", IMAGE, "python", "-c", INSIDE, *FORBIDDEN, *OUTSIDE_THE_APP]
    inside = json.loads(subprocess.run(run, check=True, capture_output=True, text=True).stdout)
    inspect = ["docker", "image", "inspect", IMAGE, "--format", "{{.Size}}"]
    size = int(subprocess.run(inspect, check=True, capture_output=True, text=True).stdout)

    print(f"{IMAGE}: {size / 1e6:.0f} MB, user {inside['user']}")
    print(f"searched for: {', '.join(FORBIDDEN + OUTSIDE_THE_APP)}")
    print(f"found: {', '.join(inside['found']) or 'none'}")
    print(f"{len(inside['packages'])} packages:")
    for package in inside["packages"]:
        print(f"  {package}")
    if inside["found"] or inside["user"] == 0:
        print("FAILED")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
