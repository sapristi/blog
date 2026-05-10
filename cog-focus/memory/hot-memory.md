# Hot Memory
<!-- Rewrite freely. Keep under 50 lines. What matters right now for the goal. -->

## Where we are
- Pipeline runs end-to-end **locally**: Notion → markdown + assets → Pelican HTML on `localhost:8000`.
- Three milestones complete (SSG pick, image handling, theme/styling) plus two ad-hoc polish features shipped (image gallery + lightbox; numbered headings + side TOC).
- **No active milestone.** Last two work sessions were polish outside the roadmap. The goal's "posts appear on the live site" still has no live site — deployment is unstarted.

## What works end-to-end
1. `cd notion-bridge && npm run fetch` → markdown + downloaded images in `site/content/`.
2. `cd site && rm -rf output && ../.venv/bin/pelican content -o output -s pelicanconf.py` → builds with custom theme + gallery plugin.
3. `pelican --listen --port 8000 -o output` → serves it.

## Repo state (16 commits on `main`)
- Bridge: `notion-bridge/fetch.mjs` — pulls Notion `caption` field, downloads images locally to `site/content/images/<slug>/<block-id>.<ext>`, rewrites to `{static}/...`.
- Site: custom Pelican theme + `site/plugins/image_gallery.py` (groups consecutive images into `.gallery-N` blocks via `content_object_init` + BeautifulSoup) + lightbox JS.
- `site/content/` is gitignored — Notion stays the editorial source.
- `.env` (gitignored) holds `NOTION_TOKEN` + `NOTION_PAGE_ID`.
- `requirements.txt` pins pelican + beautifulsoup4.

## Theme summary
- `site/theme/templates/{base,index,article,archives,page}.html`
- `site/theme/static/css/main.css` — 48rem column, Charter-led system serif, fleuron ornaments, drop cap, light+dark via prefers-color-scheme. No runtime font/CSS deps.
- Numbered headings (CSS counters on `.post-body`, h1→"1.", h2→"1.1") and right-side TOC (≥1180px, fixed) with scroll-spy via `toc.js`. Markdown `toc` extension provides heading IDs.
- Image galleries: 1-image → standalone `<figure>`, 2/3/4+ → `gallery-2`/`gallery-3`/`gallery-4` grid, lightbox on click (←/→/Esc, fade-out).

## Top of Upcoming (in goal-utility order)
1. **Multi-post rendering** — Notion database → many pages + index. Goal-critical: blog needs multiple posts.
2. **Drafts vs published handling** — pairs naturally with multi-post.
3. **Pick deployment target + first deploy** — until done, "posts appear on live site" is unmet.
4. **One-command publish wrapper** — fetch → build → deploy.

## Untriaged
- Non-image media handling (video/file/pdf — same S3-expiry concern).
- Orphan-image cleanup on slug changes.
- Bridge error handling noisy on auth/share failures.
