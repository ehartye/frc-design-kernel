"""Text printed in side-by-side columns: one table row, one cell per column.

Word prints a borderless layout table or a run of text columns column by column: the page draws the
first column top to bottom, then jumps back up and to the right for the next. Nothing else in a manual
does that, so such a run of paragraphs is written as a table with one row and one cell per column (the
column's paragraphs separated by <br>, as in any cell: cellbreaks.py). Its column edges are open edges
midway between the columns.
"""
from . import cellbreaks
from .blocks import Block
from .glyphs import countable
from .textflow import plain_text, to_html

GAP = 2.0


def _box(block):
    ink = [g for g in block.glyphs if not g.text.isspace() and g.page == block.page]
    return min(g.x0 for g in ink), min(g.top for g in ink), max(g.x1 for g in ink), max(g.bottom for g in ink)


def _text_block(b):
    return b.kind in ("para", "item") and not b.boxed and b.last_page == b.page


def _jump(prev, b):
    """True when b starts above prev and to its right on the same page (a new column)."""
    if not (_text_block(prev) and _text_block(b)) or prev.page != b.page:
        return False
    p, q = _box(prev), _box(b)
    return q[1] < p[1] - GAP and q[0] > p[2] + GAP


def _columns(blocks, j, lo):
    """The columns of the layout whose second column starts at blocks[j] (first column not before
    blocks[lo]): (start, end, columns)."""
    top, x = _box(blocks[j])[1], _box(blocks[j])[0]
    i = j
    while i > lo and _text_block(blocks[i - 1]) and blocks[i - 1].page == blocks[j].page and \
            _box(blocks[i - 1])[1] >= top - GAP and _box(blocks[i - 1])[2] <= x + GAP:
        i -= 1
    columns, current, k = [blocks[i:j]], [blocks[j]], j + 1
    prev_right = max(_box(p)[2] for p in columns[-1])
    while k < len(blocks):
        b = blocks[k]
        if _jump(blocks[k - 1], b) and _box(b)[1] >= top - GAP:
            columns.append(current)
            prev_right = max(_box(p)[2] for p in columns[-1])
            current = [b]
        elif _text_block(b) and b.page == blocks[j].page and _box(b)[0] > prev_right - GAP and \
                _box(b)[1] >= _box(current[-1])[1] - GAP:
            current.append(b)
        else:
            break
        k += 1
    columns.append(current)
    return i, k, columns


def _record(columns, index_no):
    boxes = [[_box(b) for b in col] for col in columns]
    spans = [(min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs)) for bs in boxes]
    top, bottom = min(s[1] for s in spans) - 1, max(s[3] for s in spans) + 1
    edges = [spans[0][0] - 1] + [(spans[k][2] + spans[k + 1][0]) / 2 for k in range(len(spans) - 1)] + [spans[-1][2] + 1]
    page = str(columns[0][0].page)
    cells, tds, breaks = [], [], []
    paras = [[[("glyphs", b.glyphs)] for b in col] for col in columns]
    boxes = [{columns[0][0].page: (edges[c], top, edges[c + 1], bottom)} for c in range(len(columns))]
    cols = cellbreaks.columns_of(zip(paras, boxes))
    for c, col in enumerate(columns):
        def note(kind, reason, before, after, c=c):
            breaks.append({"row": 0, "col": c, "page": columns[0][0].page, "kind": kind,
                           "br": kind in ("paragraph", "line"), "reason": reason,
                           "before": plain_text(before)[-40:], "after": plain_text(after)[:40]})
        entries = cellbreaks.lines_of_cell(paras[c], boxes[c], cols, note)
        text = cellbreaks.join(to_html([g for _, gs in e for g in gs]) for e in entries)
        chars = "".join(ch for b in col for g in b.glyphs for ch in countable(g.text))
        cells.append({"text": text, "th": False, "row": 0, "col": c, "rowspan": 1, "colspan": 1,
                      "pages": [columns[0][0].page],
                      "boxes": {page: [round(edges[c], 2), round(top, 2), round(edges[c + 1], 2), round(bottom, 2)]},
                      "glyphs": {page: chars}, "figures": []})
        tds.append(f"<td>{text}</td>")
    return {
        "id": f"t{index_no}", "caption": None, "pages": [columns[0][0].page], "rows": 1, "cols": len(columns),
        "layout": True, "tag_tables_joined": 0,
        "column_edges": [{"x": round(x, 2), "kind": "open"} for x in edges],
        "regions": {page: [round(edges[0], 2), round(top, 2), round(edges[-1], 2), round(bottom, 2)]},
        "split_rows_joined": [], "cell_breaks": breaks, "repeated_header_rows": [], "grid": [cells],
        "html": "<table>\n<tr>" + "".join(tds) + "</tr>\n</table>",
    }


def replace(blocks):
    """Replaces each run of side-by-side columns of text with one table block (record without id)."""
    out, k = [], 0
    while k < len(blocks):
        j = next((m for m in range(k + 1, len(blocks)) if _jump(blocks[m - 1], blocks[m])), None)
        if j is None:
            out += blocks[k:]
            break
        i, end, columns = _columns(blocks, j, k)
        out += blocks[k:i]
        t = Block("table", None, 0)
        t.place(columns[0][0].page, min(_box(b)[1] for b in columns[0]))
        t.record = columns
        out.append(t)
        k = end
    return out


def make_record(block, index_no):
    """The conversion.json record of a layout table block (its columns are stored in block.record)."""
    return _record(block.record, index_no)
