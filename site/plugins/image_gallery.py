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
