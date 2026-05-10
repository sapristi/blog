# Patterns
<!-- Edit in place. Distilled rules from experience. Keep under 50 lines. -->
<!-- What works, what doesn't, how to approach things. -->

## Longevity-first stack picks
When the goal includes "still working in N years", churn is the disqualifying axis, not feature polish. Decision rule:
1. Pull release history (major-version cadence) before recommending. Vibes lie; tags don't.
2. If a candidate ships breaking majors annually (e.g. Astro 1→7 in 3y), drop it regardless of how nice the DX feels.
3. If the community ecosystem around a tool is dead (Pelican themes ≤ 2022), writing your own minimal version is often the lowest-maintenance path — the abandoned plugin you depend on is worse than the 200 lines you control.
4. Pin the one churn-prone piece you can't avoid (notion-to-md v3.1.x) and keep it small enough to replace.

## Bridge thin, build layer thick
The Notion → Pelican pipeline has two halves. Resist putting layout/presentation in the bridge.
- **`notion-bridge/fetch.mjs`** — fetch + normalize + download assets. Custom transformers only for things that need Notion API context (image S3 URLs, caption extraction). No HTML, no grouping, no theme assumptions.
- **`site/`** — all rendering, grouping, theming. Pelican plugins (`content_object_init` + BeautifulSoup) handle anything that spans block boundaries; CSS handles spacing/typography; templates handle page shell.
Reason: keeps each piece replaceable. The bridge stays ~80 lines and could be swapped for any Notion exporter; the Pelican side stays portable across markdown sources.

## Pelican's stable extension points
These are the hooks that haven't moved in years — prefer them over new abstractions:
- `STATIC_PATHS = ['images']` + `{static}/...` token — for shipping per-article assets.
- `MARKDOWN['extensions']` (e.g. `markdown.extensions.toc`) — adds heading IDs, TOC trees, etc. without touching templates.
- Plugins on `content_object_init` with BeautifulSoup over `article._content` — the right hook for HTML-level transforms (gallery grouping, link rewriting, anything that needs to see adjacent blocks).
- Jinja2 templates with the `article` / `articles_page` context vars — API has been stable for 10+ years; "write your own theme" is genuinely low-maintenance because there's no churn to track.

## Ship discipline
- Spec → plan → subagent-driven execution is overkill for one-line edits but the right shape for any feature with multiple files / multiple concerns. Reviewer checkpoints between tasks catch latent bugs (e.g. keydown listener accumulation, missed transition timing) that a single linear pass would miss.
- Write observations during the work, not after. Reflect found shipped features (image gallery, TOC) absent from observations and stale claims in hot-memory; the cost of a one-line append mid-session is negligible compared to retroactive archaeology.
