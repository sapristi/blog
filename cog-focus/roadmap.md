# Roadmap

## Goal
<!-- LOCKED: edit only on deliberate pivot. Ask the user before changing this section. -->

**What:** Automate building and deploying static pages for a personal blog, with Notion as the content source.

**Why:** Get the blog actually working and shipping — remove the pipeline as something I have to think about.

**Success Looks Like:**
- Manual trigger is fine for now — I run a command, posts appear on the live site without me thinking about how. Fully hands-off automation may come later.
- Shape: personal tool (single-user, not a product for others).

**Constraints:**
- Keep it simple — minimal moving parts, prefer boring/off-the-shelf over custom.
- Longevity — pick tools that will keep working over the next several years without forced major rewrites. Prefer mature, low-churn projects over fast-evolving ones.

---

The path from here to the goal. Non-linear — milestones get revised, reordered, and added as you learn.

Tasks live under the milestone they serve. If a task isn't yet scoped (or is cross-cutting), put it under **Untriaged** and let `/housekeeping` help sort it later.

Subtask format (shared everywhere):
`- [ ] task | pri:high/med/low | added:YYYY-MM-DD`

## Active Milestone
<!-- What you're working on now. Rewrite freely when the milestone changes. -->

_No active milestone — pick the next from Upcoming._

## Upcoming
<!-- Ordered best-guess of what comes next. Will change as you learn. -->
- [ ] One-command publish script — wrap fetch → build → deploy into a single manual command

## Untriaged
<!-- Inbox for tasks not yet tied to a milestone, or cross-cutting work that belongs nowhere specific. -->
<!-- Move items into a milestone's Subtasks when the scope becomes clear. -->
- [ ] Non-image media handling (video / file / pdf / embed blocks) — same expiring-S3 issue likely applies | pri:med | added:2026-05-09
- [ ] Orphan-image cleanup on slug/page changes (currently grows monotonically) | pri:low | added:2026-05-09
- [ ] Bridge error handling — auth/share failures dump raw Notion response objects, noisy | pri:low | added:2026-05-09
- [ ] Reorder bridge to `query → wipe → write` so a failed query doesn't leave `site/content/` empty | pri:low | added:2026-05-10
- [ ] Auto-deploy on push to `main` via GH Actions (needs `NOTION_TOKEN` repo secret + Pelican build) — parked from deploy milestone, manual is fine for now | pri:med | added:2026-05-10

## Completed
<!-- Append-only. Record what you learned, not just what you did. -->
<!-- Format: - YYYY-MM-DD: milestone name — key takeaway or outcome -->
<!-- Completed milestones keep their Subtasks block inline as a record of what was done. -->

- 2026-05-10: **Pick deployment target + first deploy** — Live at https://sapristi.github.io/blog/ via `uv run deploy`. Stack locked on the longevity axis: GitHub Pages (~17y stable) + `ghp-import` (single-purpose, low-churn) + project-site flavor (no repo rename, reversible to custom domain later). Deploy is local-only: `site/publishconf.py` overrides `SITEURL`+`RELATIVE_URLS`, `tasks.py:deploy()` rebuilds and runs `ghp-import -n -p -f -b gh-pages site/output`. Force-pushing `gh-pages` is intended — it's a regenerated single-commit branch. No CI yet (parked in Untriaged); manual trigger matches the goal. **Three surprises worth remembering:** (1) Pelican 4.12's settings loader (`importlib.util.spec_from_file_location`) does NOT add the config dir to `sys.path`, so the canonical 4-line `publishconf.py` fails with `ModuleNotFoundError`; needed `sys.path.insert(0, str(Path(__file__).parent))` before the wildcard import. (2) GitHub auto-enables Pages when a `gh-pages` branch first appears via push — the `gh api POST /repos/.../pages` step from the plan returned 409 because the config was already correct. (3) The "Bridge thin, build layer thick" pattern held perfectly: zero bridge changes, zero theme changes; the gallery plugin's BS-inserted `<img>` tags picked up absolute URLs through Pelican's normal template-render rewriting. Live gates verified: root 200, CSS 200, image 200, zero `amazonaws` survivors, drop-cap/fleuron/gallery/toc markers present in served article HTML.
  - **Subtasks (record):**
    - [x] Add `ghp-import` dep + `deploy` script to `pyproject.toml` (1c8044d)
    - [x] Create `site/publishconf.py` with `sys.path` fix for Pelican 4.12 (4e0a7b2)
    - [x] Add `deploy()` to `tasks.py` (publish-build + `ghp-import -n -p -f -b gh-pages`) (7041b49)
    - [x] Local dry-run: pre-flight build to /tmp + grep gates 4 & 6 (during T2)
    - [x] `gh repo create sapristi/blog --public --source=. --remote=origin --push`
    - [x] First `uv run deploy` → created gh-pages at 3ca3b840
    - [x] Pages config auto-applied by GitHub on first gh-pages push (no manual API call needed)
    - [x] Verify live gates: root 200, CSS 200, image 200, zero amazonaws, theme markers present in article HTML
