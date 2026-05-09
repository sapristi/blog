# Hot Memory
<!-- Rewrite freely. Keep under 50 lines. What matters right now for the goal. -->

## Where we are
- Active milestone: Theme/styling. Custom theme written; awaiting user visual review.
- Pelican dev server still running on http://localhost:8000.

## What works end-to-end
1. `cd notion-bridge && npm run fetch` → Markdown + downloaded images in `site/content/`.
2. `cd site && rm -rf output && ../.venv/bin/pelican content -o output -s pelicanconf.py` → builds with custom theme.
3. `pelican --listen --port 8000 -o output` → serves it.

## Custom theme layout
- `site/theme/templates/{base,index,article,archives,page}.html` — all extend `base.html`.
- `site/theme/static/css/main.css` — single CSS file with light+dark via prefers-color-scheme.
- Design choices: system fonts, 38rem reading width, rust accent, no JS, no external fonts.
- pelicanconf.py: `THEME = "theme"` (relative to `site/`).

## Awaiting from user
- Visual review of index, article (23 images), archives, light+dark, narrow viewport.
- Any tweaks they want (accent color, spacing, sizes — easy to change in `main.css`).

## Top of Upcoming
1. Multi-post rendering (Notion database → many pages, index)
2. Drafts vs published handling
3. Pick deployment target + first deploy
4. One-command publish wrapper

## Untriaged
- Non-image media handling (video/file/pdf — same S3-expiry concern).
- Orphan-image cleanup on slug changes.
- Bridge error handling noisy on auth/share failures.
