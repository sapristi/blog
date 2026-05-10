# Hot Memory
<!-- Rewrite freely. Keep under 50 lines. What matters right now for the goal. -->

## Where we are
- Pipeline runs end-to-end **locally**, multi-post: Notion database → markdown + assets → Pelican HTML on `localhost:8000`. 5 posts in the test set; index page lists all.
- Four milestones complete (SSG pick, image handling, theme/styling, multi-post rendering) plus three ad-hoc polish features (image gallery + lightbox; numbered headings + side TOC; per-post cover images on list page).
- **No active milestone.** The goal's "posts appear on the live site" still has no live site — deployment is unstarted.

## What works end-to-end
1. `cd notion-bridge && npm run fetch` → wipes stale `*.md`, queries `NOTION_DATABASE_ID`, writes one `<slug>.md` per row + downloads images to `site/content/images/<slug>/`.
2. `cd site && rm -rf output && uv run pelican content -o output -s pelicanconf.py` → builds with custom theme + gallery plugin.
3. `uv run pelican --listen --port 8000 -o output` → serves it.

## Repo state (22 commits on `main`)
- Bridge: `notion-bridge/fetch.mjs` (~210 lines) — `queryDatabase()` paginated query → loop `fetchPage()`. Per-row: extracts title/date/optional `Slug` rich-text, downloads Notion file images to `site/content/images/<slug>/<block-id>.<ext>` (idempotent), rewrites markdown to `{static}/...`. Wipes `*.md` at run start. Duplicate slugs across rows abort with both page ids named.
- Site: custom Pelican theme + `site/plugins/image_gallery.py` (groups consecutive images into `.gallery-N` blocks via `content_object_init` + BeautifulSoup) + lightbox JS.
- `site/content/` is gitignored — Notion stays the editorial source.
- `.env` (gitignored) holds `NOTION_TOKEN` + `NOTION_DATABASE_ID`.
- `pyproject.toml` + `uv.lock` pin pelican, beautifulsoup4, and markdown (managed by uv).

## Theme summary
- `site/theme/templates/{base,index,article,archives,page}.html`
- `site/theme/static/css/main.css` — 48rem column, Charter-led system serif, fleuron ornaments, drop cap, light+dark via prefers-color-scheme. No runtime font/CSS deps.
- Numbered headings (CSS counters on `.post-body`, h1→"1.", h2→"1.1") and right-side TOC (≥1180px, fixed) with scroll-spy via `toc.js`. Markdown `toc` extension provides heading IDs.
- Image galleries: 1-image → standalone `<figure>`, 2/3/4+ → `gallery-2`/`gallery-3`/`gallery-4` grid, lightbox on click (←/→/Esc, fade-out).

## Top of Upcoming (in goal-utility order)
1. **Drafts vs published handling** — add a Status property + filter on the Notion query. Smallest next step now that the database loop exists.
2. **Pick deployment target + first deploy** — until done, "posts appear on live site" is unmet.
3. **One-command publish wrapper** — fetch → build → deploy.

## Untriaged
- Non-image media handling (video/file/pdf — same S3-expiry concern).
- Orphan-image cleanup on slug changes.
- Bridge error handling noisy on auth/share failures.
- Live slug-collision verification (deferred from multi-post milestone).
