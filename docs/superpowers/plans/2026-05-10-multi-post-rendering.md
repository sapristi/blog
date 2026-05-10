# Multi-post rendering Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Move the Notion → Pelican bridge from a single `NOTION_PAGE_ID` to a `NOTION_DATABASE_ID`, looping over rows to produce one markdown file per row.

**Architecture:** Keep the bridge thin (per `cog-focus/memory/patterns.md`). One new top-level layer — `queryDatabase()` + a `for` loop — wrapping the existing single-page logic, which is extracted into a `fetchPage()` helper. Pelican's existing `index.html` and `archives.html` already render the listing pages; no theme work needed. A `wipeMarkdown()` step at the start of each run propagates Notion-side deletes/unpublishes.

**Tech Stack:** Node 20+ ESM, `@notionhq/client` v2, `notion-to-md` v3 (pinned), Pelican 4.12 (already installed in `.venv`).

**Spec:** `docs/superpowers/specs/2026-05-10-multi-post-rendering-design.md`

**Verification model:** Personal tool with no formal test suite. Each task ends with either (a) a runnable smoke that uses the current state of the world, or (b) a deferred manual gate from the spec, run in batch after all code tasks land. This is intentional and matches the spec's "Verification gates" section.

---

## File map

| Path | Change | Responsibility |
|---|---|---|
| `notion-bridge/fetch.mjs` | Modify (full rewrite of main flow; helpers extracted) | Bridge entrypoint. Owns env loading, db query, per-page transform, asset download, frontmatter, file write. |
| `.env` | Modify (manual; user-side) | Replace `NOTION_PAGE_ID=...` with `NOTION_DATABASE_ID=...`. |
| Notion workspace | One-time setup (manual; user-side) | Convert existing test page into a database row. Optionally add a `Slug` rich-text property. |
| `cog-focus/roadmap.md` | Modify | Tick subtasks; move milestone to Completed at the end. |
| `cog-focus/memory/hot-memory.md` | Modify (final task) | Update "Where we are" / "What works end-to-end" sections. |
| `cog-focus/memory/observations.md` | Append | Log progress + insights as work proceeds. |

`notion-bridge/package.json` and `site/pelicanconf.py` are **not** touched. Theme files are **not** touched.

---

## Task 1: Extract `fetchPage()` helper without behaviour change

**Why first:** lifting the single-page body into a parameterised helper, with the main flow still calling it once, is a pure refactor that can be smoke-tested against the current `.env` (still pointed at `NOTION_PAGE_ID`). This catches any closure-capture mistake (the image transformer captures `slug` + `pageImagesDir`) before we add the loop.

**Files:**
- Modify: `notion-bridge/fetch.mjs`

- [ ] **Step 1: Replace the body of `fetch.mjs` with the refactor below**

`notion-bridge/fetch.mjs` after this step:

