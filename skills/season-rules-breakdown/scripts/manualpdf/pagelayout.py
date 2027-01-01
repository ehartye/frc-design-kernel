"""Layout-based conversion for PDFs whose tag tree holds only container/page shells.

Handles PDFs whose StructTreeRoot contains only shell nodes (StructTreeRoot, Document, Part, Sect,
Art, Div) and zero semantic block tags (P, H*, L, LI, Table, TR, TD, TH). PDFs with no StructTreeRoot
are still refused by structure.read_structure, and semantic Word-tagged PDFs stay on the tag-tree path.
"""
import html
import os
import re
import statistics
from collections import Counter

from . import CONVERTER_VERSION, figures as figmod, furniture, layoutsplit, markdown, preflight, tablecheck
from .blocks import WHITE, Block
from .errors import ConversionError
from .glyphs import countable, is_bold_font
from .structure import Node
from .textflow import mark_strikes, plain_text, struck_runs, to_html

_PAGE_PAT = re.compile(
    r"(?:\bpage\s+\d+\s*(?:/|of)\s*\d+|\|\|\s*page\s+\d+|\b\d+\s+of\s+\d+\s*$|powered\s+by\s+tcpdf)",
    re.IGNORECASE,
)
_BOILER_PAT = re.compile(
    r"(?:©|all\s+rights\s+reserved|registered\s+trademark|https?://|www\.)",
    re.IGNORECASE,
)
_TOC_DOTS = re.compile(r"\.{4,}\s*\d+\s*$")
_LIST_START = re.compile(r"^(?:[A-Z]\.\s|\d+\.\s|[•●▪■➢❖–-]\s)")
_RULE_START = re.compile(r"^([A-Z]{1,2}\d{1,3}(?:-[A-Z])?)(?=[.\s]|$)")
_RULE_HEADING = re.compile(r"^\d+(?:\.\d+)+\s+([A-Z]{1,2}\d{1,3}(?:-[A-Z])?)\s*$")
_SECTION_HEADING = re.compile(r"^\d+(?:\.\d+)+\s+\S")
_FIG_CAPTION = re.compile(r"^Figure\s+\d")
_TABLE_CAPTION = re.compile(r"^Table\s+\d")
_VIOLATION_START = re.compile(r"^(?:violation|note|warning|caution)\s*:", re.IGNORECASE)
_HEAVY_FONT = ("bold", "black", "heavy", "medium", "semibold", "demibold")
_LIGHT_FONT = ("light", "regular", "roman", "thin")


def _norm_furniture(text):
    return re.sub(r"\s+", " ", re.sub(r"\d+", "#", text)).strip().lower()


def _group_lines(glyphs, y_tol=2.5):
    """Groups glyphs into printed lines by vertical overlap, sorted top-to-bottom, left-to-right."""
    if not glyphs:
        return []
    lines = []
    for g in sorted(glyphs, key=lambda g: (round(g.bottom, 1), g.x0)):
        best = None
        for line in reversed(lines[-6:]):
            overlap = min(line[1], g.bottom) - max(line[0], g.top)
            min_h = max(0.5, min(line[1] - line[0], g.bottom - g.top))
            if overlap >= 0.35 * min_h or abs(line[1] - g.bottom) <= y_tol:
                best = line
                break
        if best is not None:
            best[0], best[1] = min(best[0], g.top), max(best[1], g.bottom)
            best[2].append(g)
        else:
            lines.append([g.top, g.bottom, [g]])
    out = []
    for top, bottom, gs in lines:
        gs.sort(key=lambda g: (g.x0, g.i))
        text = re.sub(r"\s+", " ", "".join(g.text for g in gs)).strip()
        if text:
            out.append((top, bottom, text, gs))
    return sorted(out, key=lambda ln: (ln[0], ln[3][0].x0))


def _body_size(source):
    sizes = [round(g.size, 1) for p in source.pages for g in p.glyphs if not g.text.isspace() and g.size > 2]
    return statistics.median(sizes) if sizes else 10.0