- 2026-05-10: **Drafts vs published handling** — Added a server-side filter to the Notion database query: `{ property: "Status", status: { equals: "Published" } }`. Drafts never reach the bridge, so no image download or markdown write happens for them. ~2-line change inside `queryDatabase()`. Required Notion-side change: a property named exactly `Status` of type **Status** (not Select — the filter shape must match the property type, and the API rejects mismatches with a clear `validation_error`). Verified end-to-end: 5/5 Published → 5 .md files; flipped 2 to non-Published → 3 .md files (drafts correctly skipped); flipped back → 5 again. Documented the Notion DB shape in `CLAUDE.md`. Takeaway: the Notion API's filter type must match the property's type exactly, and the failure mode (clean validation error) means we don't need a defensive pre-check — surface it and let the user fix the DB.
  - **Subtasks (record):**
    - [x] Add Notion query filter for `Status == "Published"` in `notion-bridge/fetch.mjs`
    - [x] Document the required Notion-side `Status` property in `CLAUDE.md`
    - [x] User: add `Status` property (type Status, "Published" option) to Notion DB and mark all 5 existing pages "Published"
    - [x] Verify: 5 Published → 5 fetched; 3 Published / 2 Draft → 3 fetched
- 2026-05-10: **Multi-post rendering** — Replaced single `NOTION_PAGE_ID` with `NOTION_DATABASE_ID`; bridge now queries the database (paginated) and loops the existing per-page logic via an extracted `fetchPage()` helper. Wipes `*.md` at run start so Notion-side deletes/archives propagate; images dir untouched (orphan cleanup remains untriaged). Slug priority: explicit `Slug` rich-text property → slugified title → page id; duplicate slugs abort with both offenders named. Pelican's existing `index.html` / `archives.html` rendered the listing pages with zero theme work — paid off the "Pelican's stable extension points" pattern. Verified end-to-end: 5 posts × 67 images, deletion propagation simulated by stale-`.md` injection, slug-collision path reviewed by inspection (live test deferred — needs Notion-side dup). Takeaway: keeping the bridge thin (per the "Bridge thin, build layer thick" pattern) made this a ~50-line diff sitting cleanly on top of the per-page primitive.
  - **Subtasks (record):**
    - [x] Extract `fetchPage()` helper + read optional `Slug` property (pure refactor)
    - [x] Add `queryDatabase()` paginated query, switch env to `NOTION_DATABASE_ID`, loop with duplicate-slug guard
    - [x] Add `wipeMarkdown()` so Notion-side deletes propagate (images dir untouched)
    - [x] Notion migration: convert page → database with 5 rows, swap env var
    - [x] Verify spec gates 1–4 live; gate 5 (slug collision) reviewed by code inspection
- 2026-05-09: **Theme / styling decisions** — Wrote a minimal in-tree custom theme (~6 files): base/index/article/archives/page templates + main.css. Pelican community-theme ecosystem is mostly abandoned (Elegant 2022, clean-blog 2020, Pneumatic gone); Flex is the only widely-used theme with recent commits but carries 1-maintainer risk. Custom won on longevity. Look-and-feel: 48rem reading column, Charter-led system-serif stack, light+dark via prefers-color-scheme, fleuron (❦) ornaments, drop cap on first paragraph, small-caps site title. Zero runtime font/CSS deps. Takeaway: for personal SSGs with a longevity bar, "write your own theme" is genuinely the lowest-maintenance path because the templating API and CSS itself don't churn.
  - **Subtasks (record):**
    - [x] Survey maintained Pelican themes → most dead; Flex viable but heavy
    - [x] Decide community vs custom → custom
    - [x] Apply theme; verify routes/markup/CSS structurally
    - [x] User visual review + iterate (font swap to Charter, typographic decorations)
- 2026-05-09: **Image/asset handling** — Objective hit: built HTML contains zero S3 URLs. Custom `image` transformer in `fetch.mjs` downloads Notion-hosted images to `site/content/images/<slug>/<block-id>.<ext>` (idempotent: skips if file exists). Pelican `STATIC_PATHS=['images']` + `{static}` token in markdown copies them to `output/`. 23/23 images on the test page served locally. External image URLs left untouched. Takeaway: notion-to-md's `setCustomTransformer` is the right hook for asset rewriting — keeps the bridge ~30 lines longer, no new deps.
  - **Subtasks (record):**
    - [x] Add `STATIC_PATHS = ['images']` to `pelicanconf.py`
    - [x] Wire image transformer in `fetch.mjs`: download + write `{static}` markdown
    - [x] Verify end-to-end: 23 images downloaded, rebuilt, dev server serves them (HTTP 200, real bytes)
    - [x] Confirm durability: `grep amazonaws output/` returns zero — no expiring URLs in served HTML
- 2026-05-09: **Evaluate notion-to-md + SSG integration** — Goal hit: one Notion page rendered to HTML via Pelican end-to-end. Takeaways: (1) longevity constraint inverted the SSG choice from Astro (high churn) back to Pelican (7+y on 4.x); (2) the Notion→MD→Pelican bridge is ~80 lines of Node and a minimal `pelicanconf.py` — fewer moving parts than feared; (3) deferred: image URLs use expiring S3 links, must be downloaded locally before this is usable past 1h.
  - **Subtasks (record):**
    - [x] Skim notion-to-md README + a couple of usage examples
    - [x] Shortlist 1–2 Python SSGs → Pelican (primary), Nikola (backup)
    - [x] Pelican smoke build (one fake article → HTML)
    - [x] Paper-evaluate Node SSGs (Eleventy, Astro) vs Pelican → with longevity bar, Pelican wins
    - [x] Pick winning SSG → Pelican
    - [x] Install npm so the Node bridge can run
    - [x] Set up Notion integration + grab a token, pick one test page, fill `.env`
    - [x] Run `npm install` in `notion-bridge/`, then `npm run fetch`
    - [x] Run Pelican on the produced markdown and view the HTML