```javascript
import { Client } from "@notionhq/client";
import { NotionToMarkdown } from "notion-to-md";
import { readFileSync, writeFileSync, mkdirSync, existsSync } from "node:fs";
import { dirname, resolve, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const repo = resolve(here, "..");

loadDotEnv(resolve(repo, ".env"));

const token = required("NOTION_TOKEN");
const pageId = required("NOTION_PAGE_ID");
const contentDir = resolve(repo, "site/content");
const imagesDir = resolve(contentDir, "images");

const notion = new Client({ auth: token });
const n2m = new NotionToMarkdown({ notionClient: notion });

const page = await notion.pages.retrieve({ page_id: pageId });
const result = await fetchPage(notion, n2m, page, contentDir, imagesDir);
console.log(`wrote ${result.outPath}`);

async function fetchPage(notion, n2m, page, contentDir, imagesDir) {
  const { title, date, slugOverride } = extractMeta(page);
  const slug = slugOverride || slugify(title || page.id);
  const pageImagesDir = join(imagesDir, slug);

  let downloaded = 0;
  let cached = 0;

  n2m.setCustomTransformer("image", async (block) => {
    const img = block.image;
    if (!img) return "";
    const caption = (img.caption ?? []).map((t) => t.plain_text).join("");
    const alt = caption;

    if (img.type === "external" && img.external?.url) {
      return `![${alt}](${img.external.url})`;
    }
    if (img.type !== "file" || !img.file?.url) return "";

    const url = img.file.url;
    const ext = extensionFromUrl(url) || ".png";
    const filename = `${block.id}${ext}`;
    const localPath = join(pageImagesDir, filename);

    if (existsSync(localPath)) {
      cached++;
    } else {
      mkdirSync(pageImagesDir, { recursive: true });
      const res = await fetch(url);
      if (!res.ok) {
        throw new Error(`image download failed (${res.status}): ${url}`);
      }
      const buf = Buffer.from(await res.arrayBuffer());
      writeFileSync(localPath, buf);
      downloaded++;
    }

    return `![${alt}]({static}/images/${slug}/${filename})`;
  });

  const blocks = await n2m.pageToMarkdown(page.id);
  const body = n2m.toMarkdownString(blocks).parent ?? "";
  const frontMatter = [
    "Title: " + (title || "Untitled"),
    "Date: " + (date || new Date().toISOString().slice(0, 10)),
    "Slug: " + slug,
    "Status: published",
    "",
    "",
  ].join("\n");

  mkdirSync(contentDir, { recursive: true });
  const outPath = resolve(contentDir, `${slug}.md`);
  writeFileSync(outPath, frontMatter + body);

  return { slug, outPath, downloaded, cached, page };
}

function required(name) {
  const v = process.env[name];
  if (!v) {
    console.error(`Missing ${name} (set it in ${resolve(repo, ".env")})`);
    process.exit(1);
  }
  return v;
}

function loadDotEnv(path) {
  let raw;
  try {
    raw = readFileSync(path, "utf8");
  } catch {
    return;
  }
  for (const line of raw.split("\n")) {
    const m = line.match(/^\s*([A-Z_][A-Z0-9_]*)\s*=\s*(.*)\s*$/i);
    if (!m) continue;
    let value = m[2];
    if (
      (value.startsWith('"') && value.endsWith('"')) ||
      (value.startsWith("'") && value.endsWith("'"))
    ) {
      value = value.slice(1, -1);
    }
    if (process.env[m[1]] === undefined) process.env[m[1]] = value;
  }
}

function extractMeta(page) {
  const props = page.properties ?? {};
  let title = "";
  for (const p of Object.values(props)) {
    if (p.type === "title") {
      title = (p.title ?? []).map((t) => t.plain_text).join("");
      break;
    }
  }
  let date = "";
  const datedProp = props.Date ?? props.Published ?? props.PublishedAt;
  if (datedProp?.type === "date" && datedProp.date?.start) {
    date = datedProp.date.start.slice(0, 10);
  } else if (page.created_time) {
    date = page.created_time.slice(0, 10);
  }
  let slugOverride = "";
  const slugProp = props.Slug;
  if (slugProp?.type === "rich_text") {
    slugOverride = (slugProp.rich_text ?? []).map((t) => t.plain_text).join("").trim();
  }
  return { title, date, slugOverride };
}

function extensionFromUrl(url) {
  try {
    const pathname = new URL(url).pathname;
    const m = pathname.match(/\.[a-z0-9]+$/i);
    return m ? m[0].toLowerCase() : "";
  } catch {
    return "";
  }
}

function slugify(s) {
  return s
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 80) || "untitled";
}
```

Two non-cosmetic differences from the original beyond the extraction:
- `extractMeta` now also reads an optional `Slug` rich-text property (returned as `slugOverride`); falls through to `slugify(title)` if absent or empty. Forward-compatible with Task 3.
- The combining-marks regex was rewritten as `̀-ͯ`. The pre-existing literal in the file ("`̀-ͯ`") is correct but visually invisible; replacing it with the explicit escape avoids editor-mangling and is identical at runtime.

- [ ] **Step 2: Run the bridge against the current `.env` (still `NOTION_PAGE_ID`-based)**

Run:
```bash
cd notion-bridge && npm run fetch
```

Expected: `wrote /home/sapristi/dev/blog/site/content/autre-etagere-autre-style.md` (matching the existing single-page behaviour). No errors.

