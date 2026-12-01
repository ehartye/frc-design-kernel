"""One table, from its Table element(s) to its grid, its checks, its HTML and its conversion.json record.

A table that continues over a page break is one table. Word writes it either as one Table element whose
rows repeat the header rows at the top of each new page, or (older exports) as one Table element per
page. Both become one table: consecutive Table elements with nothing between them are joined, and rows
at the top of a later page that repeat the table's first rows are dropped (their glyphs are listed as
repeated header rows in conversion.json, so every printed character is still accounted for).
"""
import html

from . import cellbreaks, tablegrid
from .blocks import WHITE
from .errors import ConversionError
from .glyphs import countable, is_bold_font
from .tablecells import first_page, framed_rows, last_page, read_rows
from .textflow import plain_text, to_html

MAX_HEADER_ROWS = 3


def join_continuations(blocks, source):
    """Merges a table block into the one before it when they are adjacent and it starts on a later page,
    and takes in a framed last row that Word tagged outside the table (see framed_row)."""
    out = []
    for b in blocks:
        if b.kind == "table" and out and out[-1].kind == "table":
            prev = out[-1]
            if first_page(b.tables[0]) is not None and last_page(prev.tables[-1]) is not None and \
                    first_page(b.tables[0]) > last_page(prev.tables[-1]):
                prev.tables += b.tables
                continue
        if b.kind in ("para", "item") and out and out[-1].kind == "table" and framed_row(out[-1], b, source):
            out[-1].extra_rows.append(b)
            continue
        out.append(b)
    return out


def _vertical_rules(page, top, bottom, share):
    """x of the thin vertical rules that cover at least `share` of the band top..bottom."""
    return [((s.x0 + s.x1) / 2) for s in page.shapes if s.kind in ("rect", "line") and s.width <= 2.0
            and s.height > 5 and min(s.bottom, bottom) - max(s.top, top) >= max(0.5, share * (bottom - top))]


def framed_row(table_block, para, source):
    """True for a paragraph that opens the page after a table's last page and is enclosed by vertical
    rules at the table's own outer borders: the table's last row, which Word tagged as a paragraph."""
    last = last_page(table_block.tables[-1])
    if last is None or table_block.extra_rows or para.page != last + 1 or para.last_page != para.page:
        return False
    mcids = {mc.mcid for t in table_block.tables for mc in t.mcs() if mc.page == last}
    glyphs = [g for g in source.page(last).glyphs if g.mcid in mcids and not g.text.isspace()]
    if not glyphs:
        return False
    edges = _vertical_rules(source.page(last), min(g.top for g in glyphs), max(g.bottom for g in glyphs), 0.0)
    ink = [g for g in para.glyphs if not g.text.isspace()]
    if not edges or not ink:
        return False
    x0, x1 = min(g.x0 for g in ink), max(g.x1 for g in ink)
    around = _vertical_rules(source.page(para.page), min(g.top for g in ink), max(g.bottom for g in ink), 0.8)
    left = [x for x in around if x < x0]
    right = [x for x in around if x > x1]
    return bool(left and right) and abs(max(left) - min(edges)) <= 1.5 and abs(min(right) - max(edges)) <= 1.5


def _page_starts(rows):
    starts = []
    for i in range(1, len(rows)):
        a, b = rows[i - 1].pages(), rows[i].pages()
        if a and b and b[0] > a[-1]:
            starts.append(i)
    return starts


def drop_repeated_headers(rows):
    """Removes header rows repeated at the top of later pages; returns the removed rows and how many top
    rows they repeat."""
    starts = _page_starts(rows)
    if not starts:
        return [], 0
    s = starts[0]
    h = 0
    while h < MAX_HEADER_ROWS and s + h < len(rows) and h < s and rows[s + h].texts() == rows[h].texts() \
            and any(rows[h].texts()):
        h += 1
    if h == 0:
        return [], 0
    dropped = []
    for s in starts:
        if all(s + i < len(rows) and rows[s + i].texts() == rows[i].texts() for i in range(h)):
            for i in range(h):
                rows[s + i].dropped = True
                dropped.append(rows[s + i])
    return dropped, h


def starts_bold(cell):
    """The cell's text begins with a bold word (a label such as "BONUS - every robot ...", "PHASE 1
    (2:10 - 1:45)"): every printed character before its first space is bold. Glyphs come in the order
    the cell prints them."""
    first = []
    for g in cell.glyphs:
        if g.text.isspace():
            if first:
                break
            continue
        first.append(g)
    return bool(first) and all(is_bold_font(g.font) for g in first)


