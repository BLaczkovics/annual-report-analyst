"""Check the user guide: its parts, its links, the files it names and its commands.

    python -m tools.guide          list what is wrong
    python -m tools.guide --list   list every command as it is written

A command is not run here. It is wrong if the program, service, option or setting is not there.
"""

import argparse
import re
import shlex
import subprocess
import sys
import tomllib
from collections.abc import Iterator
from pathlib import Path

import yaml

from tools.repo import ROOT

GUIDE = Path("docs/user-guide.md")
REPOSITORY = "https://github.com/BLaczkovics/annual-report-analyst"
PARTS = ("What it does", "How to operate it", "What you should see", "Proof")
_BLOCK = re.compile(r"^```bash\n(.*?)^```", re.M | re.S)
_CODE = re.compile(r"`([^`\n]+)`")
_COMMAND = re.compile(r"(?:[A-Z_]+=\S+ )*(?:docker|make|uv|cp) \S")
_LINK = re.compile(r"\]\(([^)\s]+)\)")
_COMPOSE_OPTIONS = {"--build", "--no-deps", "--rm"}  # the ones the guide needs
_SETTING = re.compile(r"([A-Z][A-Z_]+)=")


def commands(text: str) -> list[str]:
    """Every command of the guide once, in blocks and inside a sentence or a table."""
    found = [line for block in _BLOCK.findall(text) for line in block.splitlines() if line]
    inline = [code for code in _CODE.findall(_BLOCK.sub("", text)) if _COMMAND.match(code)]
    return list(dict.fromkeys(found + inline))


def unnamed(text: str, root: Path = ROOT) -> list[str]:
    """Programs that can be started, and that no command of the guide starts."""
    started = " ".join(commands(text)).replace("--rm ingest", "ingest.run").split()
    found = []
    for folder in ("src", "ingest", "evaluation", "tools"):
        for path in sorted((root / folder).rglob("*.py")):
            if '__name__ == "__main__"' in path.read_text(encoding="utf-8"):
                place = path.relative_to(root / "src" if folder == "src" else root)
                name = ".".join(place.with_suffix("").parts).removesuffix(".__main__")
                if name not in started:
                    found.append(name)
    return found


def problems(text: str, root: Path = ROOT, folder: str = "docs") -> list[str]:
    found = [*_missing_parts(text), *broken_links(text, root / folder)]
    for name in dict.fromkeys(_CODE.findall(_BLOCK.sub("", text))):
        is_path = re.fullmatch(r"[\w.-]+/[\w./-]*", name) is not None
        if is_path and not (root / name).exists() and not _is_ignored(root, name):
            found.append(f"no such file: {name}")
    return found + wrong_commands(text, root)


def wrong_commands(text: str, root: Path = ROOT) -> list[str]:
    """Every command that cannot work as it is written, with the reason."""
    return [f"{command}: {wrong}" for command in commands(text)
            if (wrong := _wrong(shlex.split(command), root))]  # fmt: skip


def _missing_parts(text: str) -> Iterator[str]:
    for section in re.split(r"^## ", _BLOCK.sub("", text), flags=re.M)[1:]:
        title = section.splitlines()[0]
        if [p for p in re.findall(r"^\*\*(.+?)\.\*\*", section, re.M) if p in PARTS] != [*PARTS]:
            yield f"{title}: needs these parts once, in this order: {', '.join(PARTS)}"


def broken_links(text: str, folder: Path) -> Iterator[str]:
    """Links to files and headings of this repository. Other sites are not asked."""
    for target in dict.fromkeys(_LINK.findall(_BLOCK.sub("", text))):
        if re.match(r"[a-z]+:", target):
            continue
        name, _, heading = target.partition("#")
        path = folder / name
        if name and not path.exists():
            yield f"no such file: {target}"
        elif heading:
            there = path.read_text(encoding="utf-8") if name else text
            if heading not in map(_anchor, re.findall(r"^#+ (.+)$", there, re.M)):
                yield f"no such heading: {target}"


def _anchor(heading: str) -> str:
    return re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")


def _is_ignored(root: Path, name: str) -> bool:
    """Files that only exist after a command, such as downloaded reports."""
    return subprocess.run(["git", "check-ignore", "-q", name], cwd=root).returncode == 0


