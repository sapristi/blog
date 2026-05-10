import { Client } from "@notionhq/client";
import { NotionToMarkdown } from "notion-to-md";
import { readFileSync, writeFileSync, mkdirSync, existsSync, readdirSync, unlinkSync, rmSync } from "node:fs";
import { dirname, resolve, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const repo = resolve(here, "..");

loadDotEnv(resolve(repo, ".env"));

const token = required("NOTION_TOKEN");
const databaseId = required("NOTION_DATABASE_ID");
const contentDir = resolve(repo, "site/content");
const imagesDir = resolve(contentDir, "images");

const notion = new Client({ auth: token });
const n2m = new NotionToMarkdown({ notionClient: notion });

main().catch(handleError);

async function main() {
  const pages = await queryDatabase(notion, databaseId);

  const removed = wipeMarkdown(contentDir);
  if (removed > 0) console.log(`removed ${removed} stale .md file${removed === 1 ? "" : "s"}`);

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

  cleanupOrphanImages(imagesDir, new Set(slugs.keys()));

  console.log(
    `\nwrote ${pages.length} post${pages.length === 1 ? "" : "s"} ` +
    `(${totalDownloaded} image${totalDownloaded === 1 ? "" : "s"} downloaded, ${totalCached} cached)`
  );
}

function handleError(err) {
  const debug = process.env.BRIDGE_DEBUG === "1";
  if (err?.code === "unauthorized") {
    console.error("Notion auth failed: token is missing, invalid, or revoked.");
    console.error("Check NOTION_TOKEN in .env.");
  } else if (err?.code === "object_not_found") {
    console.error("Notion database not found, or your integration isn't shared with it.");
    console.error("Fix: in Notion, open the database → ... menu → Connections → add your integration.");
    console.error("Also confirm NOTION_DATABASE_ID matches the database URL.");
  } else if (err?.code === "validation_error") {
    console.error("Notion API rejected the request: " + err.message);
    console.error("Hint: the bridge filters by a `Status` property of type 'status' with a 'Published' option.");
  } else {
    console.error("Bridge failed: " + (err?.message ?? err));
  }
  if (debug) {
    console.error("\n--- BRIDGE_DEBUG ---");
    console.error(err);
  } else {
    console.error("(set BRIDGE_DEBUG=1 for full error)");
  }
  process.exit(1);
}

function cleanupOrphanImages(imagesDir, liveSlugs) {
  if (!existsSync(imagesDir)) return 0;
  const entries = readdirSync(imagesDir, { withFileTypes: true });
  let removed = 0;
  for (const e of entries) {
    if (!e.isDirectory()) continue;
    if (liveSlugs.has(e.name)) continue;
    rmSync(join(imagesDir, e.name), { recursive: true, force: true });
    removed++;
  }
  if (removed > 0) console.log(`removed ${removed} orphan image dir${removed === 1 ? "" : "s"}`);
  return removed;
}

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

async function queryDatabase(notion, databaseId) {
  const pages = [];
  let cursor = undefined;
  do {
    const res = await notion.databases.query({
      database_id: databaseId,
      filter: { property: "Status", status: { equals: "Published" } },
      start_cursor: cursor,
      page_size: 100,
    });
    pages.push(...res.results);
    cursor = res.has_more ? res.next_cursor : undefined;
  } while (cursor);
  return pages;
}

async function fetchPage(notion, n2m, page, contentDir, imagesDir) {
  const { title, date, slugOverride } = extractMeta(page);
  const slug = slugOverride || slugify(title || page.id);
  const pageImagesDir = join(imagesDir, slug);

  let downloaded = 0;
  let cached = 0;

  const cover = await fetchCover(page, pageImagesDir, slug);
  if (cover?.downloaded) downloaded++;
  if (cover?.cached) cached++;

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
        throw new Error(`image download failed for slug "${slug}" (${res.status}): ${url}`);
      }
      const buf = Buffer.from(await res.arrayBuffer());
      writeFileSync(localPath, buf);
      downloaded++;
    }

    return `![${alt}]({static}/images/${slug}/${filename})`;
  });

  const blocks = await n2m.pageToMarkdown(page.id);
  const body = (n2m.toMarkdownString(blocks).parent ?? "").replace(/:onshape:\s*/g, "");
  const fmLines = [
    "Title: " + (title || "Untitled"),
    "Date: " + (date || new Date().toISOString().slice(0, 10)),
    "Slug: " + slug,
    "Status: published",
  ];
  if (cover?.url) fmLines.push("Cover: " + cover.url);
  fmLines.push("", "");
  const frontMatter = fmLines.join("\n");

  mkdirSync(contentDir, { recursive: true });
  const outPath = resolve(contentDir, `${slug}.md`);
  writeFileSync(outPath, frontMatter + body);

  return { slug, outPath, downloaded, cached, page };
}

async function fetchCover(page, pageImagesDir, slug) {
  const cover = page.cover;
  if (!cover) return null;
  if (cover.type === "external" && cover.external?.url) {
    return { url: cover.external.url, downloaded: 0, cached: 0 };
  }
  if (cover.type !== "file" || !cover.file?.url) return null;

  const url = cover.file.url;
  const ext = extensionFromUrl(url) || ".jpg";
  const filename = `cover${ext}`;
  const localPath = join(pageImagesDir, filename);
  const relUrl = `images/${slug}/${filename}`;

  if (existsSync(localPath)) {
    return { url: relUrl, downloaded: 0, cached: 1 };
  }
  mkdirSync(pageImagesDir, { recursive: true });
  const res = await fetch(url);
  if (!res.ok) {
    throw new Error(`cover download failed for slug "${slug}" (${res.status}): ${url}`);
  }
  const buf = Buffer.from(await res.arrayBuffer());
  writeFileSync(localPath, buf);
  return { url: relUrl, downloaded: 1, cached: 0 };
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