If `.env` still has `NOTION_PAGE_ID=...` from prior sessions, this works. If it's been changed, skip this smoke and proceed to Task 2 — Task 5 covers verification.

- [ ] **Step 3: Confirm output identical to pre-refactor**

Run:
```bash
cd /home/sapristi/dev/blog && git diff site/content/autre-etagere-autre-style.md
```

Expected: empty diff (or only changes consistent with Notion-side edits, e.g. caption wording).

- [ ] **Step 4: Commit**

```bash
git add notion-bridge/fetch.mjs
git commit -m "notion-bridge: extract fetchPage() helper, read optional Slug property"
```

---

## Task 2: Add `queryDatabase()` and switch the main flow to database mode

**Files:**
- Modify: `notion-bridge/fetch.mjs`

After this task, `NOTION_PAGE_ID` is no longer recognised — bridge requires `NOTION_DATABASE_ID`. The single-page smoke from Task 1 will stop working until the user converts their Notion content (Task 5).

- [ ] **Step 1: Replace the env, query, and main flow**

In `notion-bridge/fetch.mjs`, change:

```javascript
const token = required("NOTION_TOKEN");
const pageId = required("NOTION_PAGE_ID");
const contentDir = resolve(repo, "site/content");
const imagesDir = resolve(contentDir, "images");

const notion = new Client({ auth: token });
const n2m = new NotionToMarkdown({ notionClient: notion });

const page = await notion.pages.retrieve({ page_id: pageId });
const result = await fetchPage(notion, n2m, page, contentDir, imagesDir);
console.log(`wrote ${result.outPath}`);
```

to:

```javascript
const token = required("NOTION_TOKEN");
const databaseId = required("NOTION_DATABASE_ID");
const contentDir = resolve(repo, "site/content");
const imagesDir = resolve(contentDir, "images");

const notion = new Client({ auth: token });
const n2m = new NotionToMarkdown({ notionClient: notion });

const pages = await queryDatabase(notion, databaseId);
let totalDownloaded = 0;
let totalCached = 0;
const slugs = new Map();

for (const page of pages) {
  const result = await fetchPage(notion, n2m, page, contentDir, imagesDir);
  if (slugs.has(result.slug)) {
    const prior = slugs.get(result.slug);
    throw new Error(
      `duplicate slug "${result.slug}" — pages ${prior.id} and ${result.page.id} ` +
      `both produce this slug. Add a Slug property in Notion to disambiguate.`
    );
  }
  slugs.set(result.slug, { id: result.page.id });
  totalDownloaded += result.downloaded;
  totalCached += result.cached;
  console.log(`  wrote ${result.outPath}`);
}

console.log(
  `\nwrote ${pages.length} post${pages.length === 1 ? "" : "s"} ` +
  `(${totalDownloaded} image${totalDownloaded === 1 ? "" : "s"} downloaded, ${totalCached} cached)`
);
```

The duplicate-slug check is included here rather than as a separate task because it shares the iteration accumulator and adds only ~6 lines.

- [ ] **Step 2: Add the `queryDatabase()` helper**

Add this function alongside the other helpers in `notion-bridge/fetch.mjs` (e.g. just above `extractMeta`):

```javascript
async function queryDatabase(notion, databaseId) {
  const pages = [];
  let cursor = undefined;
  do {
    const res = await notion.databases.query({
      database_id: databaseId,
      start_cursor: cursor,
      page_size: 100,
    });
    pages.push(...res.results);
    cursor = res.has_more ? res.next_cursor : undefined;
  } while (cursor);
  return pages;
}
```

No sort or filter on the query: Pelican sorts by frontmatter `Date` at build time, so iteration order does not matter. The drafts milestone will add a filter here.

- [ ] **Step 3: Verify the file parses**

Run:
```bash
cd notion-bridge && node --check fetch.mjs
```

Expected: no output (success). End-to-end run requires Task 5's Notion setup.

- [ ] **Step 4: Commit**

