"""A two-page test manual for breaks inside table cells and page markers inside a table (test_cells.py).

Table 3-1 (page 1), one row of cases and one row that sets each column's widest line:
  Load     two P elements in one cell ("Alpha Motor", "Beta Motor"): two entries;
  Timer    one P, "3:15 " then "2:50" on the next line: the next word would have fitted left of the
           column's widest line ("4:40 (first half)"), though not within the paragraph's own lines: a typed
           line break;
  Relay    CONTROL (wrap): "Allowed (10A fuse " then "only)": the word would not have fitted in the cell;
           and (row 2) "Ok " then "(sensor-mounted)": the word would have ended beyond the column's widest
           line but inside the cell: undecided, kept joined;
  Centred  "Ok " / "(several)" centred: only the width rule shows the room (within "(3 per bracket)");
  Right    CONTROL (centring): the same lines right-aligned: the width rule does not apply: undecided.
Table 3-2 (pages 1-2, one Table element per page, header repeated): the row "Delta" is split by the page
break; its Notes paragraph continues on page 2 (one paragraph), its Parts cell holds two entries, one per
page. The row "Echo" begins on page 2, so the page 2 marker stands between the two rows.
"""
from pdfmaker import Page, build, element, width

BOLD, PAD, PITCH = "Helvetica-Bold", 5.4, 13.0
COLS = (72, 152, 252, 368, 460, 552)
ROWS = (210, 230, 262, 294)
NOTE_COLS = (72, 172, 440, 540)
NOTE_WORDS = ("Every item listed here must be inspected before the first MATCH and again after any repair "
              "that changes its size or weight so that the inspectors see the configuration in use "
              "during the event and confirm it within the limits").split()
WIDE = "(3 per bracket)"


def wrap(words, limit):
    lines, cur = [], ""
    for w in words:
        trial = f"{cur} {w}" if cur else w
        if width(trial) <= limit:
            cur = trial
        else:
            lines.append(cur + " ")
            cur = w
    return lines + [cur]


def ruled(page, rows, cols):
    for y in rows:
        page.rect(cols[0], y - 0.25, cols[-1], y + 0.25)
    for x in cols:
        page.rect(x - 0.25, rows[0], x + 0.25, rows[-1])


def lines_at(page, col, top, lines, align="left", font="Helvetica"):
    """One marked-content sequence: the lines of one paragraph, left, centred or right in the cell."""
    x0, x1 = COLS[col] + PAD, COLS[col + 1] - PAD
    runs = []
    for k, text in enumerate(lines):
        w = width(text.rstrip(" "), font)
        x = x0 if align == "left" else (x0 + x1 - w) / 2 if align == "centre" else x1 - w
        runs.append((x, top + 13 + k * PITCH, text, font, 11.0))
    return page.tagged_runs(runs)


def entries_table(page):
    ruled(page, ROWS, COLS)
    t1, t2 = ROWS[1], ROWS[2]
    m = {f"h{c}": lines_at(page, c, ROWS[0], [t], font=BOLD)
         for c, t in enumerate(("Load", "Timer", "Relay", "Centred", "Right"))}
    m["alpha"] = lines_at(page, 0, t1, ["Alpha Motor"])
    m["beta"] = lines_at(page, 0, t1 + PITCH, ["Beta Motor"])
    m["typed"] = lines_at(page, 1, t1, ["3:15 ", "2:50"])
    m["wrap"] = lines_at(page, 2, t1, ["Allowed (10A fuse ", "only)"])
    m["centred"] = lines_at(page, 3, t1, ["Ok ", "(several)"], align="centre")
    m["right"] = lines_at(page, 4, t1, ["Ok ", "(several)"], align="right")
    m["gamma"] = lines_at(page, 0, t2, ["Gamma"])
    m["timer"] = lines_at(page, 1, t2, ["4:40 (first half)"])
    m["undecided"] = lines_at(page, 2, t2, ["Ok ", "(sensor-mounted)"])
    m["wide3"] = lines_at(page, 3, t2, [WIDE], align="centre")
    m["wide4"] = lines_at(page, 4, t2, [WIDE], align="centre")
    return m


def note_lines():
    return wrap(NOTE_WORDS, NOTE_COLS[2] - NOTE_COLS[1] - 2 * PAD)


def note_cell(page, col, top, lines, bold=False):
    x = NOTE_COLS[col] + PAD
    return page.tagged_runs([(x, top + 13 + k * PITCH, t, BOLD if bold else "Helvetica", 11.0)
                             for k, t in enumerate(lines)])


def notes_header(page, top):
    page.rect(NOTE_COLS[0], top - 0.25, NOTE_COLS[-1], top + 0.25)
    return [note_cell(page, c, top, [t], bold=True) for c, t in enumerate(("Item", "Notes", "Parts"))]


