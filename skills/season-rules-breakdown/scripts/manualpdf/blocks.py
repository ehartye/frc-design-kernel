"""Walks the tag tree in reading order and produces blocks: headings, paragraphs, list items, table of
contents entries, tables (raw, resolved by tablegrid) and figures."""
from .structure import MC, Node

HEADINGS = {"H", "H1", "H2", "H3", "H4", "H5", "H6", "Title"}
PARAGRAPHS = {"P", "Caption", "TOCI", "Formula"}
BLOCK_TYPES = HEADINGS | PARAGRAPHS | {"Document", "Part", "Sect", "Art", "Div", "NonStruct", "Private",
                                       "BlockQuote", "Index", "TOC", "L", "LI", "Table", "TR", "TD",
                                       "TH", "THead", "TBody", "TFoot", "Figure", "StructTreeRoot"}
WHITE = {(1.0,), (1.0, 1.0, 1.0), (0.0, 0.0, 0.0, 0.0)}


class Block:
    __slots__ = ("kind", "seq", "glyphs", "level", "boxed", "node", "figure", "tables", "page", "top",
                 "last_page", "caption", "record", "extra_rows", "continues", "bold_prefix")

    def __init__(self, kind, node, seq):
        self.kind, self.node, self.seq = kind, node, seq
        self.glyphs = []
        self.level = 0
        self.boxed = False
        self.figure = None
        self.tables = []
        self.page = self.top = self.last_page = None
        self.caption = None
        self.record = None
        self.extra_rows = []   # paragraph blocks that are the table's framed last row (tables.framed_row)
        self.continues = False  # continues the paragraph before it over a page break (continuation.py)
        self.bold_prefix = 0    # leading non-space characters wrapped in bold (page-shell rule keys)

    def place(self, page, top, last_page=None):
        self.page, self.top = page, top
        self.last_page = last_page if last_page is not None else page

    def __repr__(self):
        return f"Block({self.kind} p{self.page} seq{self.seq})"


class Context:
    """What the walker needs: glyphs and shapes per marked-content reference, and figures per reference."""

    def __init__(self, glyphs_by_mc, shapes_by_mc, figure_by_mc, pages=()):
        self.glyphs_by_mc = glyphs_by_mc
        self.shapes_by_mc = shapes_by_mc
        self.figure_by_mc = figure_by_mc
        self.fills_by_page = {}
        for page in pages:
            self.fills_by_page[page.number] = [
                s for s in page.shapes if s.kind == "rect" and s.filled and s.fill is not None and s.fill not in WHITE
                and s.height >= 3 and s.width < 0.95 * page.width and s.height < 0.5 * page.height]
        self.emitted = set()
        self.adopted = set()   # figures taken into a table cell by position (see tables.adopt_floating)
        self.blocks = []
        self.seq = 0

    def new(self, kind, node):
        self.seq += 1
        b = Block(kind, node, self.seq)
        self.blocks.append(b)
        return b


def inline_items(node, ctx):
    """Flattens an element into ('glyphs', [...]), ('figure', fig) and ('block', node) items in order.
    Glyphs already owned elsewhere (furniture, figure labels) are left out; the rest are claimed."""
    items = []

    def add_glyphs(gs):
        if not gs:
            return
        if items and items[-1][0] == "glyphs":
            items[-1][1].extend(gs)
        else:
            items.append(("glyphs", list(gs)))

    def visit(n):
        for k in n.kids:
            if isinstance(k, MC):
                key = (k.page, k.mcid)
                for fig in ctx.figure_by_mc.get(key, ()):
                    if id(fig) not in ctx.emitted:
                        ctx.emitted.add(id(fig))
                        items.append(("figure", fig))
                gs = [g for g in ctx.glyphs_by_mc.get(key, ()) if g.owner is None]
                for g in gs:
                    g.owner = n
                add_glyphs(gs)
            elif k.type in BLOCK_TYPES and k.type not in ("Formula",):
                items.append(("block", k))
            else:
                visit(k)

    visit(node)
    return items


def _has_text(glyphs):
    return any(not g.text.isspace() for g in glyphs)


