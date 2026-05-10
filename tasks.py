"""Project tasks invoked via `uv run <name>` (see [project.scripts])."""

import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
BRIDGE = REPO / "notion-bridge"
OUTPUT = SITE / "output"
PORT = "8000"


def fetch():
    _run(["npm", "run", "fetch"], cwd=BRIDGE)


def build():
    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    _run(
        ["pelican", "content", "-o", str(OUTPUT), "-s", "pelicanconf.py"],
        cwd=SITE,
    )


def serve():
    _run(
        ["pelican", "--listen", "--port", PORT, "-o", str(OUTPUT)],
        cwd=SITE,
    )


def _run(cmd, cwd):
    try:
        subprocess.run(cmd, cwd=cwd, check=True)
    except subprocess.CalledProcessError as e:
        sys.exit(e.returncode)
