"""The images are pinned, and the default start needs no GPU."""

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

from analyst.config import Settings

ROOT = Path(__file__).parents[2]
PINNED = re.compile(r"[\w./-]+:[\w.-]+@sha256:[0-9a-f]{64}")


def compose(name: str) -> dict[str, Any]:
    content: dict[str, Any] = yaml.safe_load((ROOT / name).read_text(encoding="utf-8"))
    return content


@pytest.mark.req("PK-5")
def test_images_are_pinned_by_digest() -> None:
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    stages = re.findall(r"^FROM (\S+) AS (\S+)$", dockerfile, flags=re.MULTILINE)
    names = {stage for _, stage in stages} | {"scratch"}  # which is empty
    outside = [image for image, _ in stages if image not in names]
    services = compose("docker-compose.yml")["services"].values()
    outside += [service["image"] for service in services if "build" not in service]
    assert len(outside) == 4
    for image in outside:
        assert PINNED.fullmatch(image), image


@pytest.mark.req("PK-1")
def test_gpu_is_reserved_only_in_the_second_file() -> None:
    assert not any("deploy" in s for s in compose("docker-compose.yml")["services"].values())
    reservations = compose("docker-compose.gpu.yml")["services"]["ollama"]["deploy"]["resources"]
    assert reservations["reservations"]["devices"][0]["driver"] == "nvidia"


@pytest.mark.req("PK-1")
@pytest.mark.skipif(not shutil.which("docker"), reason="needs Docker")
@pytest.mark.parametrize("second", [[], ["-f", "docker-compose.gpu.yml"]])
def test_compose_files_are_valid(second: list[str]) -> None:
    command = ["docker", "compose", "-f", "docker-compose.yml", *second, "config", "--quiet"]
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