def cell_fill(cell, source):
    """The background colour of a cell: the smallest filled, non-white rectangle (at least 3 pt each way)
    under the centre of the cell's box on its first page, or None."""
    if not cell.boxes:
        return None
    page = min(cell.boxes)
    x0, top, x1, bottom = cell.boxes[page]
    cx, cy = (x0 + x1) / 2, (top + bottom) / 2
    under = [s for s in source.page(page).shapes if s.kind == "rect" and s.filled and s.fill is not None
             and s.fill not in WHITE and s.width >= 3 and s.height >= 3
             and s.x0 <= cx <= s.x1 and s.top <= cy <= s.bottom]
    return min(under, key=lambda s: (s.width * s.height, s.i)).fill if under else None


def luminance(colour):
    """Relative luminance (0 black, 1 white) of a grey, RGB or CMYK fill colour, sRGB-linearised."""
    if len(colour) == 4:
        c, m, y, k = colour
        colour = ((1 - c) * (1 - k), (1 - m) * (1 - k), (1 - y) * (1 - k))
    elif len(colour) == 1:
        colour = colour * 3
    lin = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in colour]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


DARK_FILL = 0.4


def _header_fill(rows, fills):
    """The header fill: the one fill shared by every cell of the first row, when that row is printed
    reversed out on it: its text is printed in white, or the fill is dark (relative luminance below
    DARK_FILL; some exports give reversed-out text a dark ink colour that renders white). A light banding
    fill under dark text is not a header fill."""
    if not rows:
        return None
    cells = [c for c in rows[0].cells if not c.continuation]
    shared = {fills[id(c)] for c in cells}
    ink = [g for c in cells for g in c.ink()]
    if len(shared) != 1 or None in shared or not ink:
        return None
    fill = next(iter(shared))
    if all(g.color in WHITE for g in ink) or luminance(fill) < DARK_FILL:
        return fill
    return None


def mark_headers(rows, repeated, source):
    """Sets cell.th from what the PDF prints, not from Word's TH/TD tags (references/manual-format.md,
    "Header cells"). A cell is printed as a header when its text begins with a bold word, or when its
    background is the header fill (_header_fill). The header band is the top rows in which every cell
    with text is printed as a header, and at least the rows the table repeats at the top of a continued
    page; every cell of the band is a header cell, empty or not.
    Below the band, a cell is a header cell when it is printed as a header; every other cell is a data
    cell. Returns the number of band rows."""
    fills = {id(c): cell_fill(c, source) for r in rows for c in r.cells if not c.continuation}
    header_fill = _header_fill(rows, fills)

    def printed_header(c):
        return starts_bold(c) or (header_fill is not None and fills.get(id(c)) == header_fill)

    band = 0
    for k, row in enumerate(rows):
        texts = [c for c in row.cells if not c.continuation and c.ink()]
        if k < repeated or (k == band and texts and all(printed_header(c) for c in texts)):
            band = k + 1
    for k, row in enumerate(rows):
        for c in row.cells:
            c.th = k < band or (not c.continuation and printed_header(c))
    return band


def split_remainders(rows):
    """Rows that are the rest of the row before them, split by a page break. Word writes the part of a
    row that moves to the next page as a row of its own; such a row starts the page, continues a cell
    of the row just before it (that row's own cell, not one merged from further up), and each of its
    cells with content sits exactly under a cell of that row."""
    found = []
    for s in range(1, len(rows)):
        r, p = rows[s], rows[s - 1]
        rp, pp = r.pages(), p.pages()
        if not rp or not pp or rp[0] <= pp[-1]:
            continue
        if not any(c.continuation and c.origin is not None and c.origin.row == s - 1 for c in r.cells):
            continue
        above = {(c.col, c.colspan) for c in p.cells if not c.continuation}
        content = [c for c in r.cells if not c.continuation]
        if content and all((c.col, c.colspan) in above for c in content):
            found.append(s)
    return found


def join_plan(rows, found):
    """[(remainder row, [(cell, cell above it)])] for each split remainder (columns as placed now)."""
    plan = []
    for s in found:
        r, p = rows[s], rows[s - 1]
        target = {(c.col, c.colspan): c for c in p.cells if not c.continuation}
        plan.append((r, [(c, target[(c.col, c.colspan)]) for c in r.cells if not c.continuation]))
    return plan


