"""Render Obsidian Excalidraw drawings to standalone SVG (pure Python).

Draws every element in the clean "architect" style (roughness 0): the hand-drawn
wobble of rough strokes is not reproduced. Supported: rectangle, ellipse,
diamond, line, arrow, freedraw, text, image; solid / hachure / cross-hatch
fills; dashed / dotted strokes; opacity; rotation. Embed references
`#^frame=NAME`, `#^group=ID`, `#^area=ID` select and crop like Obsidian does.
Excalifont text uses the vendored Latin subset in fonts/.
"""

import base64
import json
import math
import mimetypes
import re
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

FONT_FILE = Path(__file__).resolve().parent / "fonts" / "Excalifont-latin.woff2"
FONTS = {1: "Virgil", 2: "Helvetica", 3: "Cascadia", 5: "Excalifont", 6: "Nunito",
         7: "Lilita One", 8: "Comic Shanns", 9: "Liberation Sans"}
FALLBACK = {1: "cursive", 3: "monospace", 5: "cursive", 8: "cursive"}


class DrawingError(Exception):
    pass


def is_drawing(path, frontmatter):
    return path.name.endswith(".excalidraw.md") or "excalidraw-plugin" in frontmatter


def load_scene(text):
    """Return (scene dict, {fileId: vault link target}) from a drawing note's text."""
    m = re.search(r"```compressed-json\s*\n(.*?)```", text, re.S)
    if m:
        raw = lz_decompress_base64(re.sub(r"\s", "", m.group(1)))
    else:
        m = re.search(r"```json\s*\n(.*?)```", text, re.S)
        if not m:
            raise DrawingError("no Excalidraw scene found in drawing")
        raw = m.group(1)
    if not raw:
        raise DrawingError("could not decode Excalidraw scene")
    embedded = dict(re.findall(r"^([0-9a-f]{40}): \[\[(.+?)\]\]", text, re.M))
    return json.loads(raw), embedded


def render_svg(scene, embedded, ref, resolve_file, background="#ffffff", pad=10):
    """Render `scene` to an SVG string.

    ref: the part after `#` in the embed (e.g. "^frame=Patron"), or "".
    resolve_file: name → Path | None, used for images embedded in the drawing.
    """
    els, (x1, y1, x2, y2), cropped = _select(scene.get("elements", []), ref)
    if not els:
        raise DrawingError(f"nothing to draw for '{ref or 'whole drawing'}'")
    els.sort(key=lambda e: e.get("index") or "")
    if not cropped:
        x1, y1, x2, y2 = x1 - pad, y1 - pad, x2 + pad, y2 + pad
    w, h = x2 - x1, y2 - y1

    files = _image_urls(scene, embedded, resolve_file)
    defs = []
    body = "".join(_element(e, defs, files) for e in els)
    style = ""
    if any(e["type"] == "text" and e.get("fontFamily", 5) == 5 for e in els) and FONT_FILE.exists():
        b64 = base64.b64encode(FONT_FILE.read_bytes()).decode()
        style = f'<style>@font-face{{font-family:"Excalifont";src:url(data:font/woff2;base64,{b64})}}</style>'
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{_n(w)}" height="{_n(h)}" '
        f'viewBox="{_n(x1)} {_n(y1)} {_n(w)} {_n(h)}">'
        f'<defs>{"".join(defs)}<clipPath id="clip"><rect x="{_n(x1)}" y="{_n(y1)}" '
        f'width="{_n(w)}" height="{_n(h)}"/></clipPath></defs>{style}'
        f'<rect x="{_n(x1)}" y="{_n(y1)}" width="{_n(w)}" height="{_n(h)}" fill="{background}"/>'
        f'<g clip-path="url(#clip)">{body}</g></svg>'
    )


# --- selection ---------------------------------------------------------------

def _select(elements, ref):
    """Return (elements, bbox, cropped) for an embed reference."""
    els = [e for e in elements if not e.get("isDeleted")]
    kind, _, value = ref.lstrip("^").partition("=")
    if kind == "frame":
        frame = next((e for e in els if e["type"] in ("frame", "magicframe")
                      and (e.get("name") == value or e["id"] == value)), None)
        if frame is None:
            raise DrawingError(f"frame '{value}' not found")
        bb = (frame["x"], frame["y"], frame["x"] + frame["width"], frame["y"] + frame["height"])
        # Like Excalidraw's frame export: frame children plus anything overlapping, clipped.
        inside = [e for e in els if not _is_frame(e)
                  and (e.get("frameId") == frame["id"] or _overlaps(_bbox([e]), bb))]
        return inside, bb, True
    if kind in ("group", "area"):
        anchor = next((e for e in els if e["id"] == value), None)
        if anchor is None:
            raise DrawingError(f"element '{value}' not found for ^{kind}")
        if kind == "group":
            gid = anchor["groupIds"][-1] if anchor.get("groupIds") else None
            sel = [e for e in els if gid and gid in e.get("groupIds", [])] or [anchor]
            return sel, _bbox(sel), False
        bb = _bbox([anchor])
        return [e for e in els if not _is_frame(e) and _overlaps(_bbox([e]), bb)], bb, True
    sel = [e for e in els if not _is_frame(e)]
    return sel, _bbox(sel) if sel else (0, 0, 0, 0), False


