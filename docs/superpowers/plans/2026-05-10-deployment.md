# First Deploy (GitHub Pages) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship the existing Pelican site to `https://sapristi.github.io/blog/` via a new `uv run deploy` command.

**Architecture:** Two long-lived branches in `sapristi/blog`: `main` for source, generated `gh-pages` for the served output (orphan, force-pushed). Deploy is local-only: re-build `site/output/` with absolute URLs (`publishconf.py`), then `ghp-import` snapshots it onto `gh-pages` and pushes. No CI, no secrets in the cloud.

**Tech Stack:** Pelican 4.12, `ghp-import` (PyPI, pure-Python), GitHub Pages, `gh` CLI for one-time repo setup, `uv` task runner.

**Spec:** `docs/superpowers/specs/2026-05-10-deployment-design.md`. Pre-flight: the local pipeline (`uv run fetch && uv run build && uv run serve`) already works.

**Verification model:** This is a small wrapper around two boring tools (Pelican, `ghp-import`). Unit tests on the wrapper don't add signal over end-to-end gates. Each task ends with a concrete grep/curl/`git ls-remote` check from the spec's gate table. Don't skip them.

**Risk notes for the executor:**
- Force-pushing `gh-pages` is **intended and safe** — that branch is a regenerated artifact. Never force-push `main`. The `-b gh-pages` flag on `ghp-import` enforces the target; do not omit it.
- The first `gh repo create` makes a **public** repo on `sapristi`'s GitHub account. This is hard-to-reverse and visible to others. The user has authorized this scope for this milestone — do not widen it (don't push other branches, don't add collaborators, don't change visibility).
- `uv run fetch` requires a working `.env` with `NOTION_TOKEN` + `NOTION_DATABASE_ID`. It's already set up locally — don't recreate it.

---

## File Structure

| Path | Change | Responsibility |
|------|--------|----------------|
| `pyproject.toml` | modify | Add `ghp-import>=2.1.0` dep; add `deploy = "tasks:deploy"` script entry. |
| `site/publishconf.py` | **create** (4 lines) | Override `SITEURL` + `RELATIVE_URLS` for absolute-URL builds; inherit everything else from `pelicanconf.py`. |
| `tasks.py` | modify | Add `deploy()` — rebuilds with publishconf, then runs `ghp-import` against `site/output/`. |
| `cog-focus/roadmap.md` | modify (last task only) | Mark subtasks `[x]`, move milestone to Completed with takeaway. |
| `cog-focus/memory/hot-memory.md` | modify (last task only) | Rewrite "where we are" to reflect live site. |
| `cog-focus/memory/observations.md` | append (last task only) | Record what was learned. |

No tests are added; verification is end-to-end via the spec's gate table.

---

### Task 1: Add `ghp-import` dependency and `deploy` script

**Files:**
- Modify: `pyproject.toml`

- [ ] **Step 1: Edit `pyproject.toml`**

Open the file. The current `[project]` block ends with:

```toml
dependencies = [
    "pelican==4.12.0",
    "beautifulsoup4>=4.12",
    "markdown>=3.5",
]
```

Append `ghp-import>=2.1.0` so it becomes:

```toml
dependencies = [
    "pelican==4.12.0",
    "beautifulsoup4>=4.12",
    "markdown>=3.5",
    "ghp-import>=2.1.0",
]
```

The current `[project.scripts]` block is:

```toml
[project.scripts]
fetch = "tasks:fetch"
build = "tasks:build"
serve = "tasks:serve"
```

Add a `deploy` entry:

```toml
[project.scripts]
fetch = "tasks:fetch"
build = "tasks:build"
serve = "tasks:serve"
deploy = "tasks:deploy"
```

- [ ] **Step 2: Sync the lockfile**

Run from repo root:

```bash
uv sync
```

Expected: completes without errors; `ghp-import` appears in `uv.lock`. Verify with:

```bash
grep -A1 '^name = "ghp-import"' uv.lock | head -2
```

Expected output (version may differ but should be ≥2.1.0):

```
name = "ghp-import"
version = "2.1.0"
```

- [ ] **Step 3: Confirm `ghp-import` is callable**

```bash
uv run ghp-import --help | head -3
```

