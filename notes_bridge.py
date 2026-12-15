"""Obsidian vault → Pelican content bridge.

Scans NOTES_DIR for markdown notes whose frontmatter `tags` include BLOG_TAG,
converts Obsidian-specific syntax to plain markdown, copies referenced
attachments, and writes one `<slug>.md` per post into site/content/.

Config (env or .env at repo root):
  NOTES_DIR    folder scanned for posts   (default ~/Documents/Notes/Notes)
  NOTES_VAULT  vault root, for resolving attachments (default: parent of NOTES_DIR)
  BLOG_TAG     tag marking a note as published (default "blog")

Note frontmatter (all optional except the tag):
  tags:  [blog, ...]
  title: overrides the filename as post title
  date:  YYYY-MM-DD (falls back to the file's mtime)
  slug:  overrides the slugified title
  cover: "[[image.jpg]]" or a path, shown on list + article pages
"""

import os
import re
import shutil
import sys
import unicodedata
from datetime import date, datetime
from pathlib import Path

import yaml
from PIL import Image, ImageOps

import excalidraw

REPO = Path(__file__).resolve().parent
CONTENT = REPO / "site" / "content"
IMAGES = CONTENT / "images"

# Raster images are re-encoded for the web; GIF/SVG/etc. are copied as-is.
RESIZABLE = {".png", ".jpg", ".jpeg", ".webp"}
MAX_EDGE = 2000           # px, longest side (column is ~770px; lightbox shows larger)
JPEG_QUALITY = 85
PNG_TO_JPEG_BYTES = 1_000_000

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".avif", ".bmp"}

FENCE_RE = re.compile(r"^\s*(```|~~~)")
COMMENT_RE = re.compile(r"%%.*?%%", re.S)
EMBED_RE = re.compile(r"!\[\[([^\]]+?)\]\]")
WIKILINK_RE = re.compile(r"(?<!!)\[\[([^\]]+?)\]\]")
MD_IMAGE_RE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)(\s+\"[^\"]*\")?\)")
INLINE_CODE_RE = re.compile(r"(`+)(.+?)\1", re.S)
SIZE_RE = re.compile(r"^\d+(x\d+)?$")


class BridgeError(Exception):
    pass


def main():
    _load_dotenv(REPO / ".env")
    notes_dir = Path(os.environ.get("NOTES_DIR", "~/Documents/Notes/Notes")).expanduser()
    vault = Path(os.environ.get("NOTES_VAULT", notes_dir.parent)).expanduser()
    tag = os.environ.get("BLOG_TAG", "blog").lstrip("#")

    try:
        run(notes_dir, vault, tag)
    except BridgeError as e:
        print(f"Bridge failed: {e}", file=sys.stderr)
        sys.exit(1)


def run(notes_dir, vault, tag):
    if not notes_dir.is_dir():
        raise BridgeError(f"NOTES_DIR not found: {notes_dir}")

    files = _index_vault(vault)
    posts = _collect_posts(notes_dir, tag)
    if not posts:
        print(f"warning: no notes tagged '{tag}' under {notes_dir}", file=sys.stderr)

    # Map note name → slug, so [[wikilinks]] between posts become site links.
    by_slug = {}
    for p in posts:
        if p["slug"] in by_slug:
            raise BridgeError(
                f'duplicate slug "{p["slug"]}" — {by_slug[p["slug"]]["path"]} and {p["path"]}. '
                "Set `slug:` in one note's frontmatter."
            )
        by_slug[p["slug"]] = p
    links = {p["path"].stem.lower(): p["slug"] for p in posts}

    # Everything validated: now replace the generated content.
    removed = _wipe_markdown(CONTENT)
    if removed:
        print(f"removed {removed} stale .md file{'s' if removed != 1 else ''}")

    _check_image_settings()
    copied = 0
    for p in posts:
        conv = _Converter(p, vault, files, links)
        body = conv.convert(p["body"])
        cover = conv.cover_url(p["cover"]) if p["cover"] else None
        copied += conv.copied
        conv.prune()

        header = [
            f"Title: {p['title']}",
            f"Date: {p['date']}",
            f"Slug: {p['slug']}",
            "Status: published",
        ]
        if cover:
            header.append(f"Cover: {cover}")
        CONTENT.mkdir(parents=True, exist_ok=True)
        out = CONTENT / f"{p['slug']}.md"
        out.write_text("\n".join(header) + "\n\n" + body.lstrip("\n"), encoding="utf-8")
        print(f"  wrote {out.relative_to(REPO)}")
        for w in conv.warnings:
            print(f"    warning: {w}", file=sys.stderr)

    _cleanup_orphan_images(set(by_slug))
    print(f"\nwrote {len(posts)} post{'s' if len(posts) != 1 else ''} ({copied} file{'s' if copied != 1 else ''} copied)")


