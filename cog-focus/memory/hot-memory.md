# Hot Memory
<!-- Rewrite freely. Keep under 50 lines. -->
<!-- Hot-memory = what the next session needs to *act*, not what it needs to *understand*. -->
<!-- 1. Forward-looking only — each section changes what this session does next. -->
<!-- 2. Pointers over duplicates — link to docs/, git, roadmap-completed instead of restating. -->
<!-- 3. Rationale over receipts — keep "why we believe X", drop the SHAs/measurements/narrative that proved it. -->
<!-- 4. Promote when stable — generalizable rules belong in patterns.md, not here. -->

## Where we are
- Pipeline runs end-to-end **live**: Notion database → markdown + assets → Pelican HTML → `https://sapristi.github.io/blog/`. The goal's "I run a command, posts appear on the live site" is met for the manual-trigger shape.
- Seven milestones complete (SSG pick, image handling, theme/styling, multi-post, drafts vs published, first deploy, **bridge hardening**) plus three polish features (image gallery + lightbox; numbered headings + side TOC; per-post cover images on list page).
- **No active milestone.** Remaining work is convenience (one-command publish wrapper) and CI automation (GH Actions on push) — neither is goal-critical.

## What works end-to-end
1. `cd notion-bridge && npm run fetch` → wipes stale `*.md`, queries `NOTION_DATABASE_ID` filtered to `Status=Published`, writes one `<slug>.md` per row + downloads images to `site/content/images/<slug>/`.
2. `uv run build` → builds with `pelicanconf.py` (RELATIVE_URLS=True, no SITEURL) into `site/output/` for `localhost:8000` preview.
3. `uv run serve` → serves `site/output/` at http://localhost:8000/.
4. `uv run deploy` → wipes `site/output/`, rebuilds with `publishconf.py` (absolute SITEURL=`https://sapristi.github.io/blog`, RELATIVE_URLS=False), then `ghp-import -n -p -f -b gh-pages site/output` force-pushes a fresh single-commit snapshot to `gh-pages` on `origin`. GitHub Pages serves from there.

## Repo state (post-deploy)
- Remote: `origin → git@github.com:sapristi/blog.git` (public). `main` and `gh-pages` are the two long-lived branches.
- Bridge: `notion-bridge/fetch.mjs` (~270 lines) — hardened: wraps top-level in `async main()` so wipe runs after a successful query; success-path `cleanupOrphanImages()` removes per-slug dirs no longer in the run; `handleError()` maps Notion API codes (`unauthorized` / `object_not_found` / `validation_error`) to actionable messages; `BRIDGE_DEBUG=1` env opt-in shows raw error+stack.
- Site: custom Pelican theme + gallery plugin + lightbox JS — unchanged by deploy milestone.
- `site/publishconf.py` (new, 8 lines) — inherits from pelicanconf, overrides SITEURL + RELATIVE_URLS. Includes `sys.path.insert(0, str(Path(__file__).parent))` because Pelican 4.12's settings loader does NOT add the config dir to sys.path.
- `tasks.py` — adds `deploy()` (rebuild + ghp-import). Force-push is hard-bound to `-b gh-pages` so it can never target `main`.
- `pyproject.toml` — adds `ghp-import>=2.1.0` + `deploy = "tasks:deploy"` script entry.
- `site/content/` is gitignored — Notion stays the editorial source.

## Theme summary (unchanged)
- `site/theme/templates/{base,index,article,archives,page}.html`
- `site/theme/static/css/main.css` — 48rem column, Charter-led system serif, fleuron ornaments, drop cap, light+dark via prefers-color-scheme. No runtime font/CSS deps.
- Numbered headings, right-side TOC (≥1180px), image galleries + lightbox.

## Top of Upcoming (in goal-utility order)
1. **One-command publish wrapper** — `uv run publish` that runs `fetch && deploy` in one call. Trivial.
2. **GH Actions auto-deploy on push to `main`** — parked from deploy milestone. Adds CI yaml + `NOTION_TOKEN` secret. Only worth it once the manual flow feels noisy.

## Untriaged
- Non-image media handling (video/file/pdf — same S3-expiry concern).
- Live slug-collision verification (deferred from multi-post milestone).