def _wrong(words: list[str], root: Path) -> str | None:
    # Compose passes on only what its file asks for, and the program knows nothing of the others.
    if "docker" in words:
        settings = re.findall(r"\$\{(\w+)", (root / "docker-compose.yml").read_text("utf-8"))
    else:
        settings = re.findall(r'alias="(\w+)"', (root / "src/analyst/config.py").read_text("utf-8"))
    given = []
    while setting := _SETTING.match(words[0]):
        if setting[1] not in settings:
            return f"nothing reads {setting[1]}"
        given.append(words[0])
        words = words[1:]
    match words:
        case ["git", "clone", address]:
            return None if address == f"{REPOSITORY}.git" else f"not this repository: {address}"
        case ["cd", folder]:
            name = REPOSITORY.rsplit("/", 1)[1]
            return None if folder == name else f"cloning makes no such folder: {folder}"
        case ["cp", source, _]:
            return None if (root / source).exists() else f"no such file: {source}"
        case ["make", target]:
            rules = (root / "Makefile").read_text(encoding="utf-8")
            return None if re.search(rf"^{target}:", rules, re.M) else f"no such target: {target}"
        case ["uv", "sync", "--group", group]:
            groups = tomllib.loads((root / "pyproject.toml").read_text())["dependency-groups"]
            return None if group in groups else f"no such group: {group}"
        case ["uv", "run", *rest] if rest:
            rest = rest[1:] if rest[0] == "--no-sync" else rest
            if rest[:2] == ["python", "-m"] and rest[2:]:
                if not {"LLM_MODE=replay", "LLM_MODE=record"} & {*given} and _needs_model(
                    rest[2], root
                ):
                    return "needs the model, and Compose opens no port to it. Run it in Docker"
                return _wrong_module(rest[2], rest[3:], root)
            if rest[:2] == ["pytest", "-k"]:
                tests = (path.read_text("utf-8") for path in (root / "tests").rglob("test_*.py"))
                return None if any(rest[2] in text for text in tests) else "no such test"
        case ["docker", "compose", "--profile", profile, *rest] if rest:
            services = yaml.safe_load((root / "docker-compose.yml").read_text("utf-8"))["services"]
            profiles = {name for one in services.values() for name in one.get("profiles", [])}
            if profile not in profiles:
                return f"no such profile: {profile}"
            return _wrong_service(rest, root)
        case ["docker", "compose", *rest] if rest:
            return _wrong_service(rest, root)
    return "not a command this check knows"


def _wrong_service(words: list[str], root: Path) -> str | None:
    services = yaml.safe_load((root / "docker-compose.yml").read_text("utf-8"))["services"]
    action, *rest = words
    named = [word for word in rest if not word.startswith("-")]
    own = rest[: rest.index(named[0])] if named and action in ("run", "exec") else rest
    if unknown := [word for word in own if word.startswith("-") and word not in _COMPOSE_OPTIONS]:
        return f"no such option: {', '.join(unknown)}"
    if action == "run":
        if not named or named[0] not in services:
            return f"no such service: {' '.join(named[:1])}"
        after = rest[rest.index(named[0]) + 1 :]
        if named[0] == "ingest":
            return _wrong_module("ingest.run", after, root)
        return _wrong_module(after[0], after[1:], root) if after else "names no module"
    if action == "exec":
        named = named[:1] or [""]  # the rest is a command inside the container
    elif action not in ("up", "down", "stop"):
        return f"not an action this check knows: {action}"
    return next((f"no such service: {name}" for name in named if name not in services), None)


def _wrong_module(module: str, words: list[str], root: Path) -> str | None:
    if (text := _source(module, root)) is None:
        return f"no such module: {module}"
    own = words[: words.index("--")] if "--" in words else words
    options = (word for word in own if word.startswith("--"))
    missing = [option for option in options if f'"{option}"' not in text]
    return f"no such option: {', '.join(missing)}" if missing else None


def _needs_model(module: str, root: Path) -> bool:
    return re.search(r"\bLLM\(", _source(module, root) or "") is not None


def _source(module: str, root: Path) -> str | None:
    place = Path(*module.split("."))
    for folder in (root, root / "src"):
        for path in (folder / place.with_suffix(".py"), folder / place / "__main__.py"):
            if path.exists():
                return path.read_text(encoding="utf-8")
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="Check the user guide.")
    parser.add_argument("--list", action="store_true", help="list the commands")
    text = (ROOT / GUIDE).read_text(encoding="utf-8")
    if is_list := parser.parse_args().list:
        found = commands(text)
    else:
        found = problems(text) + [f"not in the guide: {name}" for name in unnamed(text)]
    print("\n".join(found) or f"{GUIDE}: nothing wrong, {len(commands(text))} commands")
    return 0 if is_list or not found else 1


if __name__ == "__main__":
    sys.exit(main())