def _is_frame(e):
    return e["type"] in ("frame", "magicframe")


def _overlaps(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _bbox(els):
    xs, ys = [], []
    for e in els:
        if e.get("points"):
            xs += [e["x"] + px for px, _ in e["points"]]
            ys += [e["y"] + py for _, py in e["points"]]
        else:
            xs += [e["x"], e["x"] + e["width"]]
            ys += [e["y"], e["y"] + e["height"]]
    return min(xs), min(ys), max(xs), max(ys)


# --- elements ----------------------------------------------------------------

def _element(e, defs, files):
    t, x, y, w, h = e["type"], e["x"], e["y"], e["width"], e["height"]
    attrs = ""
    if e.get("angle"):
        attrs += f' transform="rotate({_n(math.degrees(e["angle"]))} {_n(x + w / 2)} {_n(y + h / 2)})"'
    if e.get("opacity", 100) != 100:
        attrs += f' opacity="{e["opacity"] / 100}"'

    if t == "rectangle":
        r = min(w, h) * 0.25 if e.get("roundness") else 0
        inner = (f'<rect x="{_n(x)}" y="{_n(y)}" width="{_n(w)}" height="{_n(h)}" rx="{_n(r)}" '
                 f'{_fill(e, defs)} {_stroke(e)}/>')
    elif t == "ellipse":
        inner = (f'<ellipse cx="{_n(x + w / 2)}" cy="{_n(y + h / 2)}" rx="{_n(w / 2)}" ry="{_n(h / 2)}" '
                 f'{_fill(e, defs)} {_stroke(e)}/>')
    elif t == "diamond":
        pts = f"{_n(x + w / 2)},{_n(y)} {_n(x + w)},{_n(y + h / 2)} {_n(x + w / 2)},{_n(y + h)} {_n(x)},{_n(y + h / 2)}"
        inner = f'<polygon points="{pts}" {_fill(e, defs)} {_stroke(e)}/>'
    elif t in ("line", "arrow", "freedraw"):
        inner = _polyline(e, defs)
    elif t == "text":
        inner = _text(e)
    elif t == "image" and e.get("fileId") in files:
        inner = (f'<image href={quoteattr(files[e["fileId"]])} x="{_n(x)}" y="{_n(y)}" '
                 f'width="{_n(w)}" height="{_n(h)}" preserveAspectRatio="none"/>')
    else:
        return ""
    return f"<g{attrs}>{inner}</g>"


def _polyline(e, defs):
    pts = [(e["x"] + px, e["y"] + py) for px, py in e["points"]]
    if not pts:
        return ""
    closed = len(pts) > 2 and math.dist(pts[0], pts[-1]) < 1
    d = "M" + " L".join(f"{_n(px)},{_n(py)}" for px, py in pts) + ("Z" if closed else "")
    # Excalidraw fills only closed shapes (polygons); open lines ignore backgroundColor.
    fill = _fill(e, defs) if closed else 'fill="none"'
    out = f'<path d="{d}" {fill} {_stroke(e)}/>'
    if e["type"] == "arrow" and len(pts) > 1:
        if e.get("endArrowhead"):
            out += _arrowhead(pts[-2], pts[-1], e)
        if e.get("startArrowhead"):
            out += _arrowhead(pts[1], pts[0], e)
    return out


def _arrowhead(p1, p2, e):
    a = math.atan2(p2[1] - p1[1], p2[0] - p1[0])
    size = 15 + e.get("strokeWidth", 1) * 2
    return "".join(
        f'<path d="M{_n(p2[0])},{_n(p2[1])} L{_n(p2[0] - size * math.cos(a + s))},'
        f'{_n(p2[1] - size * math.sin(a + s))}" fill="none" {_stroke(e)}/>'
        for s in (-0.45, 0.45)
    )


def _text(e):
    fam_id = e.get("fontFamily", 5)
    family = f'{FONTS.get(fam_id, "Excalifont")}, {FALLBACK.get(fam_id, "sans-serif")}'
    size, lh = e["fontSize"], e.get("lineHeight", 1.25)
    anchor, tx = {
        "left": ("start", e["x"]),
        "center": ("middle", e["x"] + e["width"] / 2),
        "right": ("end", e["x"] + e["width"]),
    }[e.get("textAlign", "left")]
    return "".join(
        f'<text x="{_n(tx)}" y="{_n(e["y"] + i * size * lh + size * lh / 2)}" dominant-baseline="middle" '
        f'text-anchor="{anchor}" font-family={quoteattr(family)} font-size="{_n(size)}" '
        f'fill="{e["strokeColor"]}" xml:space="preserve">{escape(line)}</text>'
        for i, line in enumerate(e["text"].split("\n"))
    )


def _stroke(e):
    sw = e.get("strokeWidth", 1)
    a = f'stroke="{e["strokeColor"]}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round"'
    if e.get("strokeStyle") == "dashed":
        a += f' stroke-dasharray="8 {8 + sw}"'
    elif e.get("strokeStyle") == "dotted":
        a += f' stroke-dasharray="1.5 {6 + sw}"'
    return a


def _fill(e, defs):
    bg, style = e.get("backgroundColor", "transparent"), e.get("fillStyle", "solid")
    if bg == "transparent":
        return 'fill="none"'
    if style == "solid":
        return f'fill="{bg}"'
    pid = f"hatch{len(defs)}"
    lines = f'<path d="M0 0L0 8" stroke="{bg}" stroke-width="1"/>'
    if style == "cross-hatch":
        lines += f'<path d="M0 0L8 0" stroke="{bg}" stroke-width="1"/>'
    defs.append(f'<pattern id="{pid}" width="8" height="8" patternUnits="userSpaceOnUse" '
                f'patternTransform="rotate(-41)">{lines}</pattern>')
    return f'fill="url(#{pid})"'


def _image_urls(scene, embedded, resolve_file):
    urls = {k: v["dataURL"] for k, v in (scene.get("files") or {}).items() if v.get("dataURL")}
    for file_id, target in embedded.items():
        if file_id in urls:
            continue
        path = resolve_file(target.split("|")[0].split("#")[0].strip())
        if path is None:
            continue
        mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        urls[file_id] = f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode()}"
    return urls


