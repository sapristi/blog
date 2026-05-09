# Image Gallery and Lightbox Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Group consecutive markdown images into a side-by-side grid at build time, promote captions into `<figcaption>`, and add a vanilla-JS lightbox for click-to-zoom.

**Architecture:** A Pelican plugin (`image_gallery`) walks each article's rendered HTML with BeautifulSoup, finds runs of image-only paragraphs, and rewrites them as `<figure>` elements wrapped in `<div class="gallery gallery-N">`. CSS provides the grid layout; a small vanilla-JS lightbox attaches click handlers to figures. The Notion bridge is patched so absent captions yield empty `alt` attributes (instead of the literal string `"image"`), and the existing committed article is fixed in place to match.

**Tech Stack:** Pelican 4.12, Python 3 + beautifulsoup4 (`html.parser`), vanilla CSS Grid, vanilla JavaScript (no bundler), Node.js for the Notion bridge.

**Reference spec:** `docs/superpowers/specs/2026-05-09-image-gallery-design.md`

**Working directory convention:** all commands assume the repo root `/home/sapristi/dev/blog` unless prefixed with `cd site`. The Pelican CLI lives at `.venv/bin/pelican`.

---

## File Structure

Files created or modified by this plan:

| Path | Status | Responsibility |
|------|--------|----------------|
| `requirements.txt` | **new** | Declare Python deps (`pelican`, `beautifulsoup4`) |
| `notion-bridge/fetch.mjs` | modify | Drop the `"image"` fallback in image alt |
| `site/content/autre-etagere-autre-style.md` | modify | Replace pre-existing `![image](...)` with `![](…)` so the plugin treats them as uncaptioned |
| `site/pelicanconf.py` | modify | Register the `image_gallery` plugin |
| `site/plugins/image_gallery.py` | **new** | Pelican plugin: group images, promote captions to `<figcaption>` |
| `site/theme/static/css/main.css` | modify | Append gallery + lightbox CSS rules |
| `site/theme/static/js/lightbox.js` | **new** | Vanilla-JS lightbox with keyboard nav |
| `site/theme/templates/base.html` | modify | Load `lightbox.js` with `defer` |

The plugin file is the only piece with non-trivial logic. CSS and JS are presentation. Each task produces a self-contained, testable change.

---

## Task 1: Declare Python dependencies

**Files:**
- Create: `requirements.txt`

- [ ] **Step 1: Create `requirements.txt`**

```text
pelican==4.12.0
beautifulsoup4>=4.12
```

- [ ] **Step 2: Install the new dependency into the existing venv**

Run:

```bash
.venv/bin/pip install -r requirements.txt
```

Expected: `pelican` is already satisfied; `beautifulsoup4` (and `soupsieve`) install. Final line ends with `Successfully installed beautifulsoup4-...`.

- [ ] **Step 3: Verify the import works**

Run:

```bash
.venv/bin/python -c "from bs4 import BeautifulSoup; print(BeautifulSoup('<p>x</p>', 'html.parser').p.text)"
```

Expected output: `x`

- [ ] **Step 4: Commit**

```bash
git add requirements.txt
git commit -m "Add requirements.txt with pelican and beautifulsoup4"
```

---

## Task 2: Notion-bridge caption fix and existing-content patch

The bridge currently writes `![image](url)` when a Notion image has no caption. Drop the `"image"` fallback so future fetches produce empty alt. The committed article (`autre-etagere-autre-style.md`) already contains many `![image](...)` lines from before the fix — patch them in place so the plugin doesn't generate `<figcaption>image</figcaption>` for every uncaptioned photo.

**Files:**
- Modify: `notion-bridge/fetch.mjs`
- Modify: `site/content/autre-etagere-autre-style.md`

- [ ] **Step 1: Locate the line to change**

Run:

```bash
grep -n 'caption || "image"' notion-bridge/fetch.mjs
```

Expected: one match around line 21 (the value depends on local edits, but exactly one line should match).

- [ ] **Step 2: Edit `notion-bridge/fetch.mjs`**

