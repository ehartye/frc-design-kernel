"""Splits unruled merged cells along a table's drawn column edges when ink sits cleanly in separate columns.

Tables with alternating banded rows often draw vertical cell edges only on shaded rows (as the sides of
filled cell rectangles) and leave unshaded rows without any interior vertical rule. Table finders then
return those unshaded rows as single spanning cells even though the printed text sits in separate
columns separated by wide gaps across the table's column edges. This module recovers those column splits
without disturbing genuine spanning cells whose text crosses an edge, occupies only one side, or has only
a normal word space over an edge.
"""
import statistics

EDGE_TOL = 0.5
MIN_SIDE_GAP = 1.0
MIN_TOTAL_GAP_EM = 0.6
DEFAULT_FONT_SIZE = 10.0


def _cell_ink(box, page):
    """Unowned non-space glyphs whose centre lies inside the cell box."""
    x0, top, x1, bottom = box
    return [g for g in page.glyphs if g.owner is None and not g.text.isspace()
            and x0 - 1.0 <= g.cx <= x1 + 1.0 and top - 1.0 <= g.cy <= bottom + 1.0]


def _can_split_at(ink, edge_x, min_total_gap):
    """True when ink sits on both sides of `edge_x` with no crossing glyph and a real column gap."""
    left, right = [], []
    for g in ink:
        if g.x0 < edge_x - EDGE_TOL and g.x1 > edge_x + EDGE_TOL:
            return False
        if g.x1 <= edge_x + EDGE_TOL:
            left.append(g)
        elif g.x0 >= edge_x - EDGE_TOL:
            right.append(g)
        else:
            return False
    if not left or not right:
        return False
    left_gap = edge_x - max(g.x1 for g in left)
    right_gap = min(g.x0 for g in right) - edge_x
    return left_gap > MIN_SIDE_GAP and right_gap > MIN_SIDE_GAP and (left_gap + right_gap) >= min_total_gap


def _split_points(cell, x_edges, page):
    """Interior column indices where an unruled spanning cell splits cleanly along `x_edges`."""
    c0, c1 = cell["col"], cell["col"] + cell["colspan"]
    if c1 - c0 <= 1:
        return []
    box = next(iter(cell["boxes"].values()))
    ink = _cell_ink(box, page)
    if len(ink) < 2:
        return []
    sizes = [g.size for g in ink if getattr(g, "size", 0) > 0]
    min_total_gap = MIN_TOTAL_GAP_EM * (statistics.median(sizes) if sizes else DEFAULT_FONT_SIZE)
    return [k for k in range(c0 + 1, c1) if _can_split_at(ink, x_edges[k], min_total_gap)]


def split_unruled_cells(cells, x_edges, page):
    """Splits spanning cells whose text sits cleanly in separate columns of `x_edges`."""
    out = []
    for cell in cells:
        cuts = _split_points(cell, x_edges, page)
        if not cuts:
            out.append(cell)
            continue
        pstr, box = next(iter(cell["boxes"].items()))
        _, top, _, bottom = box
        starts = [cell["col"], *cuts]
        ends = [*cuts, cell["col"] + cell["colspan"]]
        for a, b in zip(starts, ends):
            out.append({
                "row": cell["row"], "col": a, "rowspan": cell["rowspan"], "colspan": b - a,
                "boxes": {pstr: [x_edges[a], top, x_edges[b], bottom]},
                "pages": list(cell["pages"]), "text": "", "glyphs": {}, "figures": [], "_gs": [],
            })
    return out
