"""Audit of tables: closed grids, every character of a table's area in exactly one cell, merged cells
not crossed by drawn rules, continuations joined, Markdown equal to conversion.json, and the agent
checklist audit/tables.md with one rendered image per table region."""
import hashlib
import os
import re
from collections import Counter

from . import tablegrid
from .glyphs import countable
from .mdparse import cell_text_from_record, markers_in_table, parse_table, row_pages
from .render import Renderer

TABLE_DPI = 200
CHECKLIST = "tables.md"
_LINE = re.compile(r"^- (t\d+) \| pages ([\d, ]+) \| sha ([0-9a-f]{12}) \|.*\| verified:(.*)$")


def table_sha(html):
    return hashlib.sha256(html.encode("utf-8")).hexdigest()[:12]


def check_grid(t):
    """The cells tile the grid: every (row, column) position is covered by exactly one cell, and each
    cell's box edges are the table's column edges."""
    fails = []
    edges = [e["x"] for e in t["column_edges"]]
    cover = Counter()
    for row in t["grid"]:
        for c in row:
            for r in range(c["row"], c["row"] + c["rowspan"]):
                for k in range(c["col"], c["col"] + c["colspan"]):
                    cover[(r, k)] += 1
            if not c["boxes"]:
                fails.append(f"{t['id']}: cell at row {c['row'] + 1}, column {c['col'] + 1} has no box")
            for p, b in c["boxes"].items():
                if abs(b[0] - edges[c["col"]]) > 0.05 or abs(b[2] - edges[c["col"] + c["colspan"]]) > 0.05:
                    fails.append(f"{t['id']}: cell at row {c['row'] + 1}, column {c['col'] + 1} on page {p} is not "
                                 "bounded by the table's column edges")
    for r in range(t["rows"]):
        for k in range(t["cols"]):
            if cover[(r, k)] != 1:
                fails.append(f"{t['id']}: grid position row {r + 1}, column {k + 1} is covered {cover[(r, k)]} times")
    return fails


def check_area(t, source, figures):
    """Every glyph whose centre lies in the table's region on a page lies in exactly one cell box (or a
    repeated header box, or a figure of a cell), and the glyphs found in each cell are the cell's."""
    fails = []
    fig_boxes = {f["id"]: f for f in figures}
    for page_s, region in t["regions"].items():
        page = source.page(int(page_s))
        boxes = []
        for row in t["grid"]:
            for c in row:
                if page_s in c["boxes"]:
                    boxes.append((c["boxes"][page_s], c, [fig_boxes[f]["bbox"] for f in c["figures"]
                                                         if fig_boxes[f]["page"] == int(page_s)]))
        for h in t["repeated_header_rows"]:
            for hb in h["boxes"]:
                if hb["page"] == int(page_s):
                    boxes.append((hb["box"], None, []))
        found = {}
        x0, top, x1, bottom = region
        for g in page.glyphs:
            if not countable(g.text) or not (x0 + 1 < g.cx < x1 - 1 and top + 1 < g.cy < bottom - 1):
                continue
            homes = [(b, c) for b, c, figs in boxes if b[0] - 1 <= g.cx <= b[2] + 1 and b[1] - 1 <= g.cy <= b[3] + 1]
            if any(fb[0] - 1 <= g.cx <= fb[2] + 1 and fb[1] - 1 <= g.icy <= fb[3] + 1 for _, _, fl in boxes for fb in fl):
                continue
            if len(homes) != 1:
                fails.append(f"{t['id']} page {page_s}: character {g.text!r} at ({g.x0:.1f}, {g.top:.1f}) lies in "
                             f"{len(homes)} cells")
                continue
            cell = homes[0][1]
            if cell is not None:
                found.setdefault(id(cell), (cell, Counter()))[1].update(countable(g.text))
        for row in t["grid"]:
            for c in row:
                want = Counter(c["glyphs"].get(page_s, ""))
                got = found.get(id(c), (c, Counter()))[1]
                if want != got:
                    fails.append(f"{t['id']} page {page_s}: cell at row {c['row'] + 1}, column {c['col'] + 1} holds "
                                 f"{_diff(want, got)}")
    return fails


def _diff(want, got):
    missing = "".join(sorted((want - got).elements()))
    extra = "".join(sorted((got - want).elements()))
    return f"characters not on the page in that cell: {missing!r}; characters on the page not in the cell: {extra!r}"


def check_rules(t, source):
    """No drawn rule crosses a merged cell."""
    fails = []
    snap = tablegrid.RULE_SNAP
    for page_s, region in t["regions"].items():
        page = source.page(int(page_s))
        edges = tablegrid.drawn_edges([page], {page.number: region})
        _, _, vr, hr = edges[page.number]
        for row in t["grid"]:
            for c in row:
                if (c["rowspan"] == 1 and c["colspan"] == 1) or page_s not in c["boxes"]:
                    continue
                x0, top, x1, bottom = c["boxes"][page_s]
                for s in vr:
                    x = (s.x0 + s.x1) / 2
                    if x0 + snap < x < x1 - snap and min(bottom, s.bottom) - max(top, s.top) > 0.5 * (bottom - top):
                        fails.append(f"{t['id']} page {page_s}: merged cell at row {c['row'] + 1}, column {c['col'] + 1} "
                                     f"is crossed by a drawn vertical rule at x={x:.1f}")
                for s in hr if c["rowspan"] > 1 else []:
                    y = (s.top + s.bottom) / 2
                    if top + snap < y < bottom - snap and min(x1, s.x1) - max(x0, s.x0) > 0.5 * (x1 - x0):
                        fails.append(f"{t['id']} page {page_s}: merged cell at row {c['row'] + 1}, column {c['col'] + 1} "
                                     f"is crossed by a drawn horizontal rule at y={y:.1f}")
    return fails