Replace this single line:

```js
  const alt = caption || "image";
```

with:

```js
  const alt = caption;
```

- [ ] **Step 3: Verify the fix**

Run:

```bash
grep -n 'const alt' notion-bridge/fetch.mjs
```

Expected: `  const alt = caption;` (no `|| "image"` anywhere).

- [ ] **Step 4: Patch the existing committed markdown**

Run:

```bash
sed -i 's/!\[image\](/![](/g' site/content/autre-etagere-autre-style.md
```

- [ ] **Step 5: Verify the patch**

Run:

```bash
grep -c '!\[image\](' site/content/autre-etagere-autre-style.md
grep -c '!\[\](' site/content/autre-etagere-autre-style.md
```

Expected: first command prints `0`, second prints a number ≥ 10 (the previously-`![image]` lines became `![]`).

- [ ] **Step 6: Commit**

```bash
git add notion-bridge/fetch.mjs site/content/autre-etagere-autre-style.md
git commit -m "Fix notion-bridge alt fallback and clean up existing article

Empty captions now yield empty alt instead of the literal 'image',
matching the new figcaption-promotion rule in the upcoming plugin."
```

---

## Task 3: Pelican `image_gallery` plugin

The plugin runs on `content_object_init` and rewrites `article._content`. Detection: a paragraph whose only meaningful child is an `<img>`. Behaviour: run length 1 → standalone `<figure>` (with optional `<figcaption>`), run length 2+ → `<div class="gallery gallery-N">` with one `<figure>` per image. The CSS (next task) bins `N` into `gallery-2`, `gallery-3`, `gallery-4`, and `gallery-many` (5+).

**Files:**
- Create: `site/plugins/image_gallery.py`
- Modify: `site/pelicanconf.py`

- [ ] **Step 1: Create the plugin file `site/plugins/image_gallery.py`**

```python
"""Group consecutive image-only paragraphs into a gallery.

Runs on Pelican's ``content_object_init`` signal, after Markdown rendering.
For each article:
- A paragraph is a *gallery candidate* if its only meaningful child is
  an ``<img>`` (whitespace text and ``<br>`` are ignored).
- A run of one such paragraph is replaced with a ``<figure>``.
- A run of two or more becomes ``<div class="gallery gallery-N">``
  containing one ``<figure>`` per image, where ``N`` is bucketed into
  ``2``, ``3``, ``4``, or ``many`` (for 5+).
- Non-empty ``alt`` text is promoted into ``<figcaption>``.
"""

import logging

from bs4 import BeautifulSoup
from pelican import signals

logger = logging.getLogger(__name__)


def _is_whitespace(node):
    return isinstance(node, str) and node.strip() == ""


def _is_image_only_p(node):
    if getattr(node, "name", None) != "p":
        return False
    meaningful = [
        c for c in node.contents
        if not _is_whitespace(c) and getattr(c, "name", None) != "br"
    ]
    return len(meaningful) == 1 and getattr(meaningful[0], "name", None) == "img"


def _img_in(p):
    for c in p.contents:
        if getattr(c, "name", None) == "img":
            return c
    return None


def _build_figure(soup, img):
    figure = soup.new_tag("figure")
    new_img = soup.new_tag("img")
    for k, v in img.attrs.items():
        new_img[k] = v
    figure.append(new_img)
    alt = (img.get("alt") or "").strip()
    if alt:
        cap = soup.new_tag("figcaption")
        cap.string = alt
        figure.append(cap)
    return figure


def _gallery_class(n):
    if n == 2:
        return "gallery-2"
    if n == 3:
        return "gallery-3"
    if n == 4:
        return "gallery-4"
    return "gallery-many"


def _collect_runs(top_level_nodes):
    """Return a list of runs; each run is a list of <p> elements."""
    runs = []
    current = []
    for node in top_level_nodes:
        if _is_image_only_p(node):
            current.append(node)
        elif _is_whitespace(node):
            # Whitespace strings between candidates do not break a run.
            continue
        else:
            if current:
                runs.append(current)
                current = []
    if current:
        runs.append(current)
    return runs


def _apply_run(soup, run):
    n = len(run)
    if n == 1:
        figure = _build_figure(soup, _img_in(run[0]))
        run[0].replace_with(figure)
        return
    gallery = soup.new_tag("div")
    gallery["class"] = ["gallery", _gallery_class(n)]
    for p in run:
        gallery.append(_build_figure(soup, _img_in(p)))
    run[0].replace_with(gallery)
    for p in run[1:]:
        p.decompose()


def _transform(content):
    if not content:
        return content
    try:
        soup = BeautifulSoup(content, "html.parser")
    except Exception as exc:  # noqa: BLE001 - want to log and continue
        logger.warning("image_gallery: parse failed: %s", exc)
        return content
    runs = _collect_runs(list(soup.children))
    for run in runs:
        _apply_run(soup, run)
    return str(soup)


def process_article(article):
    content = getattr(article, "_content", None)
    if content is None:
        return
    article._content = _transform(content)


def register():
    signals.content_object_init.connect(process_article)
```