def _n(v):
    """Compact number formatting for SVG attributes."""
    return f"{v:.2f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)


# --- LZ-string (decompressFromBase64), ported from pieroxy/lz-string ----------

_B64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/="
_B64_REV = {c: i for i, c in enumerate(_B64)}


def lz_decompress_base64(data):
    if not data:
        return ""
    length = len(data)

    def value_at(i):
        return _B64_REV.get(data[i], 0) if i < length else 0

    reset = 32
    state = {"val": value_at(0), "pos": reset, "index": 1}

    def read_bits(n):
        bits, power = 0, 1
        for _ in range(n):
            bit = state["val"] & state["pos"]
            state["pos"] >>= 1
            if state["pos"] == 0:
                state["pos"] = reset
                state["val"] = value_at(state["index"])
                state["index"] += 1
            if bit:
                bits |= power
            power <<= 1
        return bits

    dictionary: dict[int, str] = {}  # codes 0-2 are control codes, never looked up
    dict_size, num_bits, enlarge_in = 4, 3, 4

    first = read_bits(2)
    if first == 2:
        return ""
    w = chr(read_bits(8 if first == 0 else 16))
    dictionary[3] = w
    result = [w]

    while True:
        if state["index"] > length:
            return ""
        c = read_bits(num_bits)
        if c in (0, 1):
            dictionary[dict_size] = chr(read_bits(8 if c == 0 else 16))
            dict_size += 1
            c = dict_size - 1
            enlarge_in -= 1
        elif c == 2:
            text = "".join(result)
            # JS strings are UTF-16: rejoin surrogate pairs into real characters.
            return text.encode("utf-16", "surrogatepass").decode("utf-16")
        if enlarge_in == 0:
            enlarge_in = 1 << num_bits
            num_bits += 1
        if c in dictionary:
            entry = dictionary[c]
        elif c == dict_size:
            entry = w + w[0]
        else:
            return None
        result.append(entry)
        dictionary[dict_size] = w + entry[0]
        dict_size += 1
        enlarge_in -= 1
        w = entry
        if enlarge_in == 0:
            enlarge_in = 1 << num_bits
            num_bits += 1