def join_split(rows, plan):
    """Moves the content of each split remainder into the cells above it and removes the remainder."""
    for r, pairs in plan:
        for c, t in pairs:
            t.paras += c.paras
            t.glyphs += c.glyphs
            t.figures += c.figures
        rows.remove(r)


def _reset(rows, tag_cells):
    for r in rows:
        r.cells = [c for c in tag_cells[id(r)]]
        for c in r.cells:
            c.row = c.col = c.origin = None
            c.colspan = c.rowspan = 1


def solve(rows, xs, edges):
    """Columns and cell placing; rows that a page break split are joined and the grid solved again."""
    tag_cells = {id(r): list(r.cells) for r in rows}
    bounds, kinds, pad = tablegrid.column_bounds(rows, xs)
    tablegrid.assign(rows, bounds, pad, edges)
    found = split_remainders(rows)
    joined = [{"page": rows[s].pages()[0], "texts": [c.texts()[:60] for c in rows[s].cells if not c.continuation]}
              for s in found]
    if found:
        plan = join_plan(rows, found)
        _reset(rows, tag_cells)
        join_split(rows, plan)
        bounds, kinds, pad = tablegrid.column_bounds(rows, xs)
        tablegrid.assign(rows, bounds, pad, edges)
    return bounds, kinds, joined


def items_html(items, figure_alt):
    """HTML of one printed entry of a cell: its text runs and figures, joined by single spaces."""
    parts = []
    for what, val in items:
        if what == "glyphs":
            t = to_html(val)
            if t:
                parts.append(t)
        else:
            alt = html.escape(figure_alt(val), quote=True)
            parts.append(f'<img src="{val.file}" alt="{alt}">')
    return " ".join(parts)


def cell_html(cell, figure_alt, cols, note):
    """The cell's HTML: its printed entries (cellbreaks.lines_of_cell) joined by <br>."""
    entries = cellbreaks.lines_of_cell(cell.paras, cell.boxes, cols, note)
    return cellbreaks.join(items_html(e, figure_alt) for e in entries)


def adopt_floating(rows, floating, ctx):
    """Figures that the tag tree placed in the wrong element but that are printed inside a cell of this
    table become part of that cell."""
    for fig in floating:
        if id(fig) in ctx.adopted:
            continue
        cx, cy = (fig.bbox[0] + fig.bbox[2]) / 2, (fig.bbox[1] + fig.bbox[3]) / 2
        for row in rows:
            for cell in row.cells:
                box = cell.boxes.get(fig.page)
                if box and box[0] <= cx <= box[2] and box[1] <= cy <= box[3]:
                    cell.paras.append([("figure", fig)])
                    cell.figures.append(fig)
                    ctx.adopted.add(id(fig))
                    break
            if id(fig) in ctx.adopted:
                break


def resolve(block, ctx, source, index_no, figure_alt, floating=()):
    """Resolves one table block. Returns the conversion.json record (with 'html')."""
    tables = block.tables
    rows = read_rows(tables, ctx) + framed_rows(block.extra_rows)
    if not rows:
        raise ConversionError(first_page(tables[0]), "table", "table without rows")
    dropped, repeated = drop_repeated_headers(rows)
    rows = [r for r in rows if not r.dropped]
    pages = sorted({p for r in rows for p in r.pages()} | {p for r in dropped for p in r.pages()})
    regions = {}
    for r in rows + dropped:
        for c in r.cells:
            for p in c.pages():
                e = c.extent(p)
                if e:
                    b = regions.get(p, list(e))
                    regions[p] = [min(b[0], e[0]), min(b[1], e[1]), max(b[2], e[2]), max(b[3], e[3])]
    page_objs = [source.page(p) for p in pages]
    edges = tablegrid.drawn_edges(page_objs, regions)
    xs = [x for p in pages for x in edges[p][0]]
    try:
        bounds, kinds, joined = solve(rows, xs, edges)
    except ConversionError as e:
        raise ConversionError(e.page or pages[0], f"table on pages {pages[0]}-{pages[-1]}", e.message) from None
    tablegrid.row_bands(dropped)
    tablegrid.row_ranges(rows + dropped, {p: edges[p][1] for p in pages})
    for r in dropped:
        for j, c in enumerate(r.cells):
            c.col, c.colspan = j, 1
    tablegrid.cell_boxes(rows, bounds)
    adopt_floating(rows, floating, ctx)
    tablegrid.check_cells(rows)
    tablegrid.check_rules(rows, edges)
    owners = {id(n) for t in tables for n in t.walk()} | {id(n) for b in block.extra_rows for n in b.node.walk()}
    owners |= {id(f) for r in rows + dropped for c in r.cells for f in c.figures}
    tablegrid.check_area(rows, page_objs, owners)
    mark_headers(rows, repeated, source)
    return _record(block, rows, dropped, bounds, kinds, pages, index_no, figure_alt, joined)