- [ ] **Step 2: Edit `site/pelicanconf.py` to register the plugin**

The current file ends after the `MARKDOWN = {...}` block. Add these lines at the bottom of the file:

```python

PLUGIN_PATHS = ["plugins"]
PLUGINS = ["image_gallery"]
```

After editing, `pelicanconf.py` should look like this (showing only the relevant tail):

```python
MARKDOWN = {
    "extension_configs": {
        "markdown.extensions.codehilite": {"css_class": "highlight"},
        "markdown.extensions.extra": {},
        "markdown.extensions.meta": {},
    },
    "output_format": "html5",
}

PLUGIN_PATHS = ["plugins"]
PLUGINS = ["image_gallery"]
```

- [ ] **Step 3: Build the site and verify the plugin loads**

Run:

```bash
cd site && ../.venv/bin/pelican content -o output -s pelicanconf.py
cd ..
```

Expected: build completes with `Done: Processed N articles, ...`. No `ImportError` or `ModuleNotFoundError`.

- [ ] **Step 4: Verify gallery markup appears in generated HTML**

Run:

```bash
grep -c 'class="gallery gallery-2"' site/output/autre-etagere-autre-style.html
grep -c 'class="gallery gallery-3"' site/output/autre-etagere-autre-style.html
grep -c 'class="gallery gallery-4"' site/output/autre-etagere-autre-style.html
```

Expected: at least one `gallery-4` (the four planning images), and several `gallery-2` (the recurring image pairs). `gallery-3` count may be `0` for this article — that's fine.

- [ ] **Step 5: Verify standalone `<figure>` with `<figcaption>` exists**

Run:

```bash
grep -A1 '<figure>' site/output/autre-etagere-autre-style.html | grep -c '<figcaption>'
```

Expected: a positive number (single captioned images such as "Je dirais même, ça tient !" become standalone figures with captions).

- [ ] **Step 6: Verify uncaptioned images do NOT emit empty figcaptions**

Run:

```bash
grep -c '<figcaption></figcaption>' site/output/autre-etagere-autre-style.html
grep -c '<figcaption>image</figcaption>' site/output/autre-etagere-autre-style.html
```

Expected: both commands print `0`.

- [ ] **Step 7: Commit**

```bash
git add site/plugins/image_gallery.py site/pelicanconf.py
git commit -m "Add image_gallery Pelican plugin

Groups runs of image-only paragraphs into <div class='gallery gallery-N'>
and promotes non-empty alt text into <figcaption>."
```

---

## Task 4: Gallery and lightbox CSS

Append the gallery layout and lightbox styles to `main.css`. The existing `.post-body figure` / `figcaption` rules at lines 220–229 are reused — only new rules are added.

**Files:**
- Modify: `site/theme/static/css/main.css`

- [ ] **Step 1: Append the new rules to `site/theme/static/css/main.css`**