```bash
git add notion-bridge/fetch.mjs
git commit -m "notion-bridge: switch to NOTION_DATABASE_ID with paginated query + slug dedupe"
```

---

## Task 3: Add `wipeMarkdown()` step at run start

**Why separate from Task 2:** the wipe is a behaviour change with deletion semantics, worth its own commit so it's bisectable if anything goes wrong post-deploy.

**Files:**
- Modify: `notion-bridge/fetch.mjs`

- [ ] **Step 1: Add the `wipeMarkdown()` helper**

Add alongside the other helpers in `notion-bridge/fetch.mjs`:

```javascript
function wipeMarkdown(contentDir) {
  if (!existsSync(contentDir)) return 0;
  const entries = readdirSync(contentDir, { withFileTypes: true });
  let removed = 0;
  for (const e of entries) {
    if (e.isFile() && e.name.endsWith(".md")) {
      unlinkSync(join(contentDir, e.name));
      removed++;
    }
  }
  return removed;
}
```

- [ ] **Step 2: Update the `node:fs` import to include `readdirSync` and `unlinkSync`**

Change the import line at the top:
```javascript
import { readFileSync, writeFileSync, mkdirSync, existsSync } from "node:fs";
```
to:
```javascript
import { readFileSync, writeFileSync, mkdirSync, existsSync, readdirSync, unlinkSync } from "node:fs";
```

- [ ] **Step 3: Call `wipeMarkdown()` from the main flow**

Add a single line after the `notion` / `n2m` instantiation and before `queryDatabase`:

```javascript
const removed = wipeMarkdown(contentDir);
if (removed > 0) console.log(`removed ${removed} stale .md file${removed === 1 ? "" : "s"}`);
```

The wipe is `*.md` only. The `images/` subdirectory is left untouched — orphan-image cleanup is a separate untriaged item.

- [ ] **Step 4: Verify the file parses**

Run:
```bash
cd notion-bridge && node --check fetch.mjs
```

Expected: no output.

- [ ] **Step 5: Commit**

```bash
git add notion-bridge/fetch.mjs
git commit -m "notion-bridge: wipe stale .md at run start so deletes propagate"
```

---

## Task 4: Notion-side migration (manual, user-driven)

This task has no code. It documents the one-time Notion setup that must happen before the new bridge can run end-to-end.

**Files:** none (documentation-only task within the plan).

- [ ] **Step 1: Create a Notion database**

In the user's Notion workspace, in the same parent location as the existing test page:

1. Create a new full-page database (any view; "Table" is simplest).
2. Properties needed:
   - `Name` (the default `title` property — already there).
   - `Date` — type `Date`. (Or one of `Published` / `PublishedAt`; `extractMeta` checks all three.)
   - `Slug` — type `Text` (rich text). **Optional**: only fill when overriding the auto-generated slug or to break a collision.
3. Share the new database with the existing `blog` Notion integration (Share → Add connections → blog).

- [ ] **Step 2: Move the existing test page into the database**

In Notion: drag the existing "Autre étagère, autre style" page into the new database (or copy its blocks into a new row). Set its `Date` property. The integration's per-page share (from earlier work) is preserved when a page is moved into a shared database.

- [ ] **Step 3: Add at least one second post**

To exercise multi-post behaviour, add at least one additional row with a different title and a few paragraphs of content. Two rows is enough; three is better.

- [ ] **Step 4: Update `.env`**

In `/home/sapristi/dev/blog/.env`, replace the `NOTION_PAGE_ID=...` line with:
```
NOTION_DATABASE_ID=<the database id from the URL>
```
The id is the 32-char segment in the database's URL, between the workspace slug and any view query string. `.env` stays gitignored.

- [ ] **Step 5: Confirm via `gh-style` quick check (no commit)**

Run:
```bash
cd /home/sapristi/dev/blog && grep -E '^NOTION_' .env
```

Expected output contains exactly `NOTION_TOKEN=...` and `NOTION_DATABASE_ID=...`. No `NOTION_PAGE_ID`.

---

## Task 5: End-to-end verification (the spec's gates)

Each step here corresponds to a numbered gate in the spec's "Verification gates" section. None of these produce a commit on their own — they validate the work from Tasks 1–4.

