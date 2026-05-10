# Bridge hardening — failure modes + lifecycle

**Date:** 2026-05-11
**Milestone:** Bridge hardening
**Status:** Drafted

## Goal alignment

Pipeline already runs end-to-end. The goal is "I run a command, posts appear." Today three rough edges make manual reruns scarier than they should be:

1. A failed Notion query leaves `site/content/` wiped, so the next `uv run build` produces an empty site.
2. Renaming a slug or unpublishing a post leaves `site/content/images/<old-slug>/` behind forever — the deployed artifact grows monotonically.
3. Auth / share failures surface as a JSON dump of the Notion API response, which buries the actionable hint.

None are goal-critical. All three are cheap to fix and improve the failure UX for what is now a "boring" manual command.

## Decisions

| Concern | Decision | Why |
|---|---|---|
| Wipe ordering | Wipe `*.md` **after** successful query, before writing | The query is the only step that can fail without producing any state, so it's the right barrier. Wiping after writing is unsafe (writers could fail mid-loop and we'd over-delete). |
| Wipe scope | Stays narrow: top-level `*.md` only (current behavior). Images handled separately. | Don't widen the wipe — it already correctly leaves `images/` and `pages/` alone. |
| Orphan image cleanup | After all posts write successfully, remove `images/<dir>/` whose `<dir>` is not in the run's slug set | Slug set is authoritative; if a slug isn't in this run, its image dir is by definition orphaned. Safe because `site/content/` is gitignored — Notion is the editorial source. |
| Orphan cleanup ordering | After loop completes — only fire on the success path | A partial run shouldn't wipe images we'd then need to re-download. Cache-correctness > tiny cleanup latency. |
| Orphan cleanup scope | Only direct children of `images/` (the per-slug dirs) | Don't touch arbitrary files; treat anything else under `images/` as user-managed. |
| Error handling | Wrap `main()` in a top-level try/catch that pretty-prints known Notion API error codes; preserve raw error under `--debug` env flag | Common case is auth/share misconfig — the user needs to know *which* and *how to fix*, not 80 lines of JSON. |
| Error taxonomy | Three buckets: missing/invalid env, Notion API errors (`unauthorized`, `object_not_found`, `validation_error`), image fetch failures | These are the only failures observed/likely. Anything else falls through to "unexpected error" with stack. |
| Debug toggle | `BRIDGE_DEBUG=1` env var | Single switch, no CLI parsing. Off by default = concise; on = full stack + raw response. |

## Architecture

Single-file `fetch.mjs` keeps its current shape (~210 lines). Changes are localized:

```
Before                            After
------                            -----
wipeMarkdown(contentDir)          main() {
const pages = await query(...)      const pages = await query(...)     // fail here: content/ untouched
for page of pages: write            wipeMarkdown(contentDir)
                                    for page of pages: write
                                    cleanupOrphanImages(imagesDir, slugSet)
                                  }
                                  main().catch(handleError)            // friendly messages
```

The cleanup step is one function ~15 lines: `readdirSync(imagesDir)` → filter to dirs not in `slugSet` → recursive `rmSync`. No new deps.

The error handler is a `switch (err.code)` over Notion API error codes documented in `@notionhq/client`:

- `unauthorized` → "Notion token missing or revoked. Check NOTION_TOKEN in .env."
- `object_not_found` → "Database not found, or integration isn't shared with it. In Notion: ... → Connections → add your integration."
- `validation_error` → message + a hint about the `Status` property.
- Image `fetch` non-2xx → already throws; keep the URL-bearing message but prefix with "image download failed" + slug context.
- Anything else → "unexpected error" + `err.message`. Full stack only under `BRIDGE_DEBUG=1`.

## What we are NOT doing

- **No retry logic.** Manual rerun is the retry. Adding exponential backoff to a thin manual bridge is over-engineered.
- **No structured logging.** Console lines are fine; the output is read by one human after one command.
- **No partial-success mode.** If any page fails, the run fails. Half-published is worse than no-publish.
- **No image hash verification.** Already cached by filename = block id; collisions are not a real concern.
- **No tests for the Notion client interaction.** Mocking the SDK to test our error mapping is more code than the mapping itself; tested manually by inducing each failure mode (see Verification).

## Verification

Manual matrix run before claiming done:

1. **Happy path** — `uv run fetch && uv run build` succeeds, output matches pre-change.
2. **Bad token** — set `NOTION_TOKEN=bogus`, run; expect concise auth message, exit 1, **`site/content/*.md` still present**.
3. **Bad database id** — set `NOTION_DATABASE_ID=00000000-0000-0000-0000-000000000000`; expect concise "not found / not shared" message, content untouched.
4. **Orphan cleanup** — manually create `site/content/images/zzz-fake-slug/foo.png`, run fetch, confirm dir is gone and known slugs untouched.
5. **Debug flag** — `BRIDGE_DEBUG=1` with bad token; expect full stack/raw error.

No automated tests added — the bridge has none today and the value-to-effort ratio doesn't shift for hardening cosmetics.
