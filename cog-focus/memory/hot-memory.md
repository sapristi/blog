# Hot Memory
<!-- Rewrite freely. Keep under 50 lines. What matters right now for the goal. -->

## Where we are
- Three milestones complete: SSG pick (Pelican), image handling, theme/styling.
- No Active Milestone — user picks next from Upcoming.
- Pelican dev server still running on http://localhost:8000.

## What works end-to-end
1. `cd notion-bridge && npm run fetch` → markdown + downloaded images in `site/content/`.
2. `cd site && rm -rf output && ../.venv/bin/pelican content -o output -s pelicanconf.py` → builds with custom theme.
3. `pelican --listen --port 8000 -o output` → serves it.

## Repo state
- Two real commits on `main`:
  - `1484630` Add Notion-to-Pelican pipeline with custom theme
  - `e31823c` Widen reading column and add light typographic decorations
- `site/content/` is gitignored — Notion stays the editorial source.
- `.env` (gitignored) holds `NOTION_TOKEN` + `NOTION_PAGE_ID`.

## Theme summary
- `site/theme/templates/{base,index,article,archives,page}.html`
- `site/theme/static/css/main.css` — 48rem column, Charter-led system serif, fleuron ornaments, drop cap, light+dark via prefers-color-scheme. No runtime font/CSS deps.
- Numbered headings (CSS counters on `.post-body`, h1→"1.", h2→"1.1") and right-side TOC (≥1180px, fixed) with scroll-spy via `toc.js`. Markdown `toc` extension provides heading IDs.

## Top of Upcoming
1. Multi-post rendering (Notion database → many pages, index)
2. Drafts vs published handling
3. Pick deployment target + first deploy
4. One-command publish wrapper

## Untriaged
- Non-image media handling (video/file/pdf — same S3-expiry concern).
- Orphan-image cleanup on slug changes.
- Bridge error handling noisy on auth/share failures.