# --- discovery ---------------------------------------------------------------

def _collect_posts(notes_dir, tag):
    posts = []
    for path in sorted(notes_dir.rglob("*.md")):
        if any(part.startswith(".") for part in path.relative_to(notes_dir).parts):
            continue
        fm, body = _split_frontmatter(path)
        if not _has_tag(fm.get("tags"), tag):
            continue
        title = str(fm.get("title") or path.stem).strip()
        posts.append({
            "path": path,
            "title": title,
            "date": _post_date(fm.get("date"), path),
            "slug": str(fm.get("slug") or "").strip() or _slugify(title),
            "cover": fm.get("cover"),
            "body": body,
        })
    return posts


def _split_frontmatter(path):
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return {}, text
    m = re.match(r"---\r?\n(.*?)\r?\n---[ \t]*(\r?\n|$)", text, re.S)
    if not m:
        return {}, text
    try:
        fm = yaml.safe_load(m.group(1)) or {}
    except yaml.YAMLError as e:
        raise BridgeError(f"invalid YAML frontmatter in {path}: {e}") from e
    return (fm if isinstance(fm, dict) else {}), text[m.end():]


def _has_tag(tags, tag):
    if tags is None:
        return False
    if isinstance(tags, str):
        tags = re.split(r"[,\s]+", tags)
    return any(str(t).lstrip("#").strip() == tag for t in tags if t is not None)


def _post_date(value, path):
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if value:
        return str(value).strip()[:10]
    return datetime.fromtimestamp(path.stat().st_mtime).date().isoformat()


def _index_vault(vault):
    """Map lowercase filename (and name without extension) → paths, like Obsidian's resolver."""
    index = {}
    for root, dirs, names in os.walk(vault):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for n in names:
            p = Path(root) / n
            index.setdefault(n.lower(), []).append(p)
            if p.suffix == ".md":
                index.setdefault(p.stem.lower(), []).append(p)
    return index


# --- conversion --------------------------------------------------------------

