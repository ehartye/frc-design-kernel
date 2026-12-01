"""Figures: where they are, which glyphs are their labels, and their rendered images.

A figure is one of
- a Figure element of the tag tree (its images, drawings and text, on one page);
- an image that is part of the document but not inside a Figure element (an inline picture, a logo
  placed in a table cell);
- a display equation: Word sets equations in Cambria Math with stacked fractions and large delimiters
  that have no faithful plain-text form (and its PDF export encodes some of their glyphs wrongly), so an
  equation is rendered as an image like FIRST's own HTML edition does, and its glyphs become its labels.

Every glyph inside a figure's region is a label of that figure, not body text.
"""
from .errors import ConversionError
from .furniture import line_texts
from .glyphs import is_math_font
from .structure import MC

DPI = 200
MARGIN = 2.0


class Figure:
    __slots__ = ("id", "page", "bbox", "kind", "node", "mcs", "anchor", "labels", "caption", "file", "alt",
                 "objects", "top")

    def __init__(self, page, kind):
        self.page, self.kind = page, kind
        self.bbox = None
        self.node = None
        self.mcs = set()
        self.anchor = None
        self.labels = []
        self.caption = None
        self.file = None
        self.alt = None
        self.objects = []
        self.id = None

    def grow(self, x0, top, x1, bottom):
        if self.bbox is None:
            self.bbox = [x0, top, x1, bottom]
        else:
            b = self.bbox
            self.bbox = [min(b[0], x0), min(b[1], top), max(b[2], x1), max(b[3], bottom)]


def _objects_by_mc(source):
    by = {}
    for page in source.pages:
        for g in page.glyphs:
            if g.mcid is not None:
                by.setdefault((page.number, g.mcid), {"glyphs": [], "shapes": []})["glyphs"].append(g)
        for s in page.shapes:
            if s.mcid is not None:
                by.setdefault((page.number, s.mcid), {"glyphs": [], "shapes": []})["shapes"].append(s)
    return by


def _figure_nodes(root):
    for node in root.walk():
        if node.type == "Figure" and not any(a.type == "Figure" for a in _ancestors(node)):
            yield node


def _ancestors(node):
    p = node.parent
    while p is not None:
        yield p
        p = p.parent


def _from_figure_nodes(root, by_mc, source):
    """A Figure element's figure is made of its images and drawings (per page); text the element holds
    is a label only when printed inside them (Word sometimes puts a following paragraph into a Figure
    element; that text stays body text)."""
    figures = []
    for node in _figure_nodes(root):
        per_page = {}
        for mc in node.mcs():
            objs = by_mc.get((mc.page, mc.mcid))
            if not objs or not objs["shapes"]:
                continue
            fig = per_page.get(mc.page)
            if fig is None:
                fig = per_page[mc.page] = Figure(mc.page, "image")
                fig.node, fig.anchor, fig.alt = node, node, node.alt
            fig.mcs.add((mc.page, mc.mcid))
            # the drawing, and the text drawn with it in the same marked content (its labels)
            for o in objs["shapes"] + [g for g in objs["glyphs"] if not g.text.isspace()]:
                fig.grow(o.x0, o.top, o.x1, o.bottom)
                fig.objects.append(o)
        for fig in per_page.values():
            if fig.bbox is None:
                continue
            if not any(getattr(o, "kind", None) == "image" for o in fig.objects):
                fig.kind = "drawing"
            figures.append(fig)
    return figures


def _from_loose_images(source, index, taken):
    """Images that belong to the document (not artifacts) but are not inside a Figure element."""
    figures = []
    for page in source.pages:
        groups = {}
        for s in page.shapes:
            if s.kind != "image" or s.tag == "Artifact":
                continue
            key = (page.number, s.mcid) if s.mcid is not None else ("untagged", page.number, s.i)
            if key in taken:
                continue
            groups.setdefault(key, []).append(s)
        for key, shapes in groups.items():
            fig = Figure(page.number, "image")
            node = index.get(key) if key[0] != "untagged" else None
            fig.anchor = node
            if node is not None:
                fig.mcs.add(key)
            for s in shapes:
                fig.grow(s.x0, s.top, s.x1, s.bottom)
                fig.objects.append(s)
            figures.append(fig)
    return figures


def _math_only_nodes(page, index):
    """Elements whose glyphs on this page are all set in a math font (display equations)."""
    seen = {}
    for g in page.glyphs:
        if g.mcid is None or g.text.isspace():
            continue
        node = index.get((page.number, g.mcid))
        if node is None:
            continue
        ok = seen.get(id(node), (node, True))[1] and is_math_font(g.font)
        seen[id(node)] = (node, ok)
    return {k: n for k, (n, ok) in seen.items() if ok}


def _equations(source, index):
    figures = []
    for page in source.pages:
        math_nodes = _math_only_nodes(page, index)
        cands = []
        for g in page.glyphs:
            if g.text.isspace() or g.owner is not None:
                continue
            node = index.get((page.number, g.mcid)) if g.mcid is not None else None
            if node is None and (is_math_font(g.font) or g.problem):
                cands.append((g, None))
            elif node is not None and id(node) in math_nodes:
                cands.append((g, node))
        for cluster in _clusters([g for g, _ in cands]):
            if inline_math(cluster, page):
                continue
            fig = Figure(page.number, "equation")
            nodes = [n for g, n in cands if n is not None and g in cluster]
            fig.anchor = min(nodes, key=lambda n: n.seq) if nodes else None
            for g in sorted(cluster, key=lambda g: g.i):
                # Math fonts declare ascents and descents far beyond their ink, so the region's height
                # comes from each glyph's baseline and size instead of its font box.
                top, bottom = ink_band(g)
                fig.grow(g.x0, top, g.x1, bottom)
                fig.objects.append(g)
                if g.mcid is not None:
                    fig.mcs.add((page.number, g.mcid))
            _add_rules(fig, page)
            figures.append(fig)
    for fig in figures:
        for g in fig.objects:
            g.owner = fig
            fig.labels.append(g)
    return figures


