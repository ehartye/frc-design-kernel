"""Reads every glyph, rectangle, curve and image of a PDF with pdfplumber, in content-stream order.

Each object keeps its position in its page's content stream (`i`). Word draws a page in reading order,
so this position orders the blocks of a page (see convert.py)."""
import hashlib
import os

import pdfplumber

from .glyphs import glyph_text, is_math_font


class Glyph:
    __slots__ = ("page", "i", "text", "raw", "problem", "x0", "x1", "ix0", "ix1", "top", "bottom", "size", "font",
                 "color", "mcid", "tag", "upright", "strike", "owner", "base")

    def __init__(self, page, i, c, height):
        self.page, self.i = page, i
        self.raw = c["text"]
        self.text, self.problem = glyph_text(c["text"], c.get("fontname") or "")
        self.x0, self.x1, self.top, self.bottom = c["x0"], c["x1"], c["top"], c["bottom"]
        self.size = c.get("size") or (c["bottom"] - c["top"])
        matrix = c.get("matrix")
        # baseline, measured from the top of the page (the box from the font's ascent and descent can be
        # far taller than the ink, as in Cambria Math)
        self.base = height - matrix[5] if matrix else self.bottom
        # for 90-degree rotated text, x0..x1 carries the font's vertical ascent+descent box, so empty
        # descent below the vertical baseline (matrix[4]) can overhang a drawn column rule
        rotated = bool(matrix and abs(matrix[0]) < 1e-3 and abs(matrix[3]) < 1e-3
                       and (abs(matrix[1]) > 0 or abs(matrix[2]) > 0))
        if rotated:
            bx = float(matrix[4])
            self.ix0, self.ix1 = (min(self.x1, bx), self.x1) if matrix[2] > 0 else (self.x0, max(self.x0, bx))
        else:
            self.ix0, self.ix1 = self.x0, self.x1
        self.font = c.get("fontname") or ""
        self.color = colour(c.get("non_stroking_color"))
        self.mcid = c.get("mcid")
        self.tag = c.get("tag")
        self.upright = False if rotated else bool(c.get("upright", True))
        self.strike = False
        self.owner = None

    @property
    def cx(self):
        return (self.x0 + self.x1) / 2

    @property
    def cy(self):
        return (self.top + self.bottom) / 2

    @property
    def icy(self):
        """Vertical centre of the ink (from the baseline), used to decide whether a glyph lies in a figure."""
        return self.base - 0.275 * self.size

    def key(self):
        return (self.page, self.i)

    def __repr__(self):
        return f"Glyph(p{self.page}#{self.i} {self.text!r} {self.x0:.1f},{self.top:.1f})"


class Shape:
    """A rectangle, curve, line or image; `kind` says which."""
    __slots__ = ("page", "i", "kind", "x0", "x1", "top", "bottom", "fill", "stroke", "filled", "stroked",
                 "mcid", "tag", "name")

    def __init__(self, page, i, kind, o):
        self.page, self.i, self.kind = page, i, kind
        self.x0, self.x1, self.top, self.bottom = o["x0"], o["x1"], o["top"], o["bottom"]
        self.fill = colour(o.get("non_stroking_color"))
        self.stroke = colour(o.get("stroking_color"))
        self.filled = bool(o.get("fill"))
        self.stroked = bool(o.get("stroke"))
        self.mcid = o.get("mcid")
        self.tag = o.get("tag")
        self.name = o.get("name")

    @property
    def width(self):
        return self.x1 - self.x0

    @property
    def height(self):
        return self.bottom - self.top

    def __repr__(self):
        return f"Shape(p{self.page} {self.kind} {self.x0:.1f},{self.top:.1f}-{self.x1:.1f},{self.bottom:.1f})"


class Page:
    __slots__ = ("number", "width", "height", "glyphs", "shapes", "page_id")

    def __init__(self, number, width, height, page_id):
        self.number, self.width, self.height, self.page_id = number, width, height, page_id
        self.glyphs = []
        self.shapes = []


def colour(value):
    """A colour as a tuple of floats rounded to 3 places (grey levels stay 1-tuples); None stays None."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return (round(float(value), 3),)
    try:
        return tuple(round(float(v), 3) for v in value)
    except (TypeError, ValueError):
        return None


OVERLINE = "̅"   # COMBINING OVERLINE


def overline_accents(page):
    """Overline accents that Word drew as a rule instead of a character (x̄ in some exports; later exports
    write the glyph followed by U+0305). A thin filled rule (at most 1 pt high) is an overline of a
    math-font glyph when it is drawn in the same marked content as that glyph, spans the glyph's width
    (left ends within 0.5 pt, right ends within 1 pt), lies above the glyph's x-height but below one size
    over its baseline, and no glyph overlapping it sideways has its baseline on it or up to 0.4 of the
    size above it (a fraction bar has its numerator there; a text line above is further away). Each becomes a U+0305 glyph after its base glyph, at the rule's place in the drawing
    order; the rule itself stays a shape. Both the conversion and the audit read the page this way."""
    math = [g for g in page.glyphs if is_math_font(g.font) and g.mcid is not None and not g.text.isspace()]
    out = []
    for s in page.shapes:
        if s.kind not in ("rect", "line") or s.height > 1.0 or s.mcid is None:
            continue
        for g in math:
            if g.mcid != s.mcid or abs(s.x0 - g.x0) > 0.5 or abs(s.x1 - g.x1) > 1.0:
                continue
            if not (g.base - g.size <= s.top and s.bottom <= g.base - 0.5 * g.size):
                continue
            above = [h for h in page.glyphs if h is not g and not h.text.isspace() and h.x1 > s.x0 and
                     h.x0 < s.x1 and s.top - 0.4 * g.size <= h.base <= s.bottom]
            if not above:
                out.append(Glyph(page.number, s.i, {
                    "text": OVERLINE, "fontname": g.font, "x0": g.x1, "x1": g.x1, "top": g.top,
                    "bottom": g.bottom, "size": g.size, "matrix": (1, 0, 0, 1, 0, page.height - g.base),
                    "non_stroking_color": s.fill, "mcid": s.mcid, "tag": s.tag, "upright": g.upright},
                    page.height))
    return out


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


class Source:
    """The whole PDF: pages with glyphs and shapes, plus the open pdfplumber document for the tag tree."""

    def __init__(self, path):
        self.path = os.path.abspath(path)
        self.sha256 = file_sha256(path)
        self.pdf = pdfplumber.open(path)
        self.pages = []
        for n, p in enumerate(self.pdf.pages, start=1):
            page = Page(n, float(p.width), float(p.height), p.page_obj.pageid)
            # One pass in content-stream order: `i` is the object's position in the page's drawing order.
            for i, o in enumerate(p.iter_layout_objects(p.layout._objs)):
                kind = o["object_type"]
                if kind == "char":
                    page.glyphs.append(Glyph(n, i, o, page.height))
                elif kind in ("rect", "curve", "line", "image"):
                    page.shapes.append(Shape(n, i, kind, o))
            page.glyphs = sorted(page.glyphs + overline_accents(page), key=lambda g: g.i)
            p.flush_cache()
            self.pages.append(page)
        self.page_of_id = {pg.page_id: pg.number for pg in self.pages}

    @property
    def page_count(self):
        return len(self.pages)

    def page(self, n):
        return self.pages[n - 1]

    def close(self):
        self.pdf.close()
