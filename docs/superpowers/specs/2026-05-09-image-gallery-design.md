# Image gallery and lightbox

## Goal

Improve how multiple images are displayed in articles. Today every image renders as a standalone full-width block, even when the source has several images in a row. Process posts (e.g. `autre-etagere-autre-style`) end up vertically long and slow to scan.

The fix: detect runs of consecutive images, render them as a side-by-side grid, and let readers click any image to view it full size in a lightbox.

## Scope

In scope:

- Group consecutive markdown images into a `<div class="gallery">` at build time.
- Promote per-image captions (when present) into `<figcaption>` elements.
- Add a vanilla-JS lightbox with keyboard navigation.
- Fix the Notion bridge so an absent caption produces an empty `alt`, not the literal string `"image"`.

Out of scope:

- Lazy loading, responsive `srcset`, or image processing/resizing.
- Masonry layouts or arbitrary aspect-ratio packing.
- Carousels (rejected during brainstorming).
- Captioning conventions other than what Notion already supplies.

## Architecture

### Where the transform happens

A new Pelican plugin runs on the `content_object_init` signal, after Markdown rendering. It uses BeautifulSoup with the stdlib `html.parser` backend to walk `article._content` and rewrite image runs.

`beautifulsoup4` is not currently installed; this spec adds it as a runtime dependency. The site has no `requirements.txt` today, so the plugin is documented to require `pip install beautifulsoup4` and a one-line `requirements.txt` is added at the repo root listing both `pelican` and `beautifulsoup4` so the dependency is explicit.

This keeps Markdown source files clean and portable. The Notion bridge writes plain `![alt](url)` and stays unaware of presentation choices.

### Detection rule

A paragraph is a *gallery candidate* if, after stripping whitespace text nodes and `<br>` elements, its only remaining child is an `<img>`. A *run* is a maximal sequence of adjacent gallery-candidate paragraphs (only whitespace between them at the BeautifulSoup level).

Behaviour by run length:

- **Run length 1:** replace the paragraph with a single `<figure>` (with `<figcaption>` if `alt` is non-empty). No `.gallery` wrapper.
- **Run length 2+:** replace the paragraphs with `<div class="gallery gallery-N">` containing one `<figure>` per image, where `N` is the run length.

Images inside other contexts (list items, mixed-content paragraphs, blockquotes) are left untouched.

### Caption rule

For every `<img>` the plugin handles:

- If `alt` is non-empty: emit `<figure><img alt="..."><figcaption>...</figcaption></figure>`.
- If `alt` is empty: emit `<figure><img alt=""></figure>` (no `<figcaption>`).

This is choice **1C** from brainstorming: per-image captions when present, omitted cleanly when absent.

### Notion bridge change

`notion-bridge/fetch.mjs` currently sets `alt = caption || "image"`. That literal `"image"` fallback would generate a useless caption for every uncaptioned image. Change to `alt = caption` so absent captions yield empty `alt`.

This is the only bridge change.

## Components

### `site/plugins/image_gallery.py` (new)

A Pelican plugin. Subscribes to `content_object_init` for articles. On each article, parses `article._content` with BeautifulSoup (`html.parser`), walks top-level children of the body in order, identifies runs, and rewrites them.

Key responsibilities:

1. Walk children of the parsed root.
2. Identify gallery-candidate paragraphs.
3. Group adjacent candidates into runs.
4. Replace each run with a `<figure>` (length 1) or `<div class="gallery gallery-N">` containing N `<figure>` elements (length 2+).
5. Re-serialize to HTML and assign back to `article._content`.

Detection helpers:
- `is_image_only_p(p)` — strips whitespace strings and `<br>` from `p.contents`; returns True if the remaining content is exactly one `<img>` child.
- `build_figure(img)` — creates a `<figure>` from an `<img>`, adding `<figcaption>` when `img['alt']` is truthy.

The plugin clamps `gallery-N` modifier classes to `gallery-2`, `gallery-3`, `gallery-4`, and `gallery-many` (for 5+). The CSS handles each case explicitly (see below).

### `site/theme/static/js/lightbox.js` (new)

Vanilla JS, no dependencies, target ~80 lines. Loaded via `<script defer src="…/lightbox.js">` from `base.html`.

Behaviour:

- On `DOMContentLoaded`, query all `<figure>` elements that contain an `<img>`. Both standalone figures and figures inside `.gallery` are eligible.
- Each gallery becomes one logical group; standalone figures are their own group of 1.
- Click on a figure → open an overlay containing:
  - The full-resolution image (`<img src>` taken from the original).
  - The caption text (from `<figcaption>` if present).
  - A close button (×).
  - Prev/next buttons when the group has more than 1 image.
- Keyboard:
  - `Escape` closes.
  - `ArrowLeft` / `ArrowRight` navigate within the group (no-op when group size is 1).
- Backdrop click closes (clicks on the image itself do not close).
- Respects `prefers-reduced-motion: reduce` by skipping the fade transition.
- The overlay is appended to `<body>` and uses `position: fixed`.
- Does nothing if no figures are found on the page.

### `site/theme/static/css/main.css` (additions)

Append rules for galleries and the lightbox. Existing `figure` / `figcaption` styling at lines 220–229 is reused; new rules only add what's missing.