def inline_math(cluster, page):
    """True for math text set inside a line of body text (x̄ in "x̄ = arithmetic mean"), which stays text:
    every glyph decodes to a character, all sit on one baseline (within 0.1 of their size), and a body
    glyph (not math, not a space, not yet owned) on that baseline begins or ends within one size of the
    run. A display equation stands on lines of its own or has stacked parts, so it is a figure."""
    gs = [g for g in cluster if not g.text.isspace()]
    size = max(g.size for g in gs)
    if any(g.problem for g in gs) or max(g.base for g in gs) - min(g.base for g in gs) > 0.1 * size:
        return False
    x0, x1, base = min(g.x0 for g in gs), max(g.x1 for g in gs), gs[0].base
    for h in page.glyphs:
        if h.owner is not None or h.text.isspace() or is_math_font(h.font) or abs(h.base - base) > 0.1 * size:
            continue
        if 0 <= h.x0 - x1 <= size or 0 <= x0 - h.x1 <= size:
            return True
    return False


def ink_band(g):
    """Approximate vertical extent of a glyph's ink: from above the cap height (bracket tops) to below
    the descender."""
    return g.base - 1.0 * g.size, g.base + 0.3 * g.size


def _clusters(glyphs):
    """Groups glyphs whose ink, widened by half their size sideways and one size up and down, touches
    (union-find): the lines of one display equation form one figure."""
    parent = list(range(len(glyphs)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    boxes = [(g.x0 - 0.5 * g.size, ink_band(g)[0] - g.size, g.x1 + 0.5 * g.size, ink_band(g)[1] + g.size)
             for g in glyphs]
    for i in range(len(glyphs)):
        for j in range(i + 1, len(glyphs)):
            a, b = boxes[i], boxes[j]
            if a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]:
                parent[find(i)] = find(j)
    groups = {}
    for i, g in enumerate(glyphs):
        groups.setdefault(find(i), []).append(g)
    return [set(v) for v in groups.values()]


def _add_rules(fig, page):
    """Adds fraction bars and radical lines (thin drawn rules touching the equation) to its region."""
    x0, top, x1, bottom = fig.bbox
    for s in page.shapes:
        if s.kind == "image" or s.tag == "Artifact" or min(s.width, s.height) > 3:
            continue
        if s.x0 <= x1 + 2 and s.x1 >= x0 - 2 and s.top <= bottom + 2 and s.bottom >= top - 2:
            fig.grow(s.x0, s.top, s.x1, s.bottom)


def detect(source, root, index):
    """All figures, with ids, labels and glyph ownership set (glyph.owner = the Figure)."""
    by_mc = _objects_by_mc(source)
    figures = _from_figure_nodes(root, by_mc, source)
    taken = set()
    for f in figures:
        taken |= f.mcs
    figures += _from_loose_images(source, index, taken)
    for f in figures:
        _clip(f, source.page(f.page))
        _claim(f, source.page(f.page))
    figures += _equations(source, index)
    for f in figures:
        if f.kind == "equation":
            _clip(f, source.page(f.page))
            _claim(f, source.page(f.page))
    _number(figures)
    return figures


def _clip(fig, page):
    b = fig.bbox
    fig.bbox = [max(0.0, b[0]), max(0.0, b[1]), min(page.width, b[2]), min(page.height, b[3])]
    if fig.bbox[2] - fig.bbox[0] < 1 or fig.bbox[3] - fig.bbox[1] < 1:
        raise ConversionError(page.number, "figure", f"figure region {b} is empty after clipping to the page")


def _claim(fig, page):
    """Every unowned glyph inside the figure's region (and, for drawings, every glyph of its own marked
    content) becomes one of its labels."""
    x0, top, x1, bottom = fig.bbox
    own = set(fig.mcs)
    for g in page.glyphs:
        if g.owner is not None:
            continue
        if fig.kind == "equation" and not (is_math_font(g.font) or g.mcid is None):
            continue
        inside = x0 - 1 <= g.cx <= x1 + 1 and top - 1 <= g.icy <= bottom + 1
        if inside:
            g.owner = fig
            fig.labels.append(g)


def _number(figures):
    by_page = {}
    for f in figures:
        by_page.setdefault(f.page, []).append(f)
    for page, figs in by_page.items():
        figs.sort(key=lambda f: (round(f.bbox[1], 1), round(f.bbox[0], 1)))
        for n, f in enumerate(figs, start=1):
            f.id = f"p{page}-{n}"
            f.file = f"figures/{f.id}.png"
            f.top = f.bbox[1]


def label_lines(fig):
    return [t for _, t, _ in line_texts([g for g in fig.labels if not g.text.isspace()]) if t]


def figure_mc_map(figures):
    """{(page, mcid): [figures]} for the marked content that the figures are made of, in page order."""
    out = {}
    for f in sorted(figures, key=lambda f: (f.page, f.bbox[1], f.bbox[0])):
        for key in f.mcs:
            out.setdefault(key, []).append(f)
    return out


def mc_of(item):
    return item if isinstance(item, MC) else None
