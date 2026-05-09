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

---

The path from here to the goal. Non-linear — milestones get revised, reordered, and added as you learn.

Tasks live under the milestone they serve. If a task isn't yet scoped (or is cross-cutting), put it under **Untriaged** and let `/housekeeping` help sort it later.

Subtask format (shared everywhere):
`- [ ] task | pri:high/med/low | added:YYYY-MM-DD`

## Active Milestone
<!-- What you're working on now. Rewrite freely when the milestone changes. -->

### Evaluate notion-to-md + SSG integration
- **Objective**: One Notion page rendered through a chosen SSG end-to-end (locally, manually triggered).
- **Open questions**:
  - notion-to-md is JS/Node — how does it cleanly bridge to a Python SSG? CLI step that emits markdown, then Python SSG consumes it?
  - Which Python SSG fits "simple and straightforward"? Candidates: Pelican, MkDocs, Lektor, Nikola.
  - Auth/setup: Notion integration token, page/database selection, what metadata travels with the page (title, date, tags)?
  - How are images/assets handled across the JS→MD→SSG boundary?
- **Approach**: Pick 1–2 Python SSG candidates, wire notion-to-md as a pre-build step that writes markdown into the SSG's content directory, then run the SSG build on a single Notion page.
- **Subtasks**:
  - [ ] Skim notion-to-md README + a couple of usage examples | pri:high | added:2026-05-09
  - [ ] Shortlist 1–2 Python SSGs to try | pri:high | added:2026-05-09
  - [ ] Set up Notion integration + grab a token, pick one test page | pri:high | added:2026-05-09
  - [ ] Run notion-to-md on the test page, inspect markdown output | pri:high | added:2026-05-09
  - [ ] Feed the markdown into the SSG and produce a built HTML page | pri:high | added:2026-05-09

## Upcoming
<!-- Ordered best-guess of what comes next. Will change as you learn. -->
- [ ] Theme / styling decisions — pick or adapt a theme, basic typography and layout
- [ ] Multi-post rendering — render a small set of Notion pages with an index/listing page
- [ ] Drafts vs published handling — distinguish draft and published posts in Notion, only publish the latter
- [ ] Pick deployment target + first deploy — choose host (GitHub Pages / Netlify / Cloudflare Pages / self-host) and get the site live
- [ ] One-command publish script — wrap fetch → build → deploy into a single manual command

## Untriaged
<!-- Inbox for tasks not yet tied to a milestone, or cross-cutting work that belongs nowhere specific. -->
<!-- Move items into a milestone's Subtasks when the scope becomes clear. -->

## Completed
<!-- Append-only. Record what you learned, not just what you did. -->
<!-- Format: - YYYY-MM-DD: milestone name — key takeaway or outcome -->
<!-- Completed milestones keep their Subtasks block inline as a record of what was done. -->