def notes_tables(p1, p2):
    lines = note_lines()
    first = lines[:-1]
    top1 = 740 - 20 - len(first) * PITCH
    rows1 = (top1, top1 + 20, 748)
    ruled(p1, rows1, NOTE_COLS)
    m = {"head1": notes_header(p1, top1),
         "delta": [note_cell(p1, 0, rows1[1], ["Delta"]), note_cell(p1, 1, rows1[1], first),
                   note_cell(p1, 2, rows1[1], ["PN-100"])]}
    rows2 = (72, 92, 112, 132)
    ruled(p2, rows2, NOTE_COLS)
    m["head2"] = notes_header(p2, rows2[0])
    m["rest"] = [None, note_cell(p2, 1, rows2[1] - 4, lines[-1:]), note_cell(p2, 2, rows2[1] - 4, ["PN-200"])]
    m["echo"] = [note_cell(p2, c, rows2[2], [t]) for c, t in enumerate(("Echo", "Short note.", "PN-300"))]
    return m


def pages():
    p1, p2 = Page(), Page()
    for n, p in ((1, p1), (2, p2)):
        p.artifact_text(72, 40, "Cells Manual")
        p.artifact_text(72, 770, f"Section 3 Cells    {n} of 2")
    m = {"h": p1.tagged_text(72, 100, "3 Cells", tag="H1", font=BOLD, size=16),
         "cap1": p1.tagged_text(72, 200, "Table 3-1 Entries", size=9)}
    m["t1"] = entries_table(p1)
    m["cap2"] = p1.tagged_text(72, 330, "Table 3-2 Notes", size=9)
    m.update(notes_tables(p1, p2))
    return [p1, p2], m


def _table(b, page, parent, rows):
    """rows: lists of cells; a cell is a list of MCIDs (one P each), or None (empty, no content)."""
    tbl = b.add(b"")
    refs = []
    for row in rows:
        tr = b.add(b"")
        kids = []
        for mcids in row:
            cell = b.add(b"")
            paras = [[b.add(element("P", [m], page, cell))] for m in (mcids or [])]
            b.set(cell, element("TD", paras, page, tr))
            kids.append([cell])
        b.set(tr, element("TR", kids, page, tbl))
        refs.append([tr])
    b.set(tbl, element("Table", refs, page, parent))
    return tbl


def tree(m):
    def make(b, refs, root):
        p1, p2 = refs
        doc = b.add(b"")
        t = m["t1"]
        rows1 = [[[t[f"h{c}"]] for c in range(5)],
                 [[t["alpha"], t["beta"]], [t["typed"]], [t["wrap"]], [t["centred"]], [t["right"]]],
                 [[t["gamma"]], [t["timer"]], [t["undecided"]], [t["wide3"]], [t["wide4"]]]]
        notes1 = [[[x] for x in m["head1"]], [[x] for x in m["delta"]]]
        notes2 = [[[x] for x in m["head2"]], [None if x is None else [x] for x in m["rest"]],
                  [[x] for x in m["echo"]]]
        kids = [b.add(element("H1", [m["h"]], p1, doc)), b.add(element("P", [m["cap1"]], p1, doc)),
                _table(b, p1, doc, rows1), b.add(element("P", [m["cap2"]], p1, doc)),
                _table(b, p1, doc, notes1), _table(b, p2, doc, notes2)]
        b.set(doc, element("Document", [[k] for k in kids], p1, root))
        return [doc]
    return make


def cells_pdf():
    pgs, marks = pages()
    return build(pgs, tree(marks))


NOTE_TEXT = " ".join(NOTE_WORDS)
EXPECTED_ENTRIES = (
    "<table>\n<tr><th>Load</th><th>Timer</th><th>Relay</th><th>Centred</th><th>Right</th></tr>\n"
    "<tr><td>Alpha Motor<br>Beta Motor</td><td>3:15<br>2:50</td><td>Allowed (10A fuse only)</td>"
    "<td>Ok<br>(several)</td><td>Ok (several)</td></tr>\n"
    f"<tr><td>Gamma</td><td>4:40 (first half)</td><td>Ok (sensor-mounted)</td><td>{WIDE}</td><td>{WIDE}</td></tr>\n"
    "</table>")
EXPECTED_NOTES = (
    "<table>\n<tr><th>Item</th><th>Notes</th><th>Parts</th></tr>\n"
    f"<tr><td>Delta</td><td>{NOTE_TEXT}</td><td>PN-100<br>PN-200</td></tr>\n"
    "<!-- page 2 -->\n<tr><td>Echo</td><td>Short note.</td><td>PN-300</td></tr>\n</table>")