class _Converter:
    def __init__(self, post, vault, files, links):
        self.post = post
        self.slug = post["slug"]
        self.vault = vault
        self.files = files
        self.links = links
        self.copied = 0
        self.warnings = []
        self._names = {}  # source path (or (drawing, ref)) → served filename

    def convert(self, body):
        out, chunk, in_fence = [], [], None
        for line in body.splitlines(keepends=True):
            m = FENCE_RE.match(line)
            if in_fence is None and m:
                out.append(self._convert_text("".join(chunk)))
                chunk, in_fence = [], m.group(1)
                out.append(line)
            elif in_fence is not None:
                out.append(line)
                if line.strip().startswith(in_fence):
                    in_fence = None
            else:
                chunk.append(line)
        out.append(self._convert_text("".join(chunk)))
        text = re.sub(r"\n{3,}", "\n\n", "".join(out))
        return _strip_heading_numbers(_separate_lists(text))

    def _convert_text(self, text):
        text = COMMENT_RE.sub("", text)
        # Leave inline code alone: convert only the spans between code spans.
        parts, last = [], 0
        for m in INLINE_CODE_RE.finditer(text):
            parts.append(self._convert_span(text[last:m.start()]))
            parts.append(m.group(0))
            last = m.end()
        parts.append(self._convert_span(text[last:]))
        return "".join(parts)

    def _convert_span(self, text):
        text = EMBED_RE.sub(self._embed, text)
        text = WIKILINK_RE.sub(self._wikilink, text)
        text = MD_IMAGE_RE.sub(self._md_image, text)
        return text

    def _embed(self, m):
        target, *opts = m.group(1).split("|")
        name, _, ref = target.partition("#")
        opts = [o.strip() for o in opts]
        caption = next((o for o in reversed(opts) if not SIZE_RE.match(o)), "")
        width = next((o.split("x")[0] for o in opts if SIZE_RE.match(o)), None)
        size = f'{{: width="{width}" }}' if width else ""
        src = self._resolve(name.strip())
        if src is None:
            self.warnings.append(f"embed not found: ![[{m.group(1)}]]")
            return ""
        if src.suffix.lower() in IMAGE_EXTS:
            return f"![{caption}]({self._publish(src)}){size}"
        if src.suffix == ".md":
            fm, _ = _split_frontmatter(src)
            if excalidraw.is_drawing(src, fm):
                url = self._publish_drawing(src, ref.strip())
                return f"![{caption}]({url}){size}" if url else ""
            self.warnings.append(f"note embeds are not supported (dropped): ![[{m.group(1)}]]")
            return ""
        return f"[{caption or src.name}]({self._publish(src)})"

    def _wikilink(self, m):
        target, _, alias = m.group(1).partition("|")
        name, _, heading = target.partition("#")
        text = alias.strip() or (name.strip() or heading.strip())
        slug = self.links.get(Path(name.strip()).stem.lower()) if name.strip() else self.slug
        if slug is None:
            return text  # unpublished note: keep the words, drop the link
        heading = HEADING_NUMBER_RE.sub("", heading.strip())  # numbers are stripped from headings
        anchor = f"#{_slugify(heading)}" if heading and not heading.startswith("^") else ""
        if slug == self.slug and anchor:
            return f"[{text}]({anchor})"
        return f"[{text}]({{filename}}/{slug}.md{anchor})"

    def _md_image(self, m):
        alt, url = m.group(1), m.group(2)
        if re.match(r"^[a-z]+:", url, re.I) or url.startswith(("/", "{")):
            return m.group(0)
        from urllib.parse import unquote
        rel = unquote(url)
        src = (self.post["path"].parent / rel)
        if not src.is_file():
            src = self.vault / rel
        if not src.is_file():
            src = self._resolve(Path(rel).name)
        if src is None or not src.is_file():
            self.warnings.append(f"image not found: {url}")
            return ""
        return f"![{alt}]({self._publish(src)})"

    def cover_url(self, cover):
        cover = str(cover).strip()
        if re.match(r"^https?://", cover):
            return cover
        name = cover.strip("[]!").split("|")[0].strip()
        src = self._resolve(name)
        if src is None:
            self.warnings.append(f"cover not found: {cover}")
            return None
        # Cover is used as a plain relative URL by the theme, not through {static}.
        return self._publish(src).removeprefix("{static}/")

    def prune(self):
        """Drop files in this post's image dir that the post no longer references."""
        d = IMAGES / self.slug
        if not d.is_dir():
            return
        live = set(self._names.values())
        for f in d.iterdir():
            if f.is_file() and f.name not in live:
                f.unlink()
        if not any(d.iterdir()):
            d.rmdir()

    def _resolve(self, name):
        candidates = self.files.get(name.lower()) or self.files.get(Path(name).name.lower())
        if not candidates:
            return None
        # Obsidian prefers a match closest to the linking note.
        here = self.post["path"].parent
        return min(candidates, key=lambda p: (here not in p.parents, len(p.parts)))

    def _publish_drawing(self, src, ref):
        """Render an Excalidraw drawing (or one frame/group/area of it) to SVG."""
        key = (src, ref)
        if key not in self._names:
            try:
                scene, embedded = excalidraw.load_scene(src.read_text(encoding="utf-8"))
                svg = excalidraw.render_svg(scene, embedded, ref, self._resolve)
            except (excalidraw.DrawingError, ValueError, KeyError) as e:
                self.warnings.append(f"drawing '{src.stem}#{ref}' not rendered: {e}")
                return None
            stem = _slugify(src.stem.removesuffix(".excalidraw"))
            suffix = "-" + _slugify(ref.lstrip("^").partition("=")[2]) if ref else ""
            dest = IMAGES / self.slug / f"{stem}{suffix}.svg"
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists() or dest.read_text(encoding="utf-8") != svg:
                dest.write_text(svg, encoding="utf-8")
                self.copied += 1
            self._names[key] = dest.name
        return f"{{static}}/images/{self.slug}/{self._names[key]}"

    def _publish(self, src):
        if src not in self._names:
            dest_dir = IMAGES / self.slug
            dest_dir.mkdir(parents=True, exist_ok=True)
            dest = dest_dir / _safe_filename(src.name)
            if src.suffix.lower() in RESIZABLE:
                dest, written = _publish_image(src, dest)
            else:
                written = _stale(src, dest)
                if written:
                    shutil.copy2(src, dest)
            self.copied += written
            self._names[src] = dest.name
        return f"{{static}}/images/{self.slug}/{self._names[src]}"


