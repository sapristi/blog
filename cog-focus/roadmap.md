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
- [ ] Bridge hardening — tighten failure modes and lifecycle on the Notion → markdown bridge
  - **Subtasks**:
    - [ ] Reorder bridge to `query → wipe → write` so a failed query doesn't leave `site/content/` empty | pri:low | added:2026-05-10
    - [ ] Orphan-image cleanup on slug/page changes (currently grows monotonically) | pri:low | added:2026-05-09
    - [ ] Bridge error handling — auth/share failures dump raw Notion response objects, noisy | pri:low | added:2026-05-09
- [ ] Auto-deploy on push to `main` via GH Actions — needs `NOTION_TOKEN` repo secret + Pelican build. Parked from deploy milestone; only worth it once manual flow feels noisy.

## Untriaged
<!-- Inbox for tasks not yet tied to a milestone, or cross-cutting work that belongs nowhere specific. -->
<!-- Move items into a milestone's Subtasks when the scope becomes clear. -->
- [ ] Non-image media handling (video / file / pdf / embed blocks) — same expiring-S3 issue likely applies | pri:med | added:2026-05-09

## Completed
<!-- Append-only. ≤2 lines per entry. Record what you learned, not what you did. -->
<!-- Format: - YYYY-MM-DD: milestone name — 1-line takeaway -->
<!-- Drop subtask records and implementation details (files, commits, test counts) — those belong in git/observations. -->

- 2026-05-10: Pick deployment target + first deploy — GitHub Pages + `ghp-import` won on longevity; key gotcha: Pelican 4.12's settings loader doesn't add the config dir to `sys.path`, so `publishconf.py` needs an explicit insert before the wildcard import.
- 2026-05-10: Drafts vs published handling — Server-side Notion filter on `Status == "Published"` keeps drafts out of the bridge entirely; the API's filter type must match the property type exactly, and its clean validation error makes a defensive pre-check unnecessary.
- 2026-05-10: Multi-post rendering — Swapped single-page env for `NOTION_DATABASE_ID` and looped the existing per-page logic; keeping the bridge thin let Pelican's stock `index.html`/`archives.html` handle listings with zero theme work.
- 2026-05-09: Theme / styling decisions — Wrote a minimal in-tree custom theme because the Pelican community-theme ecosystem is largely abandoned; for personal SSGs under a longevity bar, rolling your own theme is the lowest-maintenance path since the templating API and CSS don't churn.
- 2026-05-09: Image/asset handling — A custom notion-to-md `image` transformer downloads Notion-hosted images locally and emits `{static}` markdown, eliminating expiring S3 URLs from built HTML with no new deps.
- 2026-05-09: Evaluate notion-to-md + SSG integration — The longevity constraint inverted the SSG choice from Astro back to Pelican (7+y on 4.x), and the Notion→MD→Pelican bridge turned out to be ~80 lines of Node — fewer moving parts than feared.
