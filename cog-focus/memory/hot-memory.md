# Hot Memory
<!-- Rewrite freely. Keep under 50 lines. What matters right now for the goal. -->

## Where we are
- Pipeline runs end-to-end **locally**, multi-post: Notion database → markdown + assets → Pelican HTML on `localhost:8000`. 5 posts in the test set; index page lists all.
- Five milestones complete (SSG pick, image handling, theme/styling, multi-post rendering, drafts vs published) plus three ad-hoc polish features (image gallery + lightbox; numbered headings + side TOC; per-post cover images on list page).
- Drafts in Notion (`Status != "Published"`) are now filtered server-side at query time — they don't produce .md files or download images.
- **Active milestone:** Pick deployment target + first deploy. Stack locked: GitHub Pages (project site at `sapristi.github.io/blog/`) · local build → `ghp-import` to `gh-pages` branch · default github.io subdomain · no CI. Spec: `docs/superpowers/specs/2026-05-10-deployment-design.md`.

## What works end-to-end
1. `cd notion-bridge && npm run fetch` → wipes stale `*.md`, queries `NOTION_DATABASE_ID`, writes one `<slug>.md` per row + downloads images to `site/content/images/<slug>/`.
2. `cd site && rm -rf output && uv run pelican content -o output -s pelicanconf.py` → builds with custom theme + gallery plugin.
3. `uv run pelican --listen --port 8000 -o output` → serves it.

## Repo state (22 commits on `main`)
- Bridge: `notion-bridge/fetch.mjs` (~210 lines) — `queryDatabase()` paginated query, filters server-side on `Status == "Published"` (Notion `status` property type) → loop `fetchPage()`. Per-row: extracts title/date/optional `Slug` rich-text, downloads Notion file images to `site/content/images/<slug>/<block-id>.<ext>` (idempotent), rewrites markdown to `{static}/...`. Wipes `*.md` at run start. Duplicate slugs across rows abort with both page ids named.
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
1. **One-command publish wrapper** — fetch → build → deploy in one command. (Trivially close once deploy lands.)

## Untriaged
- Non-image media handling (video/file/pdf — same S3-expiry concern).
- Orphan-image cleanup on slug changes.
- Bridge error handling noisy on auth/share failures.
- Live slug-collision verification (deferred from multi-post milestone).
- Reorder bridge to `query → wipe → write` so a failed query doesn't leave `site/content/` empty (caught during drafts milestone — wipe ran before the property-missing API error).
