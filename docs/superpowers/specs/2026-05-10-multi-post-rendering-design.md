# Multi-post rendering — design

**Date:** 2026-05-10
**Milestone:** Multi-post rendering
**Status:** Approved (design phase). Implementation plan TBD.

## Goal

Render a small set of Notion posts to HTML via the existing Pelican pipeline, with an index/listing page. Move the bridge's source of truth from a single page id to a Notion database.

## Why this is the right next step

The blog goal is "posts (plural) appear on the live site." Today the bridge handles one `NOTION_PAGE_ID`. Without multi-post support, every downstream milestone (drafts handling, deployment, one-command publish) sits on top of a single-post pipeline. The drafts milestone in particular is much cheaper if posts already live in a database (it becomes a property filter, not a structural change).

## Approach: Notion database as source of truth

Rejected alternatives:

- **Child pages of a parent page** — child pages have no schema, so the drafts milestone needs a parallel mechanism. Net cost greater than the one-time database migration.
- **Manual page-id list (`NOTION_PAGE_IDS=...`)** — defeats the goal; curating ids by hand is exactly the "pipeline thinking" we're removing.

The chosen design replaces `NOTION_PAGE_ID` with `NOTION_DATABASE_ID` and queries the database with pagination. Per-page behaviour (block fetch, image download, frontmatter, slug) is unchanged — it just runs in a loop.

## Architecture

The bridge stays thin (per `patterns.md` "Bridge thin, build layer thick"). One new layer at the top — the database query and loop — and a small refactor that lifts the existing single-page body into a helper. Pelican's existing `index.html` and `archives.html` templates already render multi-post listings; no theme work required.

### Components in `notion-bridge/fetch.mjs`

| Function | Purpose |
|---|---|
| `loadConfig()` | Read env, return `{ token, databaseId, contentDir, imagesDir }`. |
| `queryDatabase(notion, databaseId)` | Paginated `databases.query`; returns full page-object array. |
| `extractMeta(page)` | Title + date as today; additionally reads optional `Slug` rich-text property. |
| `fetchPage(notion, n2m, page, contentDir, imagesDir)` | Current single-page body, parameterised by page + paths. Sets the per-slug image transformer, runs `pageToMarkdown`, writes `<slug>.md`. |
| `wipeMarkdown(contentDir)` | Remove `*.md` at the start of a run so deleted/unpublished Notion rows propagate. |
| `main()` | Orchestrate; validate slug uniqueness; print summary. |

### Data flow

1. Load env, instantiate Notion client.
2. `wipeMarkdown(contentDir)` — `*.md` only. Image directories left intact (orphan-image cleanup is a separate untriaged task).
3. `queryDatabase` → array of page objects.
4. For each page: `extractMeta` → check slug uniqueness against accumulator → set per-slug `image` custom transformer → `pageToMarkdown` → write `<slug>.md`.
5. Print `wrote N posts (M images downloaded, K cached)`.

## Slug strategy

Priority order:

1. Explicit `Slug` rich-text property on the database row (if non-empty).
2. `slugify(title)`.
3. Page id (final fallback when title is empty).

Duplicate slugs across posts in a single run → **fatal error** listing both offending page titles + ids. Personal-tool scale; silently appending a suffix would let drift grow. Loud failure forces the user to add an explicit `Slug` to disambiguate.

## Error handling

- Missing `NOTION_DATABASE_ID` → fail with the existing `required()` helper.
- Database query failure → propagate as-is. Bridge-error-handling polish stays in the untriaged inbox; not in scope here.
- Image download failure → propagate (current behaviour); aborts the run.
- Per-page exceptions abort the whole run rather than skip-and-continue. Easier to reason about at small N; partial output would silently corrupt the deletion-propagation property of the wipe step.

## Configuration changes

- `.env` — replace `NOTION_PAGE_ID` with `NOTION_DATABASE_ID`. (No backwards-compatibility shim; per-user tool, single switchover.)
- `site/pelicanconf.py` — no changes. `DEFAULT_PAGINATION = 10` is already in place.
- Theme — no changes expected. Verify `index.html` lists posts as it should during verification.

## Notion database setup (one-time)

The user converts the existing test page into a row of a new Notion database. Required properties:

- **Title** (Notion's default `title` property — name doesn't matter, just the type).
- **Date** *(or `Published` / `PublishedAt`)* — `date` type.

Optional:

- **Slug** — rich-text type. Use when title is volatile or to fix a collision.

Other properties (tags, status, etc.) are ignored by this milestone but won't break anything. Drafts handling (next milestone) will add a Status property and a query filter.

## Verification gates

No formal test suite (personal tool, per project shape). Verification is end-to-end manual:

1. Convert the existing test page into a database with 2–3 rows; run `cd notion-bridge && npm run fetch` → produces 2–3 `<slug>.md` files in `site/content/` and the existing per-slug image directories.
2. `cd site && rm -rf output && ../.venv/bin/pelican content -o output -s pelicanconf.py` builds without warnings or errors related to the new posts.
3. `pelican --listen --port 8000 -o output` — index page at `localhost:8000` lists all posts (newest-first, Pelican default). Clicking each post renders correctly with images.
4. Delete one row in Notion → re-run fetch → that md file is gone, and the post disappears from the rebuilt index.
5. Force a slug collision (two rows with the same title and no `Slug` override) → bridge exits non-zero with a clear error naming both offending pages.

## Out of scope

These are explicit non-goals for this milestone:

- Drafts vs published filtering — next milestone.
- Orphan image cleanup when slugs change — already in untriaged.
- Concurrency / parallel fetches — sequential is fine at personal-blog scale; Notion's ~3 req/s rate limit isn't an issue.
- Deployment / hosting — later milestone.
- Bridge error-handling polish (auth/share failures dump raw response objects) — already in untriaged.
- Non-image media handling (video/file/pdf/embed) — already in untriaged.
