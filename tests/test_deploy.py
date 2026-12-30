"""The deployment files."""
import json
from pathlib import Path

ROOT = Path(__file__).parents[1]


def instructions(name):
    lines = (ROOT / name).read_text().splitlines()
    return [line for line in lines if line.strip() and not line.startswith("#")]


def test_vercel_image_only_adds_the_proxy_setting():
    vercel = instructions("Dockerfile.vercel")
    vercel.remove('ENV FORWARDED_ALLOW_IPS="*"')
    assert vercel == instructions("Dockerfile")


def test_secrets_are_not_uploaded():
    assert ".env" in (ROOT / ".vercelignore").read_text().splitlines()
    assert (ROOT / ".dockerignore").read_text().splitlines()[1] == "*"
    assert json.loads((ROOT / "vercel.json").read_text())["regions"] == ["sin1"]
