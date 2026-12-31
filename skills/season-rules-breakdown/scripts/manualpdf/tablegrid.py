"""Places every cell of a table on its grid: columns, column spans, row spans, cell boxes.

Rules (documented in references/manual-format.md, "How table grids are resolved"):
- Column boundaries are the drawn vertical edges inside the table (border rules, cell-shading edges and
  the ends of border segments, all marked as artifacts), plus "open" edges: where two neighbouring cells
  of a row have no drawn edge between their text, a boundary lies midway in the gap.
- The cells of a row take consecutive columns from left to right, each wide enough to hold its text.
  A drawn vertical rule that crosses a row is always a cell edge; a merged cell is never crossed by one.
- A column not taken by a cell of the row continues the merged cell above it: Word writes such a
  continuation either as an empty cell without content or (other exports) not at all. When a table
  writes continuations, exactly those are used; otherwise a column may continue the cell above only if
  no drawn horizontal rule separates the two rows there.
- Among the placings that satisfy all of this, the one whose text sits best in its cells (left, centred
  or right aligned with the usual cell padding) is taken; two equally good, different placings stop the
  conversion.
- A row boundary is the drawn horizontal edge in the gap between two rows, or the middle of the gap.
"""
from .errors import ConversionError

TOL = 1.0
EDGE_WINDOW = 15.0
OUTER_WINDOW = 40.0
HR_WINDOW = 10.0
CLUSTER = 1.5
RULE_SNAP = 2.0


def drawn_edges(pages, regions):
    """Edge candidates from artifact drawings near each page region:
    {page: (xs, ys, vrules, hrules)}; vrules/hrules are the thin rules themselves."""
    out = {}
    for page in pages:
        x0, top, x1, bottom = regions[page.number]
        xs, ys, vr, hr, fills = [], [], [], [], []
        for s in page.shapes:
            if s.kind == "image" or s.tag != "Artifact":
                continue
            if s.x1 < x0 - OUTER_WINDOW or s.x0 > x1 + OUTER_WINDOW:
                continue
            beside = min(s.bottom, bottom) - max(s.top, top) > 2.0
            if s.width <= 2.0 and s.height > s.width:
                if beside:
                    xs.append((s.x0 + s.x1) / 2)
                    vr.append(s)
            elif s.height <= 2.0 and s.width > s.height:
                y = (s.top + s.bottom) / 2
                if top - HR_WINDOW <= y <= bottom + HR_WINDOW and not _underline(s, page):
                    ys.append(y)
                    hr.append(s)
                    if top + TOL < y < bottom - TOL:
                        # only a border between rows tells where cell edges are; rules above or below the
                        # table may belong to a neighbouring box
                        xs += [s.x0, s.x1]
            elif s.filled and beside:
                fills.append(s)
        for s in fills:
            if not _paragraph_shading(s, fills):
                xs += [s.x0, s.x1]
                ys += [s.top, s.bottom]
        out[page.number] = (xs, ys, vr, hr)
    return out


def _underline(s, page):
    """A thin horizontal rule directly below a run of text and exactly as wide as it is an underline (a
    hyperlink), not a border."""
    y = (s.top + s.bottom) / 2
    run = [g for g in page.glyphs if not g.text.isspace() and g.bottom - 4 <= y <= g.bottom + 1.5
           and s.x0 < g.cx < s.x1]
    if not run:
        return False
    return abs(min(g.x0 for g in run) - s.x0) <= 1.5 and abs(max(g.x1 for g in run) - s.x1) <= 1.5


def _paragraph_shading(s, fills):
    """Word shades a paragraph inside a shaded cell with a second rectangle of the same colour, inset by
    the cell padding. That inner rectangle is not a cell edge."""
    for o in fills:
        if o is s or o.fill != s.fill:
            continue
        if o.x0 <= s.x0 - 1 and o.x1 >= s.x1 + 1 and o.top <= s.top + 0.5 and o.bottom >= s.bottom - 0.5:
            return True
    return False


def cluster(values, tol=CLUSTER):
    """[(centre, count)] of values grouped when within tol of the previous one."""
    groups = []
    for v in sorted(values):
        if groups and v - groups[-1][-1] <= tol:
            groups[-1].append(v)
        else:
            groups.append([v])
    return [(sum(g) / len(g), len(g)) for g in groups]


def _pick(cands, lo, hi, target):
    """The best-supported candidate between lo and hi (ties: closest to target), or None."""
    inside = [c for c in cands if lo - 0.5 < c < hi + 0.5]
    if not inside:
        return None
    best = max(cluster(inside, 1.0), key=lambda g: (g[1], -abs(g[0] - target)))
    return best[0]


def _content(row):
    return [c for c in row.cells if not c.continuation]