# --- lists -------------------------------------------------------------------

LIST_ITEM_RE = re.compile(r"^[ \t]*(?:[-*+]|\d+[.)])[ \t]+")
NOT_PARAGRAPH_RE = re.compile(r"^[ \t]*(?:#|>|\||\{:)")


def _separate_lists(text):
    """Let a list start right under a paragraph line, as Obsidian allows.

    Python-Markdown needs a blank line before a list, otherwise the items are
    folded into the paragraph text. Insert it, and tag the paragraph with
    `.lead-in` so the theme keeps it visually attached to its list.
    """
    out, fence, prev, in_list = [], None, "", False
    for line in text.split("\n"):
        m = FENCE_RE.match(line)
        if fence is not None:
            if line.strip().startswith(fence):
                fence = None
        elif m:
            fence, in_list = m.group(1), False
        elif LIST_ITEM_RE.match(line):
            if prev.strip() and not in_list and not NOT_PARAGRAPH_RE.match(prev):
                out += ["{: .lead-in }", ""]
            in_list = True
        elif not line.strip():
            in_list = False
        out.append(line)
        prev = line
    return "\n".join(out)


# --- headings ----------------------------------------------------------------

HEADING_RE = re.compile(r"^(#{1,6})[ \t]+(.*)$")
HEADING_NUMBER_RE = re.compile(r"^(\d+(?:\.\d+)*)\.?[ \t]+(?=\S)")


def _strip_heading_numbers(text):
    """Drop numbers baked into headings by Obsidian's auto-numbering ("# 3.1 Foo" → "# Foo").

    The theme numbers headings itself. Only applied when the note is clearly
    auto-numbered: every heading has a number prefix and the first one is "1",
    so a lone heading like "# 2024 review" is left alone.
    """
    lines = text.split("\n")
    headings, fence = [], None
    for i, line in enumerate(lines):
        m = FENCE_RE.match(line)
        if fence is None and m:
            fence = m.group(1)
        elif fence is not None:
            if line.strip().startswith(fence):
                fence = None
        elif (h := HEADING_RE.match(line)):
            headings.append((i, h))
    numbers = [HEADING_NUMBER_RE.match(h.group(2)) for _, h in headings]
    if not numbers or not all(numbers) or numbers[0].group(1) != "1":
        return text
    for (i, h), n in zip(headings, numbers):
        lines[i] = f"{h.group(1)} {h.group(2)[n.end():]}"
    return "\n".join(lines)