Add the following block at the end of the file (after the existing `.site-footer` rule):

```css

/* ===== Image galleries ===== */
.gallery {
  display: grid;
  gap: 0.6rem;
  margin: 1.8rem 0;
}
.gallery-2 { grid-template-columns: 1fr 1fr; }
.gallery-3 { grid-template-columns: 1fr 1fr 1fr; }
.gallery-4 { grid-template-columns: 1fr 1fr; }       /* 2x2 */
.gallery-many { grid-template-columns: 1fr 1fr 1fr; } /* 5+ flows into more rows */

.gallery figure { margin: 0; }
.gallery img {
  width: 100%;
  aspect-ratio: 4 / 3;
  object-fit: cover;
  display: block;
  border-radius: 2px;
}
/* .gallery figcaption inherits styling from the existing .post-body figcaption rule */

@media (max-width: 560px) {
  .gallery-2,
  .gallery-3,
  .gallery-4,
  .gallery-many {
    grid-template-columns: 1fr;
  }
}

/* Click affordance on every figure (standalone and in galleries) */
.post-body figure { cursor: zoom-in; }
.post-body figure img { transition: transform 0.2s ease; }
.post-body figure:hover img { transform: scale(1.02); }
@media (prefers-reduced-motion: reduce) {
  .post-body figure img { transition: none; }
  .post-body figure:hover img { transform: none; }
}

/* ===== Lightbox ===== */
.lightbox {
  position: fixed;
  inset: 0;
  display: none;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  background: rgba(0, 0, 0, 0.92);
  z-index: 1000;
  padding: 2rem;
  opacity: 0;
  transition: opacity 0.15s ease;
}
.lightbox.is-open { opacity: 1; }
@media (prefers-reduced-motion: reduce) {
  .lightbox { transition: none; }
}
.lightbox img {
  max-width: 100%;
  max-height: 80vh;
  object-fit: contain;
  border-radius: 2px;
}
.lightbox figcaption {
  color: #ddd;
  font-family: var(--font-ui);
  font-size: 0.85rem;
  margin-top: 1rem;
  text-align: center;
  font-style: italic;
  max-width: 48rem;
}
.lightbox-close,
.lightbox-prev,
.lightbox-next {
  position: absolute;
  background: transparent;
  border: 0;
  color: #fff;
  cursor: pointer;
  font-size: 1.6rem;
  padding: 0.6rem 0.9rem;
  opacity: 0.8;
  font-family: var(--font-ui);
}
.lightbox-close { top: 0.5rem; right: 0.8rem; }
.lightbox-prev  { left: 0.5rem;  top: 50%; transform: translateY(-50%); }
.lightbox-next  { right: 0.5rem; top: 50%; transform: translateY(-50%); }
.lightbox-close:hover,
.lightbox-prev:hover,
.lightbox-next:hover { opacity: 1; }
```

Note: `.lightbox` is set to `display: none` by default; the JS in Task 5 toggles it to `display: flex` when opening. This avoids a flash on page load before the JS attaches.

- [ ] **Step 2: Rebuild and verify the CSS file is copied to output**

Run:

```bash
cd site && ../.venv/bin/pelican content -o output -s pelicanconf.py
cd ..
grep -c '\.gallery-2 ' site/output/theme/css/main.css
```

Expected: build succeeds. The grep prints `1` (the new rule reached the output theme).

- [ ] **Step 3: Visual check — open the article in a browser**

Run a tiny static server in the background and load the article:

```bash
cd site/output && python3 -m http.server 8765 &
sleep 1
echo "Open http://localhost:8765/autre-etagere-autre-style.html in a browser"
```

Confirm visually:
- The four planning images render as a 2×2 grid (not four stacked full-width images).
- Image pairs render side-by-side at the same height (4:3 crop).
- Single captioned images remain full-width.
- Hover on any image: cursor becomes `zoom-in` and image scales subtly.
- Resize the window narrower than ~560px: galleries collapse to a single column.

When done, kill the server:

```bash
pkill -f "http.server 8765" || true
```

- [ ] **Step 4: Commit**

```bash
git add site/theme/static/css/main.css
git commit -m "Add gallery grid and lightbox styles"
```

---

## Task 5: Lightbox JavaScript and base template wiring

**Files:**
- Create: `site/theme/static/js/lightbox.js`
- Modify: `site/theme/templates/base.html`

- [ ] **Step 1: Create `site/theme/static/js/lightbox.js`**

```javascript
(() => {
  const figures = Array.from(document.querySelectorAll('.post-body figure'));
  if (!figures.length) return;

  // Group figures: figures inside the same .gallery share a group;
  // standalone figures are their own group of 1.
  const groups = new Map();
  for (const fig of figures) {
    const key = fig.closest('.gallery') || fig;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(fig);
  }

  let overlay = null;
  let currentGroup = null;
  let currentIndex = 0;

  function buildOverlay() {
    overlay = document.createElement('div');
    overlay.className = 'lightbox';
    overlay.innerHTML =
      '<button class="lightbox-close" aria-label="Close">×</button>' +
      '<button class="lightbox-prev" aria-label="Previous">‹</button>' +
      '<button class="lightbox-next" aria-label="Next">›</button>' +
      '<img alt="">' +
      '<figcaption></figcaption>';
    document.body.appendChild(overlay);

    overlay.addEventListener('click', (e) => {
      if (e.target === overlay) close();
    });
    overlay.querySelector('.lightbox-close').addEventListener('click', close);
    overlay.querySelector('.lightbox-prev').addEventListener('click', () => navigate(-1));
    overlay.querySelector('.lightbox-next').addEventListener('click', () => navigate(1));
  }

  function open(group, index) {
    if (!overlay) buildOverlay();
    currentGroup = group;
    currentIndex = index;
    render();
    overlay.style.display = 'flex';
    requestAnimationFrame(() => overlay.classList.add('is-open'));
    document.addEventListener('keydown', onKey);
  }

  function close() {
    if (!overlay) return;
    overlay.classList.remove('is-open');
    overlay.style.display = 'none';
    document.removeEventListener('keydown', onKey);
  }

  function navigate(delta) {
    if (!currentGroup || currentGroup.length <= 1) return;
    currentIndex = (currentIndex + delta + currentGroup.length) % currentGroup.length;
    render();
  }

  function render() {
    const fig = currentGroup[currentIndex];
    const sourceImg = fig.querySelector('img');
    const sourceCap = fig.querySelector('figcaption');
    const ovImg = overlay.querySelector('img');
    const ovCap = overlay.querySelector('figcaption');

    ovImg.src = sourceImg.src;
    ovImg.alt = sourceImg.alt || '';
    if (sourceCap && sourceCap.textContent.trim()) {
      ovCap.textContent = sourceCap.textContent;
      ovCap.style.display = '';
    } else {
      ovCap.textContent = '';
      ovCap.style.display = 'none';
    }
    const single = currentGroup.length <= 1;
    overlay.querySelector('.lightbox-prev').style.display = single ? 'none' : '';
    overlay.querySelector('.lightbox-next').style.display = single ? 'none' : '';
  }

  function onKey(e) {
    if (e.key === 'Escape') close();
    else if (e.key === 'ArrowLeft') navigate(-1);
    else if (e.key === 'ArrowRight') navigate(1);
  }

  for (const [, group] of groups) {
    group.forEach((fig, idx) => {
      fig.addEventListener('click', () => open(group, idx));
    });
  }
})();
```

- [ ] **Step 2: Wire the script into `site/theme/templates/base.html`**

Find this line (currently in the `<head>`):

```html
  <link rel="stylesheet" href="{{ SITEURL }}/theme/css/main.css">
```

Add this line immediately after it:

```html
  <script defer src="{{ SITEURL }}/theme/js/lightbox.js"></script>
```

The resulting `<head>` excerpt should look like:

```html
  <link rel="stylesheet" href="{{ SITEURL }}/theme/css/main.css">
  <script defer src="{{ SITEURL }}/theme/js/lightbox.js"></script>
  {% if FEED_ALL_ATOM %}
```

- [ ] **Step 3: Rebuild and verify the JS file is copied to output**

Run:

```bash
cd site && ../.venv/bin/pelican content -o output -s pelicanconf.py
cd ..
test -f site/output/theme/js/lightbox.js && echo "JS present"
grep -c 'theme/js/lightbox.js' site/output/autre-etagere-autre-style.html
```

Expected: prints `JS present`, then `1` (the script tag rendered into the article page).

- [ ] **Step 4: Visual + interaction check**

Run:

```bash
cd site/output && python3 -m http.server 8765 &
sleep 1
echo "Open http://localhost:8765/autre-etagere-autre-style.html in a browser"
```

In the browser, confirm:
- Click any image in any gallery → overlay opens, full-size image visible, caption shown beneath it (when the source image had one).
- Click the next-arrow button (or press `ArrowRight`) → cycles to the next image in the gallery.
- Press `ArrowLeft` → cycles backwards.
- Click a standalone (non-gallery) figure → overlay opens; prev/next buttons are hidden.
- Press `Escape` → overlay closes.
- Click the dark backdrop (not the image) → overlay closes.
- Click the `×` button → overlay closes.
- DevTools → Rendering → Emulate `prefers-reduced-motion: reduce` → reload → no fade transition; hover scaling is also disabled.

When done:

```bash
pkill -f "http.server 8765" || true
```

- [ ] **Step 5: Commit**

```bash
git add site/theme/static/js/lightbox.js site/theme/templates/base.html
git commit -m "Add vanilla-JS lightbox with keyboard navigation"
```

---

## Task 6: Final end-to-end verification

A clean rebuild from scratch followed by the full smoke test from the spec. No code changes; this task locks in that the integrated result is correct.

**Files:** none

- [ ] **Step 1: Clean and rebuild the output directory**

Run:

```bash
rm -rf site/output
cd site && ../.venv/bin/pelican content -o output -s pelicanconf.py
cd ..
```

Expected: build completes cleanly with no warnings about the `image_gallery` plugin.

- [ ] **Step 2: Run the spec's verification grep set**

Run:

```bash
echo "=== gallery-2 ===" ; grep -c 'class="gallery gallery-2"' site/output/autre-etagere-autre-style.html
echo "=== gallery-4 ===" ; grep -c 'class="gallery gallery-4"' site/output/autre-etagere-autre-style.html
echo "=== empty figcaptions (should be 0) ===" ; grep -c '<figcaption></figcaption>' site/output/autre-etagere-autre-style.html
echo "=== literal 'image' figcaptions (should be 0) ===" ; grep -c '<figcaption>image</figcaption>' site/output/autre-etagere-autre-style.html
echo "=== lightbox JS reference ===" ; grep -c 'theme/js/lightbox.js' site/output/autre-etagere-autre-style.html
echo "=== lightbox CSS rule ===" ; grep -c '^\.lightbox ' site/output/theme/css/main.css
```

Expected: positive counts for `gallery-2`, `gallery-4`, lightbox JS reference, and lightbox CSS rule. Both "should be 0" lines print `0`.

- [ ] **Step 3: Manual browser pass**

Run:

```bash
cd site/output && python3 -m http.server 8765 &
sleep 1
echo "Open http://localhost:8765/autre-etagere-autre-style.html in a browser"
```

Walk through every check from `docs/superpowers/specs/2026-05-09-image-gallery-design.md` "Testing plan" section (manual verification on the existing article, items 1–4).

When done:

```bash
pkill -f "http.server 8765" || true
```

- [ ] **Step 4: Commit**

If any drift was discovered and fixed during steps 1–3, commit it. Otherwise note that no commit is needed:

```bash
git status   # should be clean if all earlier tasks landed correctly
```

If clean, the implementation is complete and there's nothing to commit. If not, commit the fixes with an appropriate message before declaring done.