def column_bounds(rows, xs):
    """Column boundaries x0 < x1 < ... and their kinds ('drawn' or 'open'), and the cell padding."""
    exts = [e for row in rows for c in _content(row) if (e := c.extent())]
    if not exts:
        raise ConversionError(None, "table", "table without any content")
    lo, hi = min(e[0] for e in exts), max(e[2] for e in exts)
    left = _pick(xs, lo - OUTER_WINDOW, lo, lo - 5.4)
    right = _pick(xs, hi, hi + OUTER_WINDOW, hi + 5.4)
    left_kind, right_kind = ("drawn" if left is not None else "open"), ("drawn" if right is not None else "open")
    left = left if left is not None else lo - TOL
    right = right if right is not None else hi + TOL
    drawn = [c for c, _ in cluster([x for x in xs if left + CLUSTER < x < right - CLUSTER])]
    gaps = []
    for row in rows:
        if any(c.continuation for c in row.cells):
            continue
        cells = [c.extent() for c in row.cells]
        for k, (a, b) in enumerate(zip(cells, cells[1:])):
            if a is None or b is None:
                continue
            if b[0] <= a[2] + TOL:
                raise ConversionError(row.pages()[0] if row.pages() else None, "table",
                                      f"the text of neighbouring cells '{row.cells[k].texts()[:30]}' and "
                                      f"'{row.cells[k + 1].texts()[:30]}' overlaps")
            if not any(a[2] - 0.5 < x < b[0] + 0.5 for x in drawn):
                gaps.append((a[2], b[0]))
    opens = []
    for g in sorted(gaps):
        if opens and g[0] < opens[-1][1] and g[1] > opens[-1][0]:
            opens[-1] = (max(opens[-1][0], g[0]), min(opens[-1][1], g[1]))
        else:
            opens.append(g)
    bounds = [(left, left_kind)] + [(x, "drawn") for x in drawn] + [((a + b) / 2, "open") for a, b in opens] + \
             [(right, right_kind)]
    bounds.sort()
    xs_out = [b for b, _ in bounds]
    kinds = [k for _, k in bounds]
    pads = sorted(d for e in exts for d in [min((e[0] - b for b in xs_out if b <= e[0] + TOL), default=99)] if d < EDGE_WINDOW)
    pad = pads[len(pads) // 4] if pads else 5.4
    return xs_out, kinds, pad


def _has_ink(cell, page):
    """True when a cell prints at least one non-space glyph or a figure on `page`."""
    return any(g.page == page for g in cell.ink()) or any(f.page == page for f in cell.figures)


def _row_cells_on_page(cells, page):
    """Cells to measure a row's vertical extent on `page`: ignore whitespace-only cells when the row
    has printed content on that page (Word's empty paragraph mark can sit above the row's text)."""
    on_page = [c for c in cells if page in c.pages()]
    return [c for c in on_page if _has_ink(c, page)] or on_page


def row_bands(rows):
    """Before placing: each row's vertical band per page, from the tops and bottoms of its cells' text
    (the smallest bottom, so that a merged cell centred over several rows does not stretch it)."""
    for row in rows:
        bands = {}
        content = _content(row)
        for page in sorted({p for c in content for p in c.pages()}):
            for c in _row_cells_on_page(content, page):
                e = c.extent(page)
                if e:
                    b = bands.setdefault(page, [e[1], e[3]])
                    bands[page] = [min(b[0], e[1]), min(b[1], e[3])]
        row.ranges = {}
        row.bands = bands


class Evidence:
    """Drawn rules, as constraints on the placing of cells."""

    def __init__(self, rows, bounds, edges):
        self.bounds = bounds
        self.edges = edges
        self.rows = rows
        self.crossed = [self._crossed(row) for row in rows]

    def _crossed(self, row):
        """Interior boundaries that a drawn vertical rule crosses within this row's band."""
        out = set()
        for page, (top, bottom) in row.bands.items():
            vr = self.edges.get(page, ([], [], [], []))[2]
            h = max(bottom - top, 0.5)
            for s in vr:
                x = (s.x0 + s.x1) / 2
                if min(bottom, s.bottom) - max(top, s.top) < 0.5 * h:
                    continue
                for j in range(1, len(self.bounds) - 1):
                    if abs(x - self.bounds[j]) <= RULE_SNAP:
                        out.add(j)
        return out

    def separated(self, r, start, span):
        """True when a drawn horizontal rule separates rows r-1 and r over columns start..start+span."""
        above, below = self.rows[r - 1], self.rows[r]
        x0, x1 = self.bounds[start], self.bounds[start + span]
        for page in set(above.bands) & set(below.bands):
            lo, hi = above.bands[page][1], below.bands[page][0]
            covered = 0.0
            for s in self.edges.get(page, ([], [], [], []))[3]:
                y = (s.top + s.bottom) / 2
                if lo - TOL <= y <= hi + TOL:
                    covered += max(0.0, min(x1, s.x1) - max(x0, s.x0))
            if covered >= 0.5 * (x1 - x0):
                return True
        return False


def _fit_cost(ext, bs, be, pad):
    if ext is None:
        return 0.0
    x0, _, x1, _ = ext
    if x0 < bs - TOL or x1 > be + TOL:
        return None
    return min(abs(x0 - (bs + pad)), abs((x0 + x1) / 2 - (bs + be) / 2), abs((be - pad) - x1))


def place_row(r, row, above, ev, pad, implicit):
    """Chooses the columns of every cell of row r. Returns [(cell or None, start, span)]; None marks an
    implicit continuation of the cell above."""
    bounds = ev.bounds
    ncols = len(bounds) - 1
    content = _content(row)
    ncont = len(row.cells) - len(content)
    crossed = ev.crossed[r]
    col_sep = [ev.separated(r, k, 1) for k in range(ncols)] if (implicit and r > 0) else None
    found = []

    def go(i, col, used, acc, cost):
        if col == ncols:
            if i == len(content) and used == ncont:
                found.append((cost, list(acc)))
            return
        up = above.get(col)
        if up is not None and up.col == col and col + up.colspan <= ncols:
            if used < ncont:
                acc.append(("cont", col, up.colspan))
                go(i, col + up.colspan, used + 1, acc, cost)
                acc.pop()
            elif implicit and not ev.separated(r, col, up.colspan):
                acc.append(("implicit", col, up.colspan))
                go(i, col + up.colspan, used, acc, cost)
                acc.pop()
        if i == len(content):
            return
        ext = content[i].extent()
        for span in range(1, ncols - col + 1):
            if col + span - 1 in crossed and span > 1 and (col + span - 1) > col:
                break
            if col_sep is not None and span > 1 and len(set(col_sep[col:col + span])) > 1:
                break
            c = _fit_cost(ext, bounds[col], bounds[col + span], pad)
            if c is None:
                if ext is not None and ext[2] < bounds[col + span]:
                    break
                continue
            acc.append((content[i], col, span))
            go(i + 1, col + span, used, acc, cost + c)
            acc.pop()

    go(0, 0, 0, [], 0.0)
    page = row.pages()[0] if row.pages() else None
    if not found:
        raise ConversionError(page, "table", f"row with cells {[c.texts()[:30] for c in content]} cannot be placed on "
                              f"the {ncols}-column grid without a cell crossing a drawn rule or leaving its columns")
    found.sort(key=lambda f: f[0])
    shape = [[(s, n) for _, s, n in f[1]] for f in found[:2]]
    if len(found) > 1 and found[1][0] - found[0][0] < 0.5 and shape[0] != shape[1]:
        raise ConversionError(page, "table", f"row with cells {[c.texts()[:30] for c in content]} fits the grid in "
                              f"more than one way equally well; its merged cells cannot be placed exactly")
    return found[0][1]


def assign(rows, bounds, pad, edges):
    """Sets col/colspan/rowspan/origin on every cell, and puts each row's cells in column order.
    Implicit continuations get a placeholder continuation cell."""
    from .tablecells import Cell
    row_bands(rows)
    ev = Evidence(rows, bounds, edges)
    implicit = not any(c.continuation for row in rows for c in row.cells)
    above = {}
    for r, row in enumerate(rows):
        placing = place_row(r, row, above, ev, pad, implicit)
        explicit = iter(c for c in row.cells if c.continuation)
        cells, now = [], {}
        for what, start, span in placing:
            if what == "cont":
                cell = next(explicit)
            elif what == "implicit":
                cell = Cell(row.node, implicit=True)
            else:
                cell = what
            cell.row, cell.col, cell.colspan = r, start, span
            if cell.continuation:
                cell.origin = above[start]
                cell.origin.rowspan += 1
            origin = cell.origin or cell
            for c in range(start, start + span):
                now[c] = origin
            cells.append(cell)
        row.cells = cells
        above = now
    return ev


def row_ranges(rows, ys_by_page):
    """Vertical extent of every row on every page it occupies, with drawn or open edges. Uses the cells
    that are not merged vertically (a merged cell's text is centred over all its rows)."""
    spans = {}
    for row in rows:
        cells = [c for c in row.cells if not c.continuation and c.rowspan == 1] or \
                [c for c in row.cells if not c.continuation]
        for page in sorted({p for c in cells for p in c.pages()}):
            for cell in _row_cells_on_page(cells, page):
                e = cell.extent(page)
                if e:
                    lo, hi = spans.get((id(row), page), (e[1], e[3]))
                    spans[(id(row), page)] = (min(lo, e[1]), max(hi, e[3]))
    by_page = {}
    for row in rows:
        for page in sorted(p for (rid, p) in spans if rid == id(row)):
            by_page.setdefault(page, []).append((row, spans[(id(row), page)]))
    for page, items in by_page.items():
        ys = ys_by_page.get(page, [])
        items.sort(key=lambda it: it[1][0])
        edges = []
        top0 = items[0][1][0]
        b = _pick(ys, top0 - EDGE_WINDOW, top0, top0 - 3)
        edges.append(b if b is not None else top0 - TOL)
        for (_, a), (_, nb) in zip(items, items[1:]):
            if a[1] > nb[0] + TOL:
                raise ConversionError(page, "table", "two rows of the table overlap vertically")
            mid = (a[1] + nb[0]) / 2
            b = _pick(ys, a[1] - 0.5, nb[0] + 0.5, mid)
            edges.append(b if b is not None else mid)
        bot = items[-1][1][1]
        b = _pick(ys, bot - 0.5, bot + EDGE_WINDOW, bot + 3)
        edges.append(b if b is not None else bot + TOL)
        for i, (row, _) in enumerate(items):
            row.ranges[page] = [edges[i], edges[i + 1]]


def cell_boxes(rows, bounds):
    """Each origin cell's box on every page, from its columns and the rows it spans."""
    for r, row in enumerate(rows):
        for cell in row.cells:
            if cell.continuation:
                continue
            covered = rows[r:r + cell.rowspan]
            pages = sorted({p for rw in covered for p in rw.ranges})
            for page in pages:
                tops = [rw.ranges[page][0] for rw in covered if page in rw.ranges]
                bots = [rw.ranges[page][1] for rw in covered if page in rw.ranges]
                cell.boxes[page] = [bounds[cell.col], min(tops), bounds[cell.col + cell.colspan], max(bots)]


def check_cells(rows):
    """Every printed glyph of a cell lies inside the cell's box."""
    for row in rows:
        for cell in row.cells:
            for g in cell.ink():
                box = cell.boxes.get(g.page)
                if box is None or not (box[0] - TOL <= g.cx <= box[2] + TOL and box[1] - TOL <= g.cy <= box[3] + TOL):
                    raise ConversionError(g.page, "table", f"glyph {g.text!r} of cell '{cell.texts()[:40]}' lies outside "
                                          f"the cell's box {box}")


def check_rules(rows, edges):
    """A merged cell must not be crossed by a drawn rule (which would mean the merge is wrong)."""
    for row in rows:
        for cell in row.cells:
            if cell.continuation or (cell.colspan == 1 and cell.rowspan == 1):
                continue
            for page, (x0, top, x1, bottom) in cell.boxes.items():
                _, _, vr, hr = edges.get(page, ([], [], [], []))
                for s in vr:
                    x = (s.x0 + s.x1) / 2
                    overlap = min(bottom, s.bottom) - max(top, s.top)
                    if x0 + RULE_SNAP < x < x1 - RULE_SNAP and overlap > 0.5 * (bottom - top):
                        raise ConversionError(page, "table", f"merged cell '{cell.texts()[:40]}' is crossed by a drawn "
                                              f"vertical rule at x={x:.1f}")
                if cell.rowspan > 1:
                    for s in hr:
                        y = (s.top + s.bottom) / 2
                        overlap = min(x1, s.x1) - max(x0, s.x0)
                        if top + RULE_SNAP < y < bottom - RULE_SNAP and overlap > 0.5 * (x1 - x0):
                            raise ConversionError(page, "table", f"merged cell '{cell.texts()[:40]}' is crossed by a "
                                                  f"drawn horizontal rule at y={y:.1f}")


def check_area(rows, pages, owners):
    """Every glyph inside the table's area on a page belongs to one of its cells (or a figure in a cell)."""
    for page in pages:
        boxes = [c.boxes[page.number] for row in rows for c in row.cells if page.number in c.boxes]
        if not boxes:
            continue
        x0, top = min(b[0] for b in boxes), min(b[1] for b in boxes)
        x1, bottom = max(b[2] for b in boxes), max(b[3] for b in boxes)
        for g in page.glyphs:
            if g.text.isspace() or not (x0 + TOL < g.cx < x1 - TOL and top + TOL < g.cy < bottom - TOL):
                continue
            if id(g.owner) not in owners:
                raise ConversionError(page.number, "table", f"glyph {g.text!r} at ({g.x0:.1f}, {g.top:.1f}) lies inside "
                                      f"the table area but is not part of any cell")