**Files:** none changed; verifies prior tasks.

- [ ] **Step 1: Gate 1 — fetch produces N markdown files**

Run:
```bash
cd /home/sapristi/dev/blog/notion-bridge && npm run fetch
```

Expected output (with N posts in the database):
```
removed 1 stale .md files          # if a previous single-page md existed
  wrote /home/sapristi/dev/blog/site/content/<slug-1>.md
  wrote /home/sapristi/dev/blog/site/content/<slug-2>.md
  ...

wrote N posts (X images downloaded, Y cached)
```

Verify: `ls /home/sapristi/dev/blog/site/content/*.md` shows exactly N files matching the database row count.

- [ ] **Step 2: Gate 2 — Pelican builds without errors**

Run:
```bash
cd /home/sapristi/dev/blog/site && rm -rf output && ../.venv/bin/pelican content -o output -s pelicanconf.py
```

Expected: build completes; final line shows `Done: Processed N articles, ...`. No `[WARNING]` or `[ERROR]` lines mentioning the new posts.

- [ ] **Step 3: Gate 3 — index page lists all posts; each renders**

Run:
```bash
cd /home/sapristi/dev/blog/site && ../.venv/bin/pelican --listen --port 8000 -o output
```

Open `http://localhost:8000/` in a browser. Verify:
- Index page lists all N posts in date-descending order (Pelican default).
- Each post link navigates to a fully rendered article with images, TOC, and gallery behaviour intact.

Stop the server with Ctrl-C when done.

- [ ] **Step 4: Gate 4 — deletion propagates**

In Notion: archive (or delete) one row in the database.

Run:
```bash
cd /home/sapristi/dev/blog/notion-bridge && npm run fetch && cd ../site && rm -rf output && ../.venv/bin/pelican content -o output -s pelicanconf.py
```

Verify:
- `site/content/` no longer contains the archived post's `.md`.
- Rebuilt index page no longer lists it.

Restore the row in Notion afterwards if you want it back.

- [ ] **Step 5: Gate 5 — slug collision aborts cleanly**

In Notion: temporarily duplicate one row's title onto another row (or pick two rows with the same title). Make sure neither has a non-empty `Slug` override.

Run:
```bash
cd /home/sapristi/dev/blog/notion-bridge && npm run fetch
```

Expected: process exits non-zero with a message of the form:
```
Error: duplicate slug "<slug>" — pages <id-A> and <id-B> both produce this slug. Add a Slug property in Notion to disambiguate.
```

Restore the Notion-side titles afterwards (or set a `Slug` property to disambiguate).

- [ ] **Step 6: Append a progress observation**

Append to `cog-focus/memory/observations.md`:

```
- 2026-05-10 [progress, hot-stale]: Multi-post rendering verified end-to-end. `NOTION_DATABASE_ID` query → loop wrote N posts; index page lists all; deletion propagated via the `*.md` wipe; slug collision aborted cleanly. Bridge now ~180 lines.
```

(Replace `N` with the actual count.) The `hot-stale` tag flags that hot-memory's "Pipeline runs end-to-end locally" claim has been superseded — it now describes a multi-post pipeline.

- [ ] **Step 7: Commit the observation**

```bash
git add cog-focus/memory/observations.md
git commit -m "cog-focus: log multi-post verification result"
```

---

## Task 6: Close out the milestone in `cog-focus/`

**Files:**
- Modify: `cog-focus/roadmap.md`
- Modify: `cog-focus/memory/hot-memory.md`

- [ ] **Step 1: Move the milestone to Completed in `cog-focus/roadmap.md`**

In `cog-focus/roadmap.md`:

1. Reset the `## Active Milestone` section to:
```markdown
## Active Milestone
<!-- What you're working on now. Rewrite freely when the milestone changes. -->

_No active milestone — pick the next from Upcoming._
```

2. Prepend a new entry under `## Completed` (above the existing 2026-05-09 theme entry), in the established format. Example:

