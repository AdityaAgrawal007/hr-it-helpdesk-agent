"""Safety rules for the Docker setup. These only read files, so Docker is not needed."""

import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def services():
    return yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))["services"]


def test_the_mcp_server_is_not_published(services):
    # It has no authentication, so only the other containers may reach it.
    assert "ports" not in services["mcp"]


def test_published_ports_are_local_only(services):
    for name, service in services.items():
        for port in service.get("ports", []):
            assert port.startswith("127.0.0.1:"), name


def test_each_service_gets_only_the_secrets_it_needs(services):
    for name in ("app", "mcp"):
        assert "env_file" not in services[name]
        assert "POSTGRES_PASSWORD" not in services[name]["environment"]
    assert "GOOGLE_API_KEY" not in services["mcp"]["environment"]


@pytest.mark.parametrize("entry", [".env", ".venv", ".chroma", ".git", ".claude", "**/*.pem", "**/*.key"])
def test_left_out_of_the_image(entry):
    ignored = (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
    assert entry in ignored


def test_env_example_lists_every_setting():
    code = [ROOT / "streamlit_app.py"]
    for folder in ("app", "mcp_server", "scripts"):
        code += (ROOT / folder).rglob("*.py")
    read = set()
    for path in code:
        read |= set(re.findall(r'(?:getenv\(|environ\[|environ\.get\()"([A-Z_]+)"', path.read_text(encoding="utf-8")))
    read |= set(re.findall(r"\$\{([A-Z_]+)", (ROOT / "docker-compose.yml").read_text(encoding="utf-8")))

    example = (ROOT / ".env.example").read_text(encoding="utf-8")
    listed = set(re.findall(r"^([A-Z_]+)=", example, re.MULTILINE))
    assert read - listed == set()