Expected: shows usage line starting with `usage: ghp-import`.

- [ ] **Step 4: Commit**

```bash
git add pyproject.toml uv.lock
git commit -m "build: add ghp-import dep + deploy script entry"
```

Note: `tasks:deploy` is referenced in `pyproject.toml` but not yet defined in `tasks.py`. The script entry will resolve in the next task — do not run `uv run deploy` yet.

---

### Task 2: Create `site/publishconf.py` and validate absolute-URL build locally

**Files:**
- Create: `site/publishconf.py`

This is the only "test before push" we have: we build with publishconf.py to a throwaway dir and grep the output. If `{static}` tokens survive or absolute URLs are missing, we catch it now — not after a force-push.

- [ ] **Step 1: Create `site/publishconf.py`**

Write exactly this content:

```python
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from pelicanconf import *  # noqa: F401,F403

SITEURL = "https://sapristi.github.io/blog"
RELATIVE_URLS = False
```

The `sys.path.insert` is required — Pelican 4.12 loads settings via `importlib.util.spec_from_file_location` and does not add the config directory to `sys.path`, so a bare `from pelicanconf import *` raises `ModuleNotFoundError`.

- [ ] **Step 2: Ensure `site/content/` is fresh**

If `site/content/` is empty or stale, run:

```bash
uv run fetch
```

Expected: completes; `ls site/content/*.md | wc -l` returns 5 (or however many Published posts exist).

If it returns 0, abort the task and surface to the user — the `.env` may need attention.

- [ ] **Step 3: Build to a throwaway directory with publishconf.py**

```bash
rm -rf /tmp/publish-test
cd site && uv run pelican content -o /tmp/publish-test -s publishconf.py && cd ..
```

Expected: Pelican prints `Done: Processed ...` and exits 0.

- [ ] **Step 4: Verify gate 4 — absolute URLs in output, no `{static}` survivors**

```bash
grep -c 'https://sapristi.github.io/blog/' /tmp/publish-test/index.html
```

Expected: a number ≥ 1.

```bash
grep -rl '{static}' /tmp/publish-test/ || echo NONE
```

Expected: `NONE`. If any file matches, the publishconf is wrong or a plugin emits unresolved tokens — investigate before proceeding.

- [ ] **Step 5: Verify gate 6 — no S3 leakage**

```bash
grep -rl amazonaws /tmp/publish-test/ || echo NONE
```

Expected: `NONE`.

- [ ] **Step 6: Spot-check an article and the gallery**

```bash
ls /tmp/publish-test/*.html | head -3
grep -o 'src="[^"]*"' /tmp/publish-test/$(ls /tmp/publish-test/ | grep -m1 -E '\.html$' | grep -v index | head -1) | head -5
```