def check_markdown(t, md_html):
    """The table in manual.md is the table in conversion.json, cell for cell."""
    rows = parse_table(md_html)
    fails = []
    if len(rows) != len(t["grid"]):
        return [f"{t['id']}: manual.md has {len(rows)} rows, conversion.json {len(t['grid'])}"]
    for r, (mrow, jrow) in enumerate(zip(rows, t["grid"])):
        if len(mrow) != len(jrow):
            fails.append(f"{t['id']} row {r + 1}: manual.md has {len(mrow)} cells, conversion.json {len(jrow)}")
            continue
        for m, j in zip(mrow, jrow):
            if m["text"] != cell_text_from_record(j["text"]) or m["rowspan"] != j["rowspan"] or \
                    m["colspan"] != j["colspan"]:
                fails.append(f"{t['id']} row {r + 1}: cell '{m['text'][:40]}' differs from conversion.json")
            elif Counter(countable(m["text"])) != Counter("".join(j["glyphs"].values())):
                fails.append(f"{t['id']} row {r + 1}: cell '{m['text'][:40]}' text does not match its printed characters")
    return fails


def check_page_markers(t, start, inside):
    """The page markers inside a table in manual.md: the marker of each later page directly before the
    first row that begins on that page (mdparse.markers_in_table), and no row written in the section of
    a page after the one it begins on or before it."""
    want = markers_in_table(t["grid"], start)
    fails = []
    if inside != want:
        fails.append(f"{t['id']}: page markers inside the table are {_where(inside)}; each later page's marker "
                     f"must stand before the first row that begins on that page: {_where(want)}")
    section = start
    marks = dict((k, p) for p, k in inside)
    for k, p in enumerate(row_pages(t["grid"])):
        section = marks.get(k, section)
        if p is not None and p != section:
            fails.append(f"{t['id']} row {k + 1}: begins on page {p} but is written in the section of page "
                         f"{section}")
            break
    return fails


def _where(markers):
    return ", ".join(f"page {p} before row {k + 1}" for p, k in markers) or "none"


def check_joined(tables, md_order):
    """A table that ends on one page and a table that starts on the next page with nothing between them in
    manual.md must have been joined."""
    fails = []
    for a, b in zip(md_order, md_order[1:]):
        if a["adjacent_next"] and b["pages"][0] == a["pages"][-1] + 1 and a["cols"] == b["cols"]:
            fails.append(f"{a['id']} and {b['id']}: a table continues on page {b['pages'][0]} but was not joined")
    return fails


def render_regions(tables, pdf_path, out_dir):
    """audit/tables/t<n>-p<page>.png for every table region."""
    folder = os.path.join(out_dir, "audit", "tables")
    os.makedirs(folder, exist_ok=True)
    renderer = Renderer(pdf_path)
    files = {}
    try:
        for t in tables:
            for page_s, box in sorted(t["regions"].items(), key=lambda kv: int(kv[0])):
                name = f"{t['id']}-p{page_s}.png"
                renderer.save_region(int(page_s), box, TABLE_DPI, os.path.join(folder, name))
                files.setdefault(t["id"], []).append(f"tables/{name}")
    finally:
        renderer.close()
    keep = {os.path.basename(f) for fs in files.values() for f in fs}
    for name in os.listdir(folder):
        if name not in keep and re.match(r"^t\d+-p\d+\.png$", name):
            os.remove(os.path.join(folder, name))       # an image of a table this conversion does not have
    return files


def read_checklist(path):
    """{table id: (sha, verified value)} from an existing audit/tables.md."""
    out = {}
    if not os.path.exists(path):
        return out
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            m = _LINE.match(line.rstrip("\n"))
            if m:
                out[m.group(1)] = (m.group(3), m.group(4).strip())
    return out


def write_checklist(out_dir, tables, html_by_id, files):
    """Writes audit/tables.md, keeping each table's verified value while its HTML is unchanged."""
    path = os.path.join(out_dir, "audit", CHECKLIST)
    old = read_checklist(path)
    lines = ["# Table verification checklist", "",
             "For each table: open every image, compare it with the HTML cell by cell (text, row and column "
             "spans, empty cells), then write `verified: yes`, or `verified: no <what differs>`. "
             "Do not edit anything else on the line.", ""]
    for t in tables:
        html = html_by_id[t["id"]].replace("\n", "")
        sha = table_sha(html_by_id[t["id"]])
        verified = old.get(t["id"], ("", ""))
        value = verified[1] if verified[0] == sha else ""
        pages = ", ".join(str(p) for p in t["pages"])
        caption = (t["caption"] or "no caption").replace("|", "/")
        images = " ".join(files.get(t["id"], []))
        lines.append(f"- {t['id']} | pages {pages} | sha {sha} | {caption} | images: {images} | html: {html} | "
                     f"verified: {value}".rstrip())
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
    return path


def checklist_status(out_dir, tables, html_by_id):
    """(failures, pending) from audit/tables.md."""
    marks = read_checklist(os.path.join(out_dir, "audit", CHECKLIST))
    fails, pending = [], []
    for t in tables:
        sha, value = marks.get(t["id"], (None, ""))
        if sha != table_sha(html_by_id[t["id"]]):
            pending.append(f"{t['id']}: not verified (no checklist line for the current HTML)")
        elif value == "":
            pending.append(f"{t['id']} (pages {', '.join(map(str, t['pages']))}): verified field is blank")
        elif value.lower() == "yes":
            continue
        elif value.lower().startswith("no"):
            fails.append(f"{t['id']}: marked as not matching its image: {value[2:].strip() or '(no note)'}")
        else:
            fails.append(f"{t['id']}: verified field must be 'yes' or 'no <what differs>', found {value!r}")
    return fails, pending