@pytest.mark.req("PK-1")
@pytest.mark.skipif(not shutil.which("docker"), reason="needs Docker")
def test_one_setting_gives_every_command_the_gpu() -> None:
    """With -f on one command only, the next command started Ollama again without the GPU."""
    command = ["docker", "compose", "--env-file", "docker/gpu.env", "--profile", "ingest"]
    result = subprocess.run(
        [*command, "config", "--format", "json"], cwd=ROOT, capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr
    ollama = json.loads(result.stdout)["services"]["ollama"]
    assert ollama["deploy"]["resources"]["reservations"]["devices"][0]["driver"] == "nvidia"


@pytest.mark.req("PK-1")
def test_guide_never_names_the_gpu_file_in_a_command() -> None:
    guide = (ROOT / "docs/user-guide.md").read_text(encoding="utf-8")
    assert "-f docker-compose.gpu.yml" not in guide
    assert "cp docker/gpu.env .env" in guide
    assert ".env" in (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()


@pytest.mark.req("ING-9", "PK-3")
def test_images_that_read_pdfs_have_fonts() -> None:
    """Two reports do not contain Arial. Without any font, Docling sees boxes in place of text,
    and finds no table on page 8 of the MVM report for 2024."""
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    reader = dockerfile.split("FROM base AS reader\n")[1].split("\nFROM ")[0]
    assert "fonts-dejavu-core" in reader
    assert "FROM reader AS ingest\n" in dockerfile
    assert "FROM reader AS evaluate\n" in dockerfile


@pytest.mark.req("PK-3")
def test_only_the_app_starts_by_default() -> None:
    services = compose("docker-compose.yml")["services"]
    assert services["ingest"]["profiles"] == ["ingest"]
    assert services["evaluate"]["profiles"] == ["evaluate"]
    assert "profiles" not in services["app"]


@pytest.mark.req("PK-2")
def test_one_variable_points_the_app_at_another_ollama() -> None:
    environment = compose("docker-compose.yml")["services"]["app"]["environment"]
    assert environment["OLLAMA_BASE_URL"] == "${OLLAMA_BASE_URL:-http://ollama:11434}"
    assert Settings.from_env({"OLLAMA_BASE_URL": "http://other:1"}).ollama_url == "http://other:1"


@pytest.mark.req("PK-1")
def test_compiled_gpu_code_survives_a_new_container() -> None:
    """The driver compiles about 100 MB for the first answer, which takes more than a minute."""
    ollama = compose("docker-compose.yml")["services"]["ollama"]
    folder = ollama["volumes"][0].split(":")[1]
    assert ollama["environment"]["CUDA_CACHE_PATH"].startswith(f"{folder}/")


def test_ports_are_open_to_this_machine_only() -> None:
    for service in compose("docker-compose.yml")["services"].values():
        for port in service.get("ports", []):
            assert port.startswith("127.0.0.1:")


@pytest.mark.req("PK-4")
def test_downloaded_models_are_the_ones_the_app_uses() -> None:
    lines = (ROOT / "docker" / "models.txt").read_text(encoding="utf-8").splitlines()
    models = dict(line.split() for line in lines if not line.startswith("#"))
    assert set(models) == {Settings().model, Settings().embedding_model}
    assert all(re.fullmatch(r"[0-9a-f]{12}", id_) for id_ in models.values())
    services = compose("docker-compose.yml")["services"]
    assert services["ollama"]["volumes"] == ["models:/root/.ollama"]


@pytest.mark.req("DOC-2", "MD-1")
@pytest.mark.parametrize("name", ["app", "evaluate"])
def test_settings_of_the_model_reach_the_containers(name: str) -> None:
    """A setting that Compose does not pass on has no effect, and nobody is told."""
    service = compose("docker-compose.yml")["services"][name]
    settings = {field.alias for field in Settings.model_fields.values()}
    paths = {"ANALYST_DATABASE", "RERANKER_PATH", "LLM_RECORDINGS"}  # fixed inside the image
    assert set(service["environment"]) == settings - paths


@pytest.mark.req("PK-7")
@pytest.mark.parametrize("name", ["app", "evaluate"])
def test_recorded_answers_are_in_the_containers(name: str) -> None:
    """Without them, replay mode opens the page and can answer nothing."""
    volumes = compose("docker-compose.yml")["services"][name]["volumes"]
    assert "./tests/recordings:/app/tests/recordings" in volumes


@pytest.mark.req("DOC-2")
def test_new_report_is_seen_without_building_again() -> None:
    services = compose("docker-compose.yml")["services"]
    for name in ("ingest", "evaluate"):
        assert "./ingest:/app/ingest:ro" in services[name]["volumes"]


@pytest.mark.req("PK-1")
def test_every_container_reaches_ollama_on_the_host() -> None:
    services = compose("docker-compose.yml")["services"]
    for name in ("app", "ingest", "evaluate"):
        assert services[name]["extra_hosts"] == ["host.docker.internal:host-gateway"]


@pytest.mark.req("PK-3")
def test_app_does_not_ask_the_internet_for_its_own_address() -> None:
    """Streamlit does this at every start and prints the answer, unless it is told an address."""
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "STREAMLIT_BROWSER_SERVER_ADDRESS=localhost" in dockerfile


@pytest.mark.req("PK-7")
def test_replay_mode_starts_with_one_command() -> None:
    """docker compose up replay: no setting in front, which PowerShell would not take."""
    services = compose("docker-compose.yml")["services"]
    replay = services["replay"]
    assert replay["image"] == services["app"]["image"]
    assert replay["environment"]["LLM_MODE"] == "replay"
    assert replay["profiles"] == ["replay"]
    assert "depends_on" not in replay, "no model, no Ollama"
    assert replay["ports"] == ["127.0.0.1:${REPLAY_PORT:-8502}:8501"]
    assert "./tests/recordings:/app/tests/recordings:ro" in replay["volumes"]


@pytest.mark.req("LT-5", "MD-3")
def test_graphics_card_works_on_two_requests_at_once() -> None:
    """Measured: questions wait for the only slot. The processor gets no second one."""
    processor = compose("docker-compose.yml")["services"]["ollama"]["environment"]
    card = compose("docker-compose.gpu.yml")["services"]["ollama"]["environment"]
    assert processor["OLLAMA_NUM_PARALLEL"] == "1"
    assert card == {"OLLAMA_NUM_PARALLEL": "${OLLAMA_NUM_PARALLEL:-2}"}, "1 repeats the first test"


@pytest.mark.req("PK-4", "PK-6")
def test_download_that_breaks_off_goes_on_by_itself() -> None:
    """Nothing can be asked before the models are there, so a lost connection must not end it."""
    assert compose("docker-compose.yml")["services"]["models"]["restart"] == "on-failure"


@pytest.mark.req("PK-6")
def test_app_can_read_its_files_whatever_modes_the_clone_has() -> None:
    """With a strict umask a clone is readable for its owner only, and COPY keeps that."""
    text = (ROOT / "Dockerfile").read_text("utf-8")
    for start in ("FROM base AS reader", "FROM base AS app"):
        stage = text.split(start)[1].split("\nFROM ")[0]
        copied = [line for line in stage.splitlines() if re.match(r"COPY (?!--from)", line)]
        assert copied
        assert all(line.startswith("COPY --chown=analyst ") for line in copied)
