# First deploy — GitHub Pages, manual `uv run deploy`

**Date:** 2026-05-10
**Milestone:** Pick deployment target + first deploy
**Status:** Approved (spec review waived by user)

## Goal alignment

The goal says: "I run a command, posts appear on the live site without me thinking about how." Today the pipeline runs end-to-end **locally**; nothing is on the public internet. This milestone closes that gap with the smallest, longest-lived deployment shape we can find. Automation (CI-on-push) is explicitly deferred — manual trigger is fine per the goal.

## Decisions (locked, asked-and-answered)

| Axis | Decision | Why |
|------|----------|-----|
| Host | **GitHub Pages** | ~17y of stability, free, zero-vendor-risk. |
| Trigger | **Local build → `ghp-import` push to `gh-pages` branch** | Single command, no CI yaml/secrets to maintain, "boring" by design. |
| Domain | **Default `github.io` subdomain** | No DNS scope-creep; reversible later. |
| Flavor | **Project site at `https://sapristi.github.io/blog/`** | No repo rename; preserves the user-site slot. |
| Automation | **Deferred** | Tracked in Untriaged as a future task (GH Actions on push). |

## Architecture

Two long-lived branches in `sapristi/blog`:

- `main` — source of truth: bridge code, Pelican theme/plugins/config, this spec, `cog-focus/`. `site/content/` stays gitignored (Notion is editorial).
- `gh-pages` — generated artifact, orphan branch, single commit per deploy (force-pushed). GitHub Pages serves it.

Three manual commands (the third is new):

```
uv run fetch    # Notion → site/content/                       (unchanged)
uv run build    # pelicanconf.py → site/output/   local preview (unchanged)
uv run deploy   # publishconf.py → site/output/ → gh-pages push (new)
```

`uv run deploy` rebuilds `site/output/` with absolute URLs (via a new `publishconf.py`), then runs `ghp-import -n -p -f -b gh-pages site/output` to snapshot and force-push.

## Files & changes

### New file: `site/publishconf.py`

```python
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from pelicanconf import *  # noqa: F401,F403

SITEURL = "https://sapristi.github.io/blog"
RELATIVE_URLS = False
```

Inherits everything; overrides only the two settings that change between local preview and live. Pelican rewrites `{static}/...` tokens to absolute URLs automatically.

The `sys.path.insert` is required: Pelican 4.12's settings loader (`pelican.settings.load_source`) uses `importlib.util.spec_from_file_location`, which does **not** add the config file's directory to `sys.path`. A bare `from pelicanconf import *` raises `ModuleNotFoundError`. The two extra lines make `pelicanconf` importable as a sibling module.

### Modified: `pyproject.toml`

- Add `ghp-import>=2.1.0` to `[project] dependencies`. ~50 KB pure-Python, single-purpose, low-churn — fits the longevity rule.
- Add `deploy = "tasks:deploy"` to `[project.scripts]`.

### Modified: `tasks.py`

Add a `deploy()` function:

```python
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
```

`ghp-import` flags: `-n` writes `.nojekyll` (disables Jekyll on the served branch — keeps any `_`-prefixed paths working), `-p` push after commit, `-f` force-push, `-b gh-pages` target branch. `ghp-import` creates a fresh single-commit branch each push, so the branch never grows historically.

### Unchanged

`pelicanconf.py`, `notion-bridge/fetch.mjs`, the theme, plugins, `site/content/` gitignore.

### One-time setup (user actions, scriptable)

1. **Create the GitHub repo and push `main`:**
   ```bash
   gh repo create sapristi/blog --public --source=. --remote=origin --push
   ```
   The `gh` CLI is already authenticated as `sapristi`.

2. **First deploy** (creates the `gh-pages` branch):
   ```bash
   uv run fetch && uv run deploy
   ```

3. **Enable Pages on the `gh-pages` branch** via API (no UI click needed):
   ```bash
   gh api -X POST /repos/sapristi/blog/pages \
     -f source.branch=gh-pages -f source.path=/
   ```

Ordering matters: the `gh-pages` branch must exist before Pages can target it.

## Verification gates

Each is pass/fail. All must pass to call the milestone done.

| # | Check | Command / observation |
|---|-------|-----------------------|
| 1 | Remote exists, `main` pushed | `git ls-remote origin main` returns a sha |
| 2 | `uv run deploy` exits clean | exit 0; `git ls-remote origin gh-pages` returns a sha |
| 3 | Pages serves the site | `curl -sI https://sapristi.github.io/blog/` → `HTTP/2 200` (allow 1–2 min for first build) |
| 4 | Absolute URLs in output | `grep -r '{static}' site/output/` returns zero; `grep -c 'https://sapristi.github.io/blog/' site/output/index.html` ≥ 1 |
| 5 | Assets load | `curl -sI` on one image and one CSS URL → both 200 |
| 6 | No S3 leakage regression | `grep -r amazonaws site/output/` returns zero |
| 7 | Visual smoke test | Open live URL: drop cap, fleuron separators, image gallery, side TOC all render |

## Risks & mitigations

- **Gallery plugin and absolute URLs.** `site/plugins/image_gallery.py` inserts HTML via BeautifulSoup. Pelican's URL rewriting happens at template render time, so the plugin's `src` attributes should pick up `SITEURL` like any other content. *Mitigation:* run `pelican -s publishconf.py` locally first and grep output (gate #4) before pushing.
- **Force-push on `gh-pages`.** Acceptable: the branch is a regenerated artifact with no curated history. Force-push **never** targets `main`; this is encoded by the `-b gh-pages` flag, not a separate check.
- **Repo size.** `ghp-import` overwrites the branch with a single commit per deploy, so the branch doesn't accumulate. 98 MB / 91 files snapshot is well under GH's 1 GB soft limit.
- **First-deploy ordering.** Pages settings can only target `gh-pages` after it exists. Setup steps are ordered accordingly: deploy first, then enable Pages.

## Out of scope (deferred)

Tracked in Untriaged or as later milestones, not blocking this one:

- GitHub Actions automation on push to `main` (with `NOTION_TOKEN` as a secret).
- Custom domain + DNS.
- `sitemap.xml`, `robots.txt`, RSS/Atom URL polish.
- Cleanup of `site/output/` orphan images across deploys (the existing orphan-image untriaged item also applies here).

## Definition of done

All seven verification gates pass; roadmap entry moved to Completed with a takeaway; GH Actions follow-up added to Untriaged.
