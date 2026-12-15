"""Project tasks invoked via `uv run <name>` (see [project.scripts])."""

import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
OUTPUT = SITE / "output"
PORT = "8000"


def fetch():
    """Copy notes tagged for the blog from the Obsidian vault into site/content/."""
    import notes_bridge

    notes_bridge.main()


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


def deploy():
    """Rebuild with publishconf.py (absolute URLs), force-push to gh-pages.

    Force-push targets only the generated gh-pages branch, never main.
    """
    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    _run(
        ["pelican", "content", "-o", str(OUTPUT), "-s", "publishconf.py"],
        cwd=SITE,
    )
    _run(
        ["ghp-import", "-n", "-p", "-f", "-b", "gh-pages", str(OUTPUT)],
        cwd=REPO,
    )


def _run(cmd, cwd):
    try:
        subprocess.run(cmd, cwd=cwd, check=True)
    except subprocess.CalledProcessError as e:
        sys.exit(e.returncode)