def emit_paragraphs(node, ctx, kind, level=0):
    """Emits the blocks for one paragraph-like element (text runs, figures, nested blocks)."""
    for what, val in inline_items(node, ctx):
        if what == "glyphs":
            if not _has_text(val):
                continue
            if kind != "heading" and all(g.tag in HEADINGS for g in val if not g.text.isspace()):
                kind = "heading"
            b = ctx.new(kind, node)
            b.glyphs, b.level = sorted(val, key=lambda g: (g.page, g.i)), level
            val = b.glyphs
            first = next(g for g in val if not g.text.isspace())
            b.place(first.page, first.top, val[-1].page)
            if kind in ("para", "item"):
                b.boxed = is_boxed(node, val, ctx)
        elif what == "figure":
            emit_figure(val, node, ctx)
        else:
            walk(val, ctx, level)


def emit_figure(fig, node, ctx):
    b = ctx.new("figure", node)
    b.figure = fig
    b.place(fig.page, fig.bbox[1])


def walk(node, ctx, list_depth=0):
    t = node.type
    if t == "Table":
        b = ctx.new("table", node)
        b.tables = [node]
        first = None
        for mc in node.mcs():
            gs = [g for g in ctx.glyphs_by_mc.get((mc.page, mc.mcid), ()) if g.owner is None]
            if gs:
                first = gs[0]
                break
        if first is not None:
            b.place(first.page, first.top)
        return
    if t in HEADINGS:
        emit_paragraphs(node, ctx, "heading")
        return
    if t == "TOCI":
        emit_paragraphs(node, ctx, "toc")
        return
    if t in PARAGRAPHS:
        emit_paragraphs(node, ctx, "item" if list_depth else "para", list_depth)
        return
    if t == "L":
        for k in node.kids:
            if isinstance(k, Node):
                walk(k, ctx, list_depth + 1)
            else:
                loose = Node("P", "P", node.page)
                loose.kids.append(k)
                emit_paragraphs(loose, ctx, "para")
        return
    if t == "LI":
        emit_paragraphs(node, ctx, "item", max(list_depth, 1))
        return
    if t == "Figure":
        emit_paragraphs(node, ctx, "item" if list_depth else "para", list_depth)
        return
    if t in BLOCK_TYPES:
        # A container: consecutive marked content and inline elements directly inside it form one
        # paragraph; block elements are walked on their own.
        kind = "item" if list_depth else "para"
        loose = Node("P", "P", node.page)
        for k in node.kids:
            if isinstance(k, MC) or k.type not in BLOCK_TYPES:
                loose.kids.append(k)
                continue
            if loose.kids:
                emit_paragraphs(loose, ctx, kind, list_depth)
                loose = Node("P", "P", node.page)
            walk(k, ctx, list_depth)
        if loose.kids:
            emit_paragraphs(loose, ctx, kind, list_depth)
        return
    emit_paragraphs(node, ctx, "item" if list_depth else "para", list_depth)


def is_boxed(node, glyphs, ctx):
    """A boxed note: a shading rectangle runs under the paragraph's first line across the full width of
    its text (a highlight covers only the marked words; page-sized backgrounds do not count)."""
    text = [g for g in glyphs if not g.text.isspace()]
    page = text[0].page
    gs = [g for g in text if g.page == page]
    x0, x1 = min(g.x0 for g in gs), max(g.x1 for g in gs)
    first = text[0]
    for s in ctx.fills_by_page.get(page, ()):
        if s.x0 <= x0 + 1 and s.x1 >= x1 - 1 and s.top <= first.cy <= s.bottom:
            return True
    return False


def build(root, ctx):
    walk(root, ctx)
    return ctx.blocks


def build_detached(node, ctx):
    """Blocks of one detached subtree (see misnest.py), separate from the main sequence."""
    main = ctx.blocks
    ctx.blocks = []
    holder = Node("Document", "Document", node.page)
    holder.kids.append(node)
    walk(holder, ctx)
    out, ctx.blocks = ctx.blocks, main
    return out


def insert_by_position(blocks, extra):
    """Inserts blocks before the first block that starts below them (same page) or on a later page."""
    if not extra:
        return blocks
    key = (extra[0].page, extra[0].top)
    at = len(blocks)
    for i, b in enumerate(blocks):
        if b.page is not None and (b.page, b.top if b.top is not None else 0) > key:
            at = i
            break
    return blocks[:at] + extra + blocks[at:]