def _is_furniture_line(name, text, norm, counts, min_rep, max_sz, median_sz):
    """True when a margin-band line is running furniture (never swallows section/rule headings)."""
    if _SECTION_HEADING.match(text) or _RULE_HEADING.match(text) or _RULE_START.match(text):
        return False
    is_page = bool(_PAGE_PAT.search(text))
    is_boiler = bool(_BOILER_PAT.search(text)) and (name == "footer" or counts[name][norm] >= 2)
    is_rep = len(norm) >= 2 and counts[name][norm] >= min_rep
    is_lone_mark = name == "footer" and text in ("®", "™") and max_sz <= median_sz * 0.9
    return is_page or is_boiler or is_rep or is_lone_mark


def collect_furniture(source):
    """Detects running header/footer lines in margin bands without relying on PDF Artifact tags."""
    min_rep = max(3, int(0.05 * source.page_count))
    per_page, counts = [], {"header": Counter(), "footer": Counter()}
    for page in source.pages:
        bands = {"header": [], "footer": []}
        for g in page.glyphs:
            band = furniture.in_band(page, g.top, g.bottom)
            if band:
                bands[band].append(g)
        hdr, ftr = _group_lines(bands["header"]), _group_lines(bands["footer"])
        for name, lns in (("header", hdr), ("footer", ftr)):
            for norm in {_norm_furniture(t) for _, _, t, _ in lns if len(_norm_furniture(t)) >= 2}:
                counts[name][norm] += 1
        per_page.append((page, hdr, ftr))
    median_sz = _body_size(source)
    pages, removed = [], []
    for page, hdr, ftr in per_page:
        chosen = {"header": [], "footer": []}
        for name, lns in (("header", hdr), ("footer", ftr)):
            for top, _, text, gs in lns:
                max_sz = max((g.size for g in gs if not g.text.isspace()), default=median_sz)
                if _is_furniture_line(name, text, _norm_furniture(text), counts, min_rep, max_sz, median_sz):
                    chosen[name].append((top, text, gs))
                    for g in gs:
                        g.owner = "furniture"
        label, value = furniture.printed_number(chosen["footer"])
        pages.append({
            "page": page.number,
            "header_lines": [t for _, t, _ in chosen["header"]],
            "footer_lines": [t for _, t, _ in chosen["footer"]],
            "printed_number": label,
            "printed_value": value,
        })
        for s in page.shapes:
            if s.kind == "image" and s.tag == "Artifact":
                removed.append({"page": page.number, "kind": "image", "name": s.name,
                                "bbox": [round(s.x0, 2), round(s.top, 2), round(s.x1, 2), round(s.bottom, 2)],
                                "reason": "decorative (marked as an artifact, not part of the document structure)"})
    return pages, removed


def _cluster_coords(values, tol=0.8):
    vals = sorted(values)
    if not vals:
        return []
    groups = [[vals[0]]]
    for v in vals[1:]:
        if v - groups[-1][-1] <= tol:
            groups[-1].append(v)
        else:
            groups.append([v])
    return [round(sum(g) / len(g), 2) for g in groups]


def _snap_idx(val, edges):
    return min(range(len(edges)), key=lambda i: abs(edges[i] - val))


def _cell_html(glyphs):
    return "<br>".join(p for _, _, _, gs in _group_lines(glyphs) if (p := to_html(gs)))


