"""Table rows and cells from the tag tree: cell content, cell geometry, merged-cell markers.

Word writes each table row as TR with one TH/TD per cell. A horizontally merged cell is one TH/TD; a
vertically merged cell is written in its first row only, and every row below it has an empty TH/TD
without any marked content in its place (a "continuation"). An ordinary empty cell still has marked
content (its paragraph mark prints as a space), so the two are told apart exactly.
"""
from .blocks import inline_items
from .errors import ConversionError
from .structure import MC, Node


class Cell:
    __slots__ = ("node", "th", "paras", "glyphs", "figures", "continuation", "row", "col", "colspan", "rowspan",
                 "origin", "boxes")

    def __init__(self, node, implicit=False):
        self.node = node
        self.th = False        # header cell or not: decided from the printed page (tables.mark_headers)
        self.paras = []        # list of paragraphs; a paragraph is a list of ('glyphs', [...]) / ('figure', f)
        self.glyphs = []       # every glyph of the cell, spaces included (geometry)
        self.figures = []
        # implicit: a continuation that the tag tree does not write at all (see tablegrid.py)
        self.continuation = implicit or not any(True for _ in node.mcs())
        self.row = self.col = None
        self.colspan = self.rowspan = 1
        self.origin = None     # for a continuation: the cell it continues
        self.boxes = {}        # page -> [x0, top, x1, bottom]

    def ink(self):
        """Glyphs that print something (spaces excluded)."""
        return [g for g in self.glyphs if not g.text.isspace()]

    def extent(self, page=None):
        """(x0, top, x1, bottom) of the cell's printed content (figures included); spaces count only when
        the cell prints nothing else."""
        gs = [g for g in self.ink() if page is None or g.page == page] or \
             [g for g in self.glyphs if page is None or g.page == page]
        boxes = [(getattr(g, "ix0", g.x0), g.top, getattr(g, "ix1", g.x1), g.bottom) for g in gs]
        boxes += [tuple(f.bbox) for f in self.figures if page is None or f.page == page]
        if not boxes:
            return None
        return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))

    def pages(self):
        return sorted({g.page for g in self.glyphs} | {f.page for f in self.figures})

    def texts(self):
        """Plain text of the cell for comparisons (paragraphs joined by one space)."""
        from .textflow import plain_text
        parts = []
        for para in self.paras:
            gs = [g for what, v in para if what == "glyphs" for g in v]
            t = plain_text(gs)
            if t:
                parts.append(t)
        return " ".join(parts)


class Row:
    __slots__ = ("node", "cells", "table_index", "dropped", "ranges", "bands")

    def __init__(self, node, table_index):
        self.node, self.table_index = node, table_index
        self.cells = []
        self.dropped = False
        self.ranges = {}       # page -> [top, bottom], the row's final extent
        self.bands = {}        # page -> [top, bottom], its text band before placing

    def pages(self):
        return sorted({p for c in self.cells for p in c.pages()})

    def texts(self):
        return [c.texts() for c in self.cells]


def _rows_of(table):
    out = []
    for k in table.kids:
        if isinstance(k, MC):
            continue
        if k.type == "TR":
            out.append(k)
        elif k.type in ("THead", "TBody", "TFoot"):
            out += _rows_of(k)
        else:
            raise ConversionError(table.page, "table", f"unexpected element {k.type} directly inside a table")
    return out


def _cell_paras(node, ctx, cell):
    """Fills cell.paras/glyphs/figures from the cell's content, paragraph by paragraph."""
    current = []

    def flush():
        nonlocal current
        if current:
            cell.paras.append(current)
            current = []

    def take(n):
        for what, val in inline_items(n, ctx):
            if what == "glyphs":
                current.append(("glyphs", val))
                cell.glyphs += val
            elif what == "figure":
                current.append(("figure", val))
                cell.figures.append(val)
            else:
                flush()
                if val.type == "Table":
                    raise ConversionError(val.page, "table", "a table nested inside a table cell is not supported")
                take(val)
                flush()

    take(node)
    flush()


def framed_rows(blocks):
    """One-cell rows from paragraph blocks that are a table's framed last row (see tables.framed_row)."""
    rows = []
    for b in blocks:
        row = Row(b.node, -1)
        cell = Cell(b.node)
        cell.continuation = False
        cell.paras = [[("glyphs", list(b.glyphs))]]
        cell.glyphs = list(b.glyphs)
        row.cells.append(cell)
        rows.append(row)
    return rows


def read_rows(tables, ctx):
    """Rows (with cells) of one or more Table elements that form one table."""
    rows = []
    for ti, table in enumerate(tables):
        for tr in _rows_of(table):
            row = Row(tr, ti)
            for k in tr.kids:
                if isinstance(k, MC):
                    if any(not g.text.isspace() for g in ctx.glyphs_by_mc.get((k.page, k.mcid), ())):
                        raise ConversionError(k.page, "table", "text directly inside a table row, outside any cell")
                    continue
                if k.type not in ("TD", "TH"):
                    if any(not g.text.isspace() for mc in k.mcs()
                           for g in ctx.glyphs_by_mc.get((mc.page, mc.mcid), ())):
                        raise ConversionError(tr.page, "table", f"unexpected element {k.type} inside a table row")
                    continue
                cell = Cell(k)
                _cell_paras(k, ctx, cell)
                row.cells.append(cell)
            if row.cells:
                rows.append(row)
    return rows


def first_page(table):
    pages = [mc.page for mc in table.mcs()]
    return min(pages) if pages else None


def last_page(table):
    pages = [mc.page for mc in table.mcs()]
    return max(pages) if pages else None


def is_table_node(node):
    return isinstance(node, Node) and node.type == "Table"