```css
/* Gallery layout */
.gallery {
  display: grid;
  gap: 0.6rem;
  margin: 1.8rem 0;
}
.gallery-2 { grid-template-columns: 1fr 1fr; }
.gallery-3 { grid-template-columns: 1fr 1fr 1fr; }
.gallery-4 { grid-template-columns: 1fr 1fr; }       /* 2×2 */
.gallery-many { grid-template-columns: 1fr 1fr 1fr; } /* 5+ flows into more rows */

.gallery figure { margin: 0; }
.gallery img {
  width: 100%;
  aspect-ratio: 4 / 3;
  object-fit: cover;
  display: block;
  border-radius: 2px;
}

@media (max-width: 560px) {
  .gallery-2, .gallery-3, .gallery-4, .gallery-many {
    grid-template-columns: 1fr;
  }
}

/* Click affordance */
.post-body figure { cursor: zoom-in; }
.post-body figure img { transition: transform 0.2s ease; }
.post-body figure:hover img { transform: scale(1.02); }
@media (prefers-reduced-motion: reduce) {
  .post-body figure img { transition: none; }
  .post-body figure:hover img { transform: none; }
}

/* Lightbox */
.lightbox {
  position: fixed; inset: 0;
  display: flex; flex-direction: column;
  align-items: center; justify-content: center;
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
}
.lightbox-close { top: 0.5rem; right: 0.8rem; }
.lightbox-prev  { left: 0.5rem;  top: 50%; transform: translateY(-50%); }
.lightbox-next  { right: 0.5rem; top: 50%; transform: translateY(-50%); }
.lightbox-close:hover,
.lightbox-prev:hover,
.lightbox-next:hover { opacity: 1; }
```

The `cursor: zoom-in` and the hover transform apply to *all* `.post-body figure`, including standalone single-image figures (since those are also clickable for the lightbox).

### `site/theme/templates/base.html` (1-line addition)

Add `<script defer src="{{ SITEURL }}/theme/js/lightbox.js"></script>` to the `<head>` so the lightbox is wired up on all article pages without per-template changes.

### `site/pelicanconf.py` (additions)

Add:

```python
PLUGIN_PATHS = ["plugins"]
PLUGINS = ["image_gallery"]
```

Pelican will discover the plugin in `site/plugins/image_gallery.py`.

### `notion-bridge/fetch.mjs` (1-line change)

Replace:

```js
const alt = caption || "image";
```

with:

```js
const alt = caption;
```

## Data flow

```
Notion → fetch.mjs → markdown file (clean, portable)
                              ↓
              Pelican Markdown reader (renders HTML)
                              ↓
       image_gallery plugin (groups images, adds figures)
                              ↓
                    article._content (transformed HTML)
                              ↓
                  Pelican writers → output/*.html
                              ↓
                  Browser loads page + lightbox.js
                              ↓
            Lightbox attaches click handlers to figures
```

## Error handling

Plugin: if BeautifulSoup fails to parse `article._content`, the plugin logs a warning and leaves the content untouched. No silent corruption — the build continues with the original (pre-plugin) HTML.

Lightbox: if no `<figure>` elements are found, the script does nothing (no errors, no overlay). If an image fails to load in the lightbox, the user can close it and try again — out of scope to handle this beyond the browser default.

Notion bridge: caption extraction was already best-effort (`(img.caption ?? []).map(t => t.plain_text).join("")`), so no new failure modes are introduced.

## Testing plan

Manual verification on the existing article (`autre-etagere-autre-style`):

1. Run `pelican` (or the build script) and inspect generated HTML for known image groups:
   - Two-image pair (process photos): expect `<div class="gallery gallery-2">`.
   - Four-image planning block: expect `<div class="gallery gallery-4">` with 2×2 layout.
   - Single captioned image (e.g. "Je dirais même, ça tient !"): expect a standalone `<figure>` with `<figcaption>`.
   - Image whose source caption was empty: expect `<figure>` with empty `alt` and no `<figcaption>`.
2. Open in browser:
   - Captions visible under the right images.
   - Hover shows pointer cursor and subtle scale.
   - Click any image → lightbox opens with full-size image and caption.
   - Arrow keys navigate within the gallery; do nothing on a standalone figure.
   - Esc and backdrop click close the overlay.
   - `prefers-reduced-motion` (toggle in DevTools) disables the transition.
3. Resize the viewport below 560px: galleries collapse to a single column.
4. Run the Notion bridge against a page with a captioned and an uncaptioned image; confirm the markdown output matches expectations (caption text or empty alt).

No unit tests for the plugin — the surface is small and the manual checks on the real article cover the cases. If the plugin grows (e.g., handling new layout primitives), revisit this decision.

## Risks and tradeoffs

- **Cropping in galleries:** the `4 / 3` aspect ratio crops portrait images. Acceptable for grid thumbnails since the lightbox always shows the full image. Standalone figures keep their natural ratio.
- **Plugin coupling to Pelican internals:** `article._content` is technically internal. Risk is low for a personal site on a stable Pelican, and the plugin is isolated and easy to rewrite if Pelican's API shifts.
- **No build-time check that the plugin loaded:** if `PLUGINS` is misconfigured, galleries silently won't render. The manual smoke test catches this on first build after the change.
- **Lightbox JS without bundling:** delivered as a single small file with no minification. Fine for a personal site; revisit if perf becomes a concern.