Expected: at least one `src="https://sapristi.github.io/blog/images/..."` line (gallery plugin's BeautifulSoup-inserted images picked up `SITEURL`). If image `src` attributes are relative or empty, the gallery plugin is bypassing Pelican's rewriter — fix before proceeding.

- [ ] **Step 7: Cleanup**

```bash
rm -rf /tmp/publish-test
```

- [ ] **Step 8: Commit**

```bash
git add site/publishconf.py
git commit -m "build: add publishconf.py for absolute-URL production builds"
```

---

### Task 3: Add `deploy()` to `tasks.py`

**Files:**
- Modify: `tasks.py`

- [ ] **Step 1: Edit `tasks.py`**

Read the current file. It defines `fetch()`, `build()`, `serve()`, and a `_run()` helper. Add `deploy()` after `serve()` and before `_run()`. The full new function:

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

Do not change `fetch()`, `build()`, `serve()`, or `_run()`. The constants `REPO`, `SITE`, `OUTPUT` are already defined at module top — reuse them.

- [ ] **Step 2: Sanity-check by partially exercising `deploy`**

We can't run the full function yet (no `origin` remote until Task 4). But we can run the build half — it's the same code path as `build()` plus a different `-s` flag. Confirm the function imports cleanly and the build path works:

```bash
uv run python -c "import tasks; print(tasks.deploy.__doc__.splitlines()[0])"
```

Expected: prints `Rebuild with publishconf.py (absolute URLs), force-push to gh-pages.`

```bash
uv run build  # confirm we didn't break the existing dev build
```

Expected: completes; `site/output/index.html` exists.

- [ ] **Step 3: Commit**

```bash
git add tasks.py
git commit -m "feat: add deploy task (publishconf build + ghp-import to gh-pages)"
```

---

### Task 4: Create the GitHub repo and push `main`

**Files:** none (operational task).

**Authorization note:** This makes a **public** repo on the user's GitHub account. The user explicitly authorized this in the brainstorming session. Do not create a different repo name, change visibility, or push other branches.

- [ ] **Step 1: Confirm `gh` is authenticated as `sapristi`**

```bash
gh auth status 2>&1 | grep 'Active account'
```

Expected: `- Active account: true` under `github.com account sapristi`. If not, abort and surface.

- [ ] **Step 2: Confirm there's no existing remote that would conflict**

```bash
git remote -v
```

Expected: empty output (no remote yet). If there's an existing `origin`, abort and surface — don't overwrite.

- [ ] **Step 3: Create the repo and push `main`**

```bash
gh repo create sapristi/blog --public --source=. --remote=origin --push --description "Personal blog — Notion source, Pelican build, GH Pages."
```

Expected: `gh` prints the new repo URL, sets `origin`, and pushes `main`.

- [ ] **Step 4: Verify gate 1 — `main` is on the remote**

```bash
git ls-remote origin main
```

Expected: a sha and `refs/heads/main`. If empty, abort and surface.

- [ ] **Step 5: No commit needed**

Operational changes only (remote added by `git`). Move to Task 5.

---

### Task 5: First deploy (creates `gh-pages` branch)

**Files:** none (operational task).

- [ ] **Step 1: Ensure content is fresh**

```bash
uv run fetch
```

Expected: completes; `ls site/content/*.md` lists ≥1 file.

- [ ] **Step 2: Run the deploy**

```bash
uv run deploy
```

Expected: Pelican prints `Done: Processed ...`; `ghp-import` prints something like `Pushing to origin/gh-pages` and exits 0.

- [ ] **Step 3: Verify gate 2 — `gh-pages` branch on remote**

```bash
git ls-remote origin gh-pages
```

Expected: a sha and `refs/heads/gh-pages`. If empty, the push failed — read `ghp-import` output for the cause (most likely auth or branch protection).

- [ ] **Step 4: Confirm `.nojekyll` was written**

```bash
git fetch origin gh-pages && git show origin/gh-pages:.nojekyll
```

Expected: file exists (empty). Confirms the `-n` flag worked.

- [ ] **Step 5: No commit needed**

The state lives in `gh-pages`; `main` is unchanged.

---

### Task 6: Enable Pages on the `gh-pages` branch

**Files:** none (operational task).

- [ ] **Step 1: Enable Pages via API**

```bash
gh api -X POST /repos/sapristi/blog/pages \
  -f source.branch=gh-pages -f source.path=/
```

Expected: JSON response with `"status": "queued"` or `"building"`, `"source": {"branch": "gh-pages", "path": "/"}`.

If you get `422 Validation Failed`, Pages may already be enabled on a different branch — check with `gh api /repos/sapristi/blog/pages` and if so use `PUT` to update:

```bash
gh api -X PUT /repos/sapristi/blog/pages \
  -f source.branch=gh-pages -f source.path=/
```

- [ ] **Step 2: Confirm Pages config**

```bash
gh api /repos/sapristi/blog/pages | grep -E '"(branch|path|html_url|status)"'
```

Expected: shows `"branch": "gh-pages"`, `"path": "/"`, and `"html_url": "https://sapristi.github.io/blog/"`.

- [ ] **Step 3: No commit needed**

---

### Task 7: Verify gates 3, 5, 7 (live site)

**Files:** none (verification task).

Pages takes ~30–120s to build on first enable. If the early checks 404, wait and retry rather than declaring failure.

- [ ] **Step 1: Wait for first build to finish**

Poll status until it's `built`:

```bash
for i in (seq 1 30); gh api /repos/sapristi/blog/pages/builds/latest --jq '.status' 2>/dev/null; sleep 5; end
```

(Fish shell — `tasks.py` runs in user's shell, which is fish per CLAUDE env.) Stop when output reads `built`. If it stays `building` past 5 minutes or shows `errored`, fetch `gh api /repos/sapristi/blog/pages/builds/latest --jq '.error'` and surface.

- [ ] **Step 2: Verify gate 3 — root page serves**

```bash
curl -sI https://sapristi.github.io/blog/ | head -1
```

Expected: `HTTP/2 200` (or `HTTP/1.1 200 OK` depending on negotiation). If 404, wait another minute and retry once before surfacing.

- [ ] **Step 3: Verify gate 5 — assets load**

```bash
curl -sI https://sapristi.github.io/blog/theme/css/main.css | head -1
```

Expected: `HTTP/2 200`. The path may differ — to find the real CSS URL:

```bash
curl -s https://sapristi.github.io/blog/ | grep -oE 'href="[^"]*\.css"' | head -1
```

Use whatever it returns for the `curl -sI` check. Then do the same for one image:

```bash
curl -s https://sapristi.github.io/blog/ | grep -oE 'src="[^"]*\.(png|jpg|jpeg|webp)"' | head -1
```

`curl -sI` that URL → expect `HTTP/2 200`.

- [ ] **Step 4: Gate 7 — visual smoke test (surface to user)**

This is the one check that needs a human eye. Surface this message to the user:

> Live site is up at https://sapristi.github.io/blog/. Please open it and confirm: (a) drop cap on the first paragraph of an article, (b) fleuron `❦` separators between posts, (c) image galleries renders as a grid with the salon-wall mat, (d) right-side TOC appears at ≥1180px width, (e) clicking an image opens the lightbox.

Wait for the user's confirmation (or list of issues) before marking the milestone complete in Task 8. If the user reports issues, do NOT proceed to Task 8 — surface them.

- [ ] **Step 5: No commit needed**

---

### Task 8: Close out the milestone in cog-focus

**Files:**
- Modify: `cog-focus/roadmap.md`
- Modify: `cog-focus/memory/hot-memory.md`
- Append: `cog-focus/memory/observations.md`

Only run this task after gate 7 (visual smoke) has been confirmed by the user.

- [ ] **Step 1: Tick subtasks and move milestone to Completed in `cog-focus/roadmap.md`**

Find the `## Active Milestone` block — it currently contains the deploy milestone with 8 subtasks. Replace it with:

```markdown
## Active Milestone
<!-- What you're working on now. Rewrite freely when the milestone changes. -->

_No active milestone — pick the next from Upcoming._
```

Then under `## Completed`, insert a new entry immediately under the section heading (above the existing 2026-05-10 drafts-vs-published entry — Completed is reverse-chronological by insertion convention in this repo):

```markdown
- 2026-05-10: **Pick deployment target + first deploy** — Live at https://sapristi.github.io/blog/ via `uv run deploy`. Stack locked on the longevity axis: GitHub Pages (~17y stable) + `ghp-import` (single-purpose, low-churn) + project-site flavor (no repo rename, reversible to custom domain later). Deploy is local-only: `publishconf.py` overrides `SITEURL`+`RELATIVE_URLS`, `tasks.py:deploy()` rebuilds and runs `ghp-import -n -p -f -b gh-pages site/output`. Force-pushing `gh-pages` is intended — it's a regenerated single-commit branch. No CI yet (parked in Untriaged); manual trigger matches the goal. Takeaway: the bulk of the work was *not picking a host* — it was confirming the gallery plugin's BeautifulSoup-inserted `<img>` tags still pick up Pelican's URL rewriting (they do, because the rewrite happens at template render after content_object_init). The "Bridge thin, build layer thick" pattern held: zero bridge changes needed for deploy.
  - **Subtasks (record):**
    - [x] Add `ghp-import` dep + `deploy` script to `pyproject.toml`
    - [x] Create `site/publishconf.py` (inherits + absolute SITEURL, RELATIVE_URLS=False)
    - [x] Add `deploy()` to `tasks.py` (publish-build + `ghp-import -n -p -f -b gh-pages`)
    - [x] Local dry-run: `uv run pelican -s publishconf.py` → gates 4 & 6 pass before any push
    - [x] `gh repo create sapristi/blog --public --source=. --remote=origin --push`
    - [x] First `uv run deploy` → creates gh-pages branch
    - [x] Enable Pages: `gh api -X POST /repos/sapristi/blog/pages -f source.branch=gh-pages -f source.path=/`
    - [x] Verify gates 1–7 (incl. live `curl -sI` + visual smoke)
```

- [ ] **Step 2: Rewrite `cog-focus/memory/hot-memory.md`**

Update "where we are" — the site is now live. Replace the existing "Where we are" bullets with:

```markdown
## Where we are
- Pipeline runs end-to-end **live**: Notion database → markdown + assets → Pelican HTML → `https://sapristi.github.io/blog/`. Single command `uv run deploy` rebuilds with `publishconf.py` (absolute URLs) and force-pushes the output to a `gh-pages` orphan branch via `ghp-import`.
- Six milestones complete (SSG pick, image handling, theme/styling, multi-post, drafts vs published, **first deploy**) plus three polish features (image gallery + lightbox; numbered headings + side TOC; per-post cover images on list page).
- **No active milestone.** Goal is now met for the manual-trigger shape ("I run a command, posts appear on the live site"). Remaining work is convenience and durability.
```

Update the "What works end-to-end" section: add a fourth bullet:

```markdown
4. `uv run deploy` → rebuilds `site/output/` with absolute URLs via `publishconf.py`, then `ghp-import -n -p -f -b gh-pages site/output` snapshots and force-pushes. GitHub Pages serves from `gh-pages`.
```

Update "Top of Upcoming":

```markdown
## Top of Upcoming (in goal-utility order)
1. **One-command publish wrapper** — `uv run publish` doing `fetch && deploy` in one call (trivially close).
2. **GH Actions auto-deploy on push to `main`** — parked from this milestone. Adds CI yaml + `NOTION_TOKEN` secret. Only worth it once manual flow feels too noisy.
```

- [ ] **Step 3: Append observations**

Append to `cog-focus/memory/observations.md`:

```
- 2026-05-10 [milestone-complete, deploy]: First deploy shipped. `uv run deploy` → live at https://sapristi.github.io/blog/. ghp-import flags that matter: `-n` (.nojekyll), `-p` (push), `-f` (force, safe on regenerated branch), `-b gh-pages` (target).
- 2026-05-10 [verified, hot-ref]: Re-confirmed "Pelican's stable extension points" — `STATIC_PATHS` + `{static}` rewrote correctly under `RELATIVE_URLS=False` with no plugin changes. The gallery plugin's BS-inserted `<img>` tags also got rewritten because Pelican's URL filter runs at template render time, after `content_object_init`.
- 2026-05-10 [pattern-candidate, deploy]: "Build the publish artifact to /tmp before pushing it anywhere" caught zero bugs this time but is the kind of cheap pre-flight that pays for itself the first time a plugin emits an unresolved token. Worth promoting if seen again.
```

- [ ] **Step 4: Commit via subagent (autocommit)**

This is a memory/roadmap closeout, not the code change — the touched files are all `cog-focus/`. Dispatch the standard autocommit subagent (see project autocommit policy in the session-start reminder) with the file list `cog-focus/roadmap.md, cog-focus/memory/hot-memory.md, cog-focus/memory/observations.md` and rationale: "Close out the deploy milestone — site is live; roadmap, hot-memory, observations updated."

Expected return: `committed <sha>: <msg>`.

---

## Self-review log

- **Spec coverage:** every spec section maps to a task — `publishconf.py` (T2), `pyproject.toml` (T1), `tasks.py` (T3), one-time setup (T4–T6), gates 1–7 (T2 locally for 4 & 6; T4 for 1; T5 for 2; T7 for 3, 5, 7), milestone closeout (T8).
- **Placeholder scan:** no `TBD`/`TODO`/"handle edge cases"/"similar to Task N". All commands are spelled out. Two branches in T6 (POST 422 → PUT) are explicit, not hand-waved.
- **Type consistency:** function name `deploy` is the same everywhere (`pyproject.toml`, `tasks.py`, `uv run deploy`); branch name `gh-pages` consistent across `ghp-import`, `git ls-remote`, `gh api`.
- **Out-of-scope guard:** Plan does not touch bridge, theme, plugins, or the existing build/fetch tasks beyond importing the same constants.
