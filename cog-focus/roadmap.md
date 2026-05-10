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

**Multi-post rendering** — render a small set of Notion pages with an index/listing page (probably from a Notion database, not a single page id).

Why this next: the goal is "posts (plural) appear on the live site"; right now the bridge only handles a single `NOTION_PAGE_ID`. Without this, drafts handling, deployment, and the publish wrapper all sit on top of a single-post pipeline. Pairs naturally with the drafts milestone (database queries are the same shape).

### Subtasks
<!-- Filled in after brainstorming. -->

## Upcoming
<!-- Ordered best-guess of what comes next. Will change as you learn. -->
- [ ] Drafts vs published handling — distinguish draft and published posts in Notion, only publish the latter
- [ ] Theme / styling decisions — pick or adapt a theme; default `notmyidea` is dated
- [ ] Pick deployment target + first deploy — choose host (GitHub Pages / Netlify / Cloudflare Pages / self-host) and get the site live
- [ ] One-command publish script — wrap fetch → build → deploy into a single manual command

## Untriaged
<!-- Inbox for tasks not yet tied to a milestone, or cross-cutting work that belongs nowhere specific. -->
<!-- Move items into a milestone's Subtasks when the scope becomes clear. -->
- [ ] Non-image media handling (video / file / pdf / embed blocks) — same expiring-S3 issue likely applies | pri:med | added:2026-05-09
- [ ] Orphan-image cleanup on slug/page changes (currently grows monotonically) | pri:low | added:2026-05-09
- [ ] Bridge error handling — auth/share failures dump raw Notion response objects, noisy | pri:low | added:2026-05-09

## Completed
<!-- Append-only. Record what you learned, not just what you did. -->
<!-- Format: - YYYY-MM-DD: milestone name — key takeaway or outcome -->
<!-- Completed milestones keep their Subtasks block inline as a record of what was done. -->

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
