# Bridge hardening — implementation plan

**Spec:** `docs/superpowers/specs/2026-05-11-bridge-hardening-design.md`
**Scope:** `notion-bridge/fetch.mjs` only. No new deps.

## Edits to `notion-bridge/fetch.mjs`

### 1. Wrap top-level imperative in `async main()` + error handler

The current script runs at module top-level. Wrapping in `main()` enables:
- Single `catch` for the entire flow → friendly error mapping.
- Easier ordering: wipe moves *inside* the function after query succeeds.

Shape:
```js
main().catch(handleError);

async function main() { ... }

function handleError(err) {
  const debug = process.env.BRIDGE_DEBUG === "1";
  // Notion API error codes (err.code from @notionhq/client APIErrorCode)
  if (err.code === "unauthorized") {
    console.error("Notion auth failed: token is missing, invalid, or revoked.");
    console.error("Check NOTION_TOKEN in .env.");
  } else if (err.code === "object_not_found") {
    console.error("Notion database not found, or your integration isn't shared with it.");
    console.error("In Notion: open the database → ... menu → Connections → add your integration.");
  } else if (err.code === "validation_error") {
    console.error("Notion API rejected the request: " + err.message);
    console.error("Hint: the bridge filters by a `Status` property of type 'status' with a 'Published' option.");
  } else {
    console.error("Unexpected error: " + (err.message ?? err));
  }
  if (debug) {
    console.error("\n--- BRIDGE_DEBUG ---");
    console.error(err);
  }
  process.exit(1);
}
```

### 2. Reorder: wipe AFTER query

In `main()`:
```js
async function main() {
  const pages = await queryDatabase(notion, databaseId);   // fail here = content untouched
  const removed = wipeMarkdown(contentDir);
  if (removed > 0) console.log(`removed ${removed} stale .md file${removed === 1 ? "" : "s"}`);

  // ... existing slug loop ...

  cleanupOrphanImages(imagesDir, new Set(slugs.keys()));   // success-only
  console.log(...);
}
```

The slug-collision throw inside the loop still aborts before cleanup — good (don't want to drop images while in an inconsistent state).

### 3. New: `cleanupOrphanImages(imagesDir, liveSlugs)`

```js
function cleanupOrphanImages(imagesDir, liveSlugs) {
  if (!existsSync(imagesDir)) return 0;
  const entries = readdirSync(imagesDir, { withFileTypes: true });
  let removed = 0;
  for (const e of entries) {
    if (!e.isDirectory()) continue;       // only per-slug dirs
    if (liveSlugs.has(e.name)) continue;
    rmSync(join(imagesDir, e.name), { recursive: true, force: true });
    removed++;
  }
  if (removed > 0) console.log(`removed ${removed} orphan image dir${removed === 1 ? "" : "s"}`);
  return removed;
}
```

Add `rmSync` to the `node:fs` import line.

### 4. Image fetch error context

Existing throw:
```js
throw new Error(`image download failed (${res.status}): ${url}`);
```
Add slug context so the handler line tells you which post:
```js
throw new Error(`image download failed for slug "${slug}" (${res.status}): ${url}`);
```
Same for cover.

## Execution order (single session, no subagents)

1. Apply edits 1–4 in one Edit pass per logical block.
2. Smoke: `cd notion-bridge && node fetch.mjs` with real `.env` (happy path).
3. Failure matrix: temporarily mutate env vars in the shell (NOT in `.env`) and run each failure case. Confirm:
   - bad token → friendly auth message, exit 1
   - bad db id → friendly not-found message, exit 1
   - in both bad cases, `ls site/content/*.md` still lists prior posts (proves reorder works)
4. Orphan path: `mkdir -p site/content/images/zzz-fake-slug && touch site/content/images/zzz-fake-slug/x.png && node fetch.mjs`. Confirm `zzz-fake-slug` is gone, known slug dirs intact.
5. Debug path: `BRIDGE_DEBUG=1 NOTION_TOKEN=bogus node fetch.mjs` → expect stack/raw at end.
6. Full build sanity: `uv run build && ls site/output/` — no regressions.

## Rollback

Single-file change; revert with `git checkout HEAD -- notion-bridge/fetch.mjs`. No deps to undo.

## Observations to record after

- `[decision]` why we wipe *after* query, not before.
- `[insight]` if any Notion error code didn't match expectations (likely candidate: `object_not_found` may be `unauthorized` if the DB exists but the integration isn't shared — confirm during test).
- `[hot-ref]` or `[hot-stale]` for any hot-memory claim touched.