# --- images ------------------------------------------------------------------

def _stale(src, dest):
    """True if dest is missing or wasn't produced from the current src (mtimes are synced)."""
    return not dest.exists() or dest.stat().st_mtime_ns != src.stat().st_mtime_ns


def _has_transparency(im):
    """True if any pixel is actually transparent (screenshots often carry an opaque alpha channel)."""
    if im.mode == "P" and "transparency" in im.info:
        im = im.convert("RGBA")
    if "A" not in im.getbands():
        return False
    return im.getchannel("A").getextrema()[0] < 255


def _check_image_settings():
    """Force re-encoding of every image when the processing settings change."""
    stamp = CONTENT / ".image-settings"
    current = f"v1 edge={MAX_EDGE} q={JPEG_QUALITY} png2jpg={PNG_TO_JPEG_BYTES}"
    if stamp.exists() and stamp.read_text().strip() == current:
        return
    if IMAGES.exists():
        shutil.rmtree(IMAGES)
        print("image settings changed: re-encoding all images")
    CONTENT.mkdir(parents=True, exist_ok=True)
    stamp.write_text(current + "\n")


def _publish_image(src, dest):
    """Write a web-sized copy of a raster image. Returns (dest path, written?).

    Applies EXIF rotation, then drops all metadata (EXIF/GPS), fits the image
    within MAX_EDGE px, and re-encodes opaque PNGs over PNG_TO_JPEG_BYTES as
    JPEG (photos pasted as PNG are otherwise huge).
    """
    with Image.open(src) as im:
        has_alpha = _has_transparency(im)
        as_jpeg = dest.suffix == ".png" and not has_alpha and src.stat().st_size > PNG_TO_JPEG_BYTES
        if as_jpeg:
            dest = dest.with_suffix(".jpg")
        if not _stale(src, dest):
            return dest, False
        im = ImageOps.exif_transpose(im)
        im.thumbnail((MAX_EDGE, MAX_EDGE), Image.Resampling.LANCZOS)
        if dest.suffix in (".jpg", ".jpeg"):
            im.convert("RGB").save(dest, "JPEG", quality=JPEG_QUALITY, optimize=True, progressive=True)
        elif dest.suffix == ".webp":
            im.save(dest, "WEBP", quality=JPEG_QUALITY)
        else:
            im.save(dest, "PNG", optimize=True)
    st = src.stat()
    os.utime(dest, ns=(st.st_atime_ns, st.st_mtime_ns))
    return dest, True


# --- housekeeping ------------------------------------------------------------

def _wipe_markdown(content_dir):
    if not content_dir.exists():
        return 0
    n = 0
    for p in content_dir.glob("*.md"):
        p.unlink()
        n += 1
    return n


def _cleanup_orphan_images(live_slugs):
    if not IMAGES.exists():
        return
    removed = 0
    for d in IMAGES.iterdir():
        if d.is_dir() and d.name not in live_slugs:
            shutil.rmtree(d)
            removed += 1
    if removed:
        print(f"removed {removed} orphan image dir{'s' if removed != 1 else ''}")


def _safe_filename(name):
    stem, ext = os.path.splitext(name)
    return f"{_slugify(stem)}{ext.lower()}"


def _slugify(s):
    s = unicodedata.normalize("NFKD", s.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s[:80] or "untitled"


def _load_dotenv(path):
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError:
        return
    for line in raw.splitlines():
        m = re.match(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$", line)
        if not m:
            continue
        value = m.group(2)
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        os.environ.setdefault(m.group(1), value)


if __name__ == "__main__":
    main()