def _build_grid_cells(raw_cells, x_edges, y_edges, page_num):
    """Snaps raw cell boxes to column/row edges and verifies exact tiling."""
    nrows, ncols = len(y_edges) - 1, len(x_edges) - 1
    cells, seen = [], set()
    for b in raw_cells.values():
        c0, c1 = _snap_idx(b[0], x_edges), _snap_idx(b[2], x_edges)
        r0, r1 = _snap_idx(b[1], y_edges), _snap_idx(b[3], y_edges)
        if c1 <= c0 or r1 <= r0:
            return None
        for r in range(r0, r1):
            for c in range(c0, c1):
                if (r, c) in seen:
                    return None
                seen.add((r, c))
        cells.append({
            "row": r0, "col": c0, "rowspan": r1 - r0, "colspan": c1 - c0,
            "boxes": {str(page_num): [x_edges[c0], y_edges[r0], x_edges[c1], y_edges[r1]]},
            "pages": [page_num], "text": "", "glyphs": {}, "figures": [], "_gs": [],
        })
    return cells if len(seen) == nrows * ncols else None


def _assign_cell_glyphs(cells, region, page):
    """Maps every unowned glyph in the table region to exactly one cell; returns False if ambiguous."""
    pstr = str(page.number)
    in_region = [g for g in page.glyphs if g.owner is None and countable(g.text)
                 and region[0] + 1 < g.cx < region[2] - 1 and region[1] + 1 < g.cy < region[3] - 1]
    assigned = {}
    for g in in_region:
        homes = [c for c in cells
                 if c["boxes"][pstr][0] - 1 <= g.cx <= c["boxes"][pstr][2] + 1
                 and c["boxes"][pstr][1] - 1 <= g.cy <= c["boxes"][pstr][3] + 1]
        if len(homes) != 1:
            return False
        assigned.setdefault(id(homes[0]), []).append(g)
    non_empty = 0
    for c in cells:
        gs = assigned.get(id(c), [])
        cb = c["boxes"][pstr]
        spaces = [g for g in page.glyphs if g.owner is None and g.text.isspace()
                  and cb[0] - 1 <= g.cx <= cb[2] + 1 and cb[1] - 1 <= g.cy <= cb[3] + 1]
        c["_gs"] = sorted(gs + spaces, key=lambda g: g.i)
        non_empty += bool(gs)
    return non_empty >= 2


def _extract_table_record(pdf_table, page, tid):
    """Converts one pdfplumber Table into a validated table record, or None if not a clean grid."""
    raw_cells = {tuple(round(float(v), 2) for v in b): b
                 for row in pdf_table.rows for b in row.cells if b is not None}
    if not raw_cells:
        return None
    x_edges = _cluster_coords([b[0] for b in raw_cells.values()] + [b[2] for b in raw_cells.values()])
    y_edges = _cluster_coords([b[1] for b in raw_cells.values()] + [b[3] for b in raw_cells.values()])
    nrows, ncols = len(y_edges) - 1, len(x_edges) - 1
    if nrows < 1 or ncols < 1 or (nrows == 1 and ncols == 1):
        return None
    region = [x_edges[0], y_edges[0], x_edges[-1], y_edges[-1]]
    if region[2] - region[0] < 20 or region[3] - region[1] < 12:
        return None
    if any(g.owner == "furniture" and countable(g.text)
           and region[0] + 1 < g.cx < region[2] - 1 and region[1] + 1 < g.cy < region[3] - 1
           for g in page.glyphs):
        return None
    grid_cells = _build_grid_cells(raw_cells, x_edges, y_edges, page.number)
    if grid_cells is None:
        return None
    grid_cells = layoutsplit.split_unruled_cells(grid_cells, x_edges, page)
    if not _assign_cell_glyphs(grid_cells, region, page):
        return None
    rows = [[] for _ in range(nrows)]
    for c in sorted(grid_cells, key=lambda c: (c["row"], c["col"])):
        rows[c["row"]].append(c)
    rec = {
        "id": f"t{tid}", "pages": [page.number], "cols": ncols, "rows": nrows,
        "column_edges": [{"x": x} for x in x_edges], "regions": {str(page.number): region},
        "grid": rows, "repeated_header_rows": [], "tag_tables_joined": 1, "caption": None, "html": "",
    }
    if tablecheck.check_grid(rec) or tablecheck.check_rules(rec, _SinglePage(page)):
        return None
    pstr = str(page.number)
    for row in rows:
        for c in row:
            gs = c.pop("_gs")
            ink = [g for g in gs if countable(g.text)]
            for g in gs:
                g.owner = rec["id"]
            c["text"] = _cell_html(gs)
            c["glyphs"] = {pstr: "".join(ch for g in ink for ch in countable(g.text))} if ink else {}
            c["pages"] = [page.number] if ink else []
    rec["html"] = _format_table_html(rows)
    return rec