```markdown
- 2026-05-10: **Multi-post rendering** — Replaced single `NOTION_PAGE_ID` with `NOTION_DATABASE_ID`; bridge now queries the database (paginated) and loops the existing per-page logic via an extracted `fetchPage()` helper. Wipes `*.md` at run start so Notion-side deletes/archives propagate; images dir untouched (orphan cleanup remains untriaged). Slug priority: explicit `Slug` rich-text property → slugified title → page id; duplicate slugs abort with both offenders named. Pelican's existing `index.html` / `archives.html` rendered the listing pages with zero theme work — paid off the "Pelican's stable extension points" pattern. Takeaway: keeping the bridge thin made this a ~50-line diff; the loop sits cleanly on top of the per-page primitive.
  - **Subtasks (record):**
    - [x] Extract `fetchPage()` helper (refactor with no behaviour change)
    - [x] Add `queryDatabase()` + main loop + `Slug` property + duplicate-slug check
    - [x] Add `wipeMarkdown()` to propagate Notion-side deletes
    - [x] Notion migration: convert page → database row, add second post, swap env var
    - [x] Verify all five spec gates end-to-end
```

(Adjust the takeaway to match what was actually learned; the line above is a starting draft.)

- [ ] **Step 2: Update `cog-focus/memory/hot-memory.md`**

In `cog-focus/memory/hot-memory.md`:

1. Update the `## Where we are` section to reflect:
   - Pipeline now runs end-to-end with `NOTION_DATABASE_ID`.
   - Four milestones complete (add multi-post to the existing three).
   - Active milestone: none. Top of Upcoming is now `Drafts vs published handling`.

2. Update `## What works end-to-end`:
   - Step 1 stays: `cd notion-bridge && npm run fetch` → wipes stale .md, queries database, writes one .md per row.
   - Steps 2 + 3 unchanged.

3. Update `## Repo state`:
   - Bump commit count.
   - Replace the bridge description: "queries `NOTION_DATABASE_ID`; loops `fetchPage()` over rows; wipes `*.md` at run start; slug priority: `Slug` prop → slugified title → page id."
   - Replace `NOTION_PAGE_ID` mention with `NOTION_DATABASE_ID`.

4. Update `## Top of Upcoming`:
   - Remove `Multi-post rendering` (now in Completed).
   - Promote `Drafts vs published handling` to #1.
   - Renumber.

- [ ] **Step 3: Commit the cog-focus updates**

```bash
git add cog-focus/roadmap.md cog-focus/memory/hot-memory.md
git commit -m "cog-focus: close out multi-post rendering milestone"
```

---

## Self-review (post-write)

**Spec coverage:**
- Approach (database as source of truth) → Tasks 2 + 4. ✓
- `loadConfig` / `queryDatabase` / `extractMeta` / `fetchPage` / `wipeMarkdown` / `main` components → covered across Tasks 1–3. (`loadConfig` stayed inline rather than as a function; the spec's table was indicative of responsibilities, not a literal API requirement. Acceptable.) ✓
- Slug priority + fatal duplicate → Task 1 (priority) + Task 2 (fatal duplicate). ✓
- Error handling: missing env (existing `required()`), DB query failure (propagates), per-page abort → covered by reusing existing helpers + `for` loop without try/catch. ✓
- Configuration changes (`.env` swap, no Pelican changes, no theme changes) → Task 4 step 4; explicitly stated in file map. ✓
- Notion db setup steps → Task 4. ✓
- Verification gates 1–5 → Task 5 steps 1–5, in spec order. ✓
- Out of scope items → not addressed (correct). ✓

**Placeholder scan:** no TBDs, no "add error handling", every code step has complete code. ✓

**Type consistency:**
- `fetchPage` returns `{ slug, outPath, downloaded, cached, page }` in Task 1. Task 2 reads `result.slug`, `result.outPath`, `result.downloaded`, `result.cached`, `result.page`. ✓
- `wipeMarkdown(contentDir)` defined and called in Task 3 with the same signature. ✓
- `queryDatabase(notion, databaseId)` defined and called consistently in Task 2. ✓
- `extractMeta` extended to return `slugOverride` in Task 1; used in `fetchPage` same task. ✓

Plan stands.