def _glyph_counts(cell):
    out = {}
    for g in cell.glyphs:
        out.setdefault(str(g.page), []).extend(countable(g.text))
    return {p: "".join(v) for p, v in out.items() if v}


def _header_boxes(row, rows, bounds):
    """Boxes of a repeated header row: the columns of the header cell it repeats, its own height."""
    heads = {}
    for r in rows[:MAX_HEADER_ROWS]:
        for c in r.cells:
            if not c.continuation:
                heads.setdefault(c.texts(), (c.col, c.colspan))
    out = []
    for c in row.cells:
        if c.continuation or c.texts() not in heads:
            continue
        col, span = heads[c.texts()]
        for p, (top, bottom) in sorted(row.ranges.items()):
            out.append({"page": p, "box": [round(bounds[col], 2), round(top, 2), round(bounds[col + span], 2),
                                           round(bottom, 2)]})
    return out


def _row_glyphs(row):
    out = {}
    for c in row.cells:
        for k, v in _glyph_counts(c).items():
            out[k] = out.get(k, "") + v
    return out


def _break_notes(breaks, cell):
    """The `note` function of cellbreaks for one cell: appends to the table's `cell_breaks` record."""
    def note(kind, reason, before, after):
        first = next((g for g in after if not g.text.isspace()), None)
        breaks.append({"row": cell.row, "col": cell.col, "page": first.page if first else None, "kind": kind,
                       "br": kind in ("paragraph", "line"), "reason": reason,
                       "before": plain_text(before)[-40:], "after": plain_text(after)[:40]})
    return note


def _record(block, rows, dropped, bounds, kinds, pages, index_no, figure_alt, joined):
    grid, lines, breaks = [], ["<table>"], []
    cols = cellbreaks.columns_of((c.paras, c.boxes) for r in rows for c in r.cells if not c.continuation)
    for row in rows:
        out_row, tds = [], []
        for cell in row.cells:
            if cell.continuation:
                continue
            text = cell_html(cell, figure_alt, cols, _break_notes(breaks, cell))
            tag = "th" if cell.th else "td"
            attrs = (f' rowspan="{cell.rowspan}"' if cell.rowspan > 1 else "") + \
                    (f' colspan="{cell.colspan}"' if cell.colspan > 1 else "")
            tds.append(f"<{tag}{attrs}>{text}</{tag}>")
            out_row.append({
                "text": text, "th": cell.th, "row": cell.row, "col": cell.col, "rowspan": cell.rowspan,
                "colspan": cell.colspan, "pages": cell.pages(),
                "boxes": {str(p): [round(v, 2) for v in b] for p, b in sorted(cell.boxes.items())},
                "glyphs": _glyph_counts(cell), "figures": [f.id for f in cell.figures],
            })
        grid.append(out_row)
        lines.append("<tr>" + "".join(tds) + "</tr>")
    lines.append("</table>")
    regions = {}
    for row in rows:
        for cell in row.cells:
            for p, b in cell.boxes.items():
                r = regions.get(p, list(b))
                regions[p] = [min(r[0], b[0]), min(r[1], b[1]), max(r[2], b[2]), max(r[3], b[3])]
    for row in dropped:
        for p, (top, bottom) in row.ranges.items():
            r = regions.get(p, [bounds[0], top, bounds[-1], bottom])
            regions[p] = [min(r[0], bounds[0]), min(r[1], top), max(r[2], bounds[-1]), max(r[3], bottom)]
    return {
        "id": f"t{index_no}",
        "caption": block.caption,
        "pages": pages,
        "rows": len(rows),
        "cols": len(bounds) - 1,
        "tag_tables_joined": len(block.tables),
        "column_edges": [{"x": round(x, 2), "kind": k} for x, k in zip(bounds, kinds)],
        "regions": {str(p): [round(v, 2) for v in b] for p, b in sorted(regions.items())},
        "split_rows_joined": joined,
        "cell_breaks": breaks,
        "repeated_header_rows": [{"page": r.pages()[0] if r.pages() else None, "texts": r.texts(),
                                  "glyphs": _row_glyphs(r), "boxes": _header_boxes(r, rows, bounds)}
                                 for r in dropped],
        "grid": grid,
        "html": "\n".join(lines),
    }