class _SinglePage:
    def __init__(self, page):
        self._page = page

    def page(self, n):
        return self._page


def _format_table_html(grid):
    lines = ["<table>"]
    for row in grid:
        cells = []
        for c in row:
            attrs = (f' rowspan="{c["rowspan"]}"' if c["rowspan"] > 1 else "") + \
                    (f' colspan="{c["colspan"]}"' if c["colspan"] > 1 else "")
            tag = "th" if c["row"] == 0 else "td"
            cells.append(f"<{tag}{attrs}>{c['text']}</{tag}>")
        lines.append("<tr>" + "".join(cells) + "</tr>")
    return "\n".join(lines + ["</table>"])


def detect_tables(source):
    """Finds validated tables per page using pdfplumber and marks their glyphs owned."""
    records = []
    for page in source.pages:
        pdf_page = source.pdf.pages[page.number - 1]
        found = pdf_page.find_tables()
        pdf_page.flush_cache()
        for tb in found:
            rec = _extract_table_record(tb, page, len(records) + 1)
            if rec is not None:
                records.append(rec)
    return records


def _overlap_area(a, b):
    return max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[1], b[1]))


def _cell_containing(bbox, table_records, page_num):
    cx, cy, pstr = (bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2, str(page_num)
    for t in table_records:
        reg = t["regions"].get(pstr)
        if not reg or not (reg[0] - 2 <= cx <= reg[2] + 2 and reg[1] - 2 <= cy <= reg[3] + 2):
            continue
        for row in t["grid"]:
            for c in row:
                cb = c["boxes"].get(pstr)
                if cb and cb[0] - 2 <= cx <= cb[2] + 2 and cb[1] - 2 <= cy <= cb[3] + 2:
                    return t, c
    return None, None


def detect_figures(source, table_records):
    """Detects image figures per page, merging overlapping images and assigning cell images."""
    figures = []
    for page in source.pages:
        raw_boxes = []
        for s in page.shapes:
            if s.kind != "image" or s.tag == "Artifact":
                continue
            box = [max(0.0, s.x0), max(0.0, s.top), min(page.width, s.x1), min(page.height, s.bottom)]
            w, h = box[2] - box[0], box[3] - box[1]
            if w < 8 or h < 8 or (w >= 0.90 * page.width and h >= 0.90 * page.height):
                continue
            raw_boxes.append((box, s))
        parent = list(range(len(raw_boxes)))

        def find(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        for i in range(len(raw_boxes)):
            for j in range(i + 1, len(raw_boxes)):
                if _overlap_area(raw_boxes[i][0], raw_boxes[j][0]) > 4.0:
                    parent[find(i)] = find(j)
        groups = {}
        for i, item in enumerate(raw_boxes):
            groups.setdefault(find(i), []).append(item)
        page_figs = []
        for items in groups.values():
            fig = figmod.Figure(page.number, "image")
            for box, s in items:
                fig.grow(*box)
                fig.objects.append(s)
            page_figs.append(fig)
        page_figs.sort(key=lambda f: (round(f.bbox[1], 1), round(f.bbox[0], 1)))
        for n, fig in enumerate(page_figs, start=1):
            fig.id, fig.file, fig.top = f"p{page.number}-{n}", f"figures/p{page.number}-{n}.png", fig.bbox[1]
            t, cell = _cell_containing(fig.bbox, table_records, page.number)
            if cell is not None:
                cell["figures"].append(fig.id)
                img = f'<img src="{html.escape(fig.file, quote=True)}" alt="{html.escape(markdown.figure_alt(fig), quote=True)}">'
                cell["text"] = f"{cell['text']}<br>{img}" if cell["text"] else img
                t["html"] = _format_table_html(t["grid"])
            x0, top, x1, bottom = fig.bbox
            for g in page.glyphs:
                if g.owner is None and x0 - 1 <= g.cx <= x1 + 1 and top - 1 <= g.icy <= bottom + 1:
                    g.owner = fig
                    fig.labels.append(g)
            figures.append(fig)
    return figures


def _is_boxed_line(glyphs, fills):
    ink = [g for g in glyphs if not g.text.isspace()]
    if not ink:
        return False
    x0, x1, first = min(g.x0 for g in ink), max(g.x1 for g in ink), ink[0]
    return any(s.x0 <= x0 + 2 and s.x1 >= x1 - 2 and s.top <= first.cy <= s.bottom for s in fills)


def _bold_prefix_len(glyphs):
    """Returns leading rule-key length when set in a heavier font than its following body text."""
    ink = [g for g in glyphs if not g.text.isspace()]
    m = _RULE_START.match("".join(g.text for g in glyphs).strip()) if ink else None
    if not m or len(ink) <= len(m.group(1)):
        return 0
    key = m.group(1)
    key_fonts, rest_font = [g.font.lower() for g in ink[:len(key)]], ink[len(key)].font.lower()
    if all(is_bold_font(f) for f in key_fonts):
        return 0
    if all(any(w in f for w in _HEAVY_FONT) for f in key_fonts) and any(w in rest_font for w in _LIGHT_FONT):
        return len(key)
    return 0


def _line_kind(text, glyphs, body_sz):
    if _TOC_DOTS.search(text):
        return "toc"
    ink = [g for g in glyphs if not g.text.isspace()]
    if not ink:
        return "para"
    max_sz = max(g.size for g in ink)
    if _RULE_HEADING.match(text) and (max_sz >= body_sz * 1.1 or len(text) <= 40):
        return "heading"
    if max_sz >= body_sz * 1.15 and len(text) <= 120 and not _RULE_START.match(text):
        return "heading"
    return "item" if _LIST_START.match(text) else "para"


def _same_paragraph(prev_ln, cur_ln, prev_kind, cur_kind, prev_boxed, cur_boxed, body_sz):
    if prev_kind not in ("para", "item") or cur_kind != "para" or prev_boxed != cur_boxed:
        return False
    _, pbot, ptext, pgs = prev_ln
    ctop, _, ctext, cgs = cur_ln
    first_ink = next(g for g in cgs if not g.text.isspace())
    if _RULE_START.match(ctext) and (_bold_prefix_len(cgs) or is_bold_font(first_ink.font)):
        return False
    if any(p.match(ctext) for p in (_FIG_CAPTION, _TABLE_CAPTION, _VIOLATION_START)):
        return False
    if _FIG_CAPTION.match(ptext) or _TABLE_CAPTION.match(ptext):
        return False
    gap = ctop - pbot
    if gap > max(6.0, 0.85 * body_sz) or gap < -body_sz:
        return False
    return abs(min(g.x0 for g in cgs if not g.text.isspace()) - min(g.x0 for g in pgs if not g.text.isspace())) <= 12.0


def build_blocks(source, table_records, figures):
    """Builds ordered blocks (headings, paragraphs, boxes, tables, standalone figures) across all pages."""
    body_sz = _body_size(source)
    cell_figs = {fid for t in table_records for row in t["grid"] for c in row for fid in c["figures"]}
    tables_by_page, figs_by_page = {}, {}
    for t in table_records:
        for p in t["pages"]:
            tables_by_page.setdefault(p, []).append(t)
    for f in figures:
        if f.id not in cell_figs:
            figs_by_page.setdefault(f.page, []).append(f)
    all_blocks, seq = [], 0
    for page in source.pages:
        fills = [s for s in page.shapes if s.kind == "rect" and s.filled and s.fill is not None and s.fill not in WHITE
                 and s.height >= 3 and s.width < 0.95 * page.width and s.height < 0.5 * page.height]
        obstacles = [t["regions"][str(page.number)] for t in tables_by_page.get(page.number, ())]
        obstacles += [f.bbox for f in figs_by_page.get(page.number, ())]
        page_blocks, cur_blk, prev_ln, prev_kind, prev_boxed = [], None, None, None, False
        for ln in _group_lines([g for g in page.glyphs if g.owner is None]):
            top, _, text, gs = ln
            kind = _line_kind(text, gs, body_sz)
            boxed = kind in ("para", "item") and _is_boxed_line(gs, fills)
            blocked = prev_ln is not None and any(prev_ln[1] - 1 <= ob[1] and ob[3] <= top + 1 for ob in obstacles)
            if cur_blk is not None and not blocked and _same_paragraph(
                    prev_ln, ln, prev_kind, kind, prev_boxed, boxed, body_sz):
                cur_blk.glyphs.extend(gs)
            else:
                seq += 1
                cur_blk = Block(kind, Node("H2", "H2", page.number) if kind == "heading" else None, seq)
                cur_blk.glyphs, cur_blk.boxed = list(gs), boxed
                cur_blk.place(page.number, top)
                if kind in ("para", "item"):
                    cur_blk.bold_prefix = _bold_prefix_len(gs)
                page_blocks.append(cur_blk)
            for g in gs:
                g.owner = cur_blk
            prev_ln, prev_kind, prev_boxed = ln, kind, boxed
        for t in tables_by_page.get(page.number, ()):
            seq += 1
            b = Block("table", None, seq)
            b.record = t
            b.place(t["pages"][0], t["regions"][str(t["pages"][0])][1], t["pages"][-1])
            page_blocks.append(b)
        for f in figs_by_page.get(page.number, ()):
            seq += 1
            b = Block("figure", None, seq)
            b.figure = f
            b.place(f.page, f.bbox[1])
            page_blocks.append(b)
        all_blocks.extend(sorted(page_blocks, key=lambda b: (b.top if b.top is not None else 0, b.seq)))
    return _join_adjacent_tables(all_blocks, table_records)


def _join_adjacent_tables(blocks, table_records):
    """Joins consecutive tables across pages when identical columns sit back-to-back with no body between."""
    joined, skip_ids, i = [], set(), 0
    while i < len(blocks):
        b = blocks[i]
        if b.kind == "table" and i + 1 < len(blocks) and blocks[i + 1].kind == "table":
            a_rec, b_rec = b.record, blocks[i + 1].record
            if b_rec["pages"][0] == a_rec["pages"][-1] + 1 and a_rec["cols"] == b_rec["cols"]:
                _merge_table_records(a_rec, b_rec)
                b.place(a_rec["pages"][0], b.top, a_rec["pages"][-1])
                skip_ids.add(b_rec["id"])
                blocks.pop(i + 1)
                continue
        joined.append(b)
        i += 1
    if skip_ids:
        table_records[:] = [t for t in table_records if t["id"] not in skip_ids]
        for k, t in enumerate(table_records, start=1):
            t["id"] = f"t{k}"
    return joined


def _merge_table_records(a, b):
    edges = [e["x"] for e in a["column_edges"]]
    row_off = len(a["grid"])
    for row in b["grid"]:
        for c in row:
            c["row"] += row_off
            for pstr, cb in c["boxes"].items():
                cb[0], cb[2] = edges[c["col"]], edges[c["col"] + c["colspan"]]
        a["grid"].append(row)
    for pstr, reg in b["regions"].items():
        a["regions"][pstr] = [edges[0], reg[1], edges[-1], reg[3]]
    a["rows"] = len(a["grid"])
    a["pages"] = sorted(set(a["pages"]) | set(b["pages"]))
    a["tag_tables_joined"] += b["tag_tables_joined"]
    a["html"] = _format_table_html(a["grid"])


def _captions(blocks):
    for i, b in enumerate(blocks):
        if b.kind == "figure":
            for j in (i - 1, i + 1):
                if 0 <= j < len(blocks) and blocks[j].kind in ("para", "item"):
                    t = plain_text(blocks[j].glyphs)
                    if _FIG_CAPTION.match(t):
                        b.figure.caption = t
                        break
        elif b.kind == "table" and i > 0 and blocks[i - 1].kind in ("para", "item"):
            t = plain_text(blocks[i - 1].glyphs)
            if _TABLE_CAPTION.match(t):
                b.caption = b.record["caption"] = t


def _check_glyphs(source):
    lost = {}
    for page in source.pages:
        for g in page.glyphs:
            if g.problem:
                raise ConversionError(page.number, f"glyph {g.raw!r} at ({g.x0:.1f}, {g.top:.1f})", g.problem)
            if g.owner is None and not g.text.isspace():
                lost.setdefault(page.number, []).append(g)
    if lost:
        page, gs = sorted(lost.items())[0]
        raise ConversionError(page, "unplaced characters", f"{len(gs)} printed characters belong to no text, table, "
                              f"figure or header/footer: {''.join(g.text for g in gs)[:80]!r} "
                              f"at ({gs[0].x0:.1f}, {gs[0].top:.1f})")


def _struck(glyphs):
    by_page = {}
    for g in glyphs:
        by_page.setdefault(g.page, []).append(g)
    return [(gs[0], t) for _, gs in sorted(by_page.items())
            for t in struck_runs(sorted(gs, key=lambda g: g.i))]


def build(source):
    """Converts a page-shell-only PDF using layout analysis. Returns (md, record, figures, source)."""
    struck = [g for page in source.pages for g in mark_strikes(page)]
    pages, removed = collect_furniture(source)
    table_records = detect_tables(source)
    figures = detect_figures(source, table_records)
    blocks = build_blocks(source, table_records, figures)
    _captions(blocks)
    _check_glyphs(source)
    notes, failures = furniture.check_numbers(pages, source.page_count)
    if failures:
        raise ConversionError(None, "page numbers", "; ".join(failures))
    md = markdown.write(blocks, source.page_count, {f.id: f for f in figures})
    rules = []
    for b in blocks:
        if b.kind in ("para", "item"):
            m = _RULE_START.match(plain_text(b.glyphs))
            if m and (b.bold_prefix or is_bold_font(next(g for g in b.glyphs if not g.text.isspace()).font)):
                rules.append({"key": m.group(1), "headline": "", "page": b.page})
        elif b.kind == "heading":
            m = _RULE_HEADING.match(plain_text(b.glyphs))
            if m:
                rules.append({"key": m.group(1), "headline": "", "page": b.page})
    record = {
        "source": {"file": os.path.basename(source.path), "sha256": source.sha256, "page_count": source.page_count},
        "converter": {"version": CONVERTER_VERSION, "libraries": preflight.versions()},
        "page_numbering": notes,
        "pages": pages,
        "tables": [{k: v for k, v in t.items() if k != "html"} for t in table_records],
        "figures": [{"id": f.id, "file": f.file, "page": f.page, "kind": f.kind,
                     "bbox": [round(v, 2) for v in f.bbox], "caption": f.caption,
                     "labels": figmod.label_lines(f),
                     "label_glyphs": "".join(ch for g in f.labels for ch in countable(g.text)),
                     "alt_text_in_pdf": f.alt} for f in figures],
        "removed": removed,
        "rules": rules,
        "struck_out": [{"page": g.page, "text": t} for g, t in _struck(struck)],
        "coloured_text": [],
        "paragraph_breaks": [],
        "structure_repairs": [{"page": 1, "element": "StructTreeRoot",
                               "repair": "tag tree contains only container/page shells; converted by page layout"}],
    }
    return md, record, figures, source
