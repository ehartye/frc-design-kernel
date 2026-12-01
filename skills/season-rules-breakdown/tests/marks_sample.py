"""A one-page test manual for raised and lowered text, header cells and math (test_marks.py).

- a paragraph with superscripts (mm2, a registered mark, a footnote-style 1) and a subscript (1/16);
- the control paragraph: smaller text on the baseline and full-size raised text, both level text;
- x with an overline drawn as a rule in the same marked content (an overline accent);
- a math letter in a Span element of its own, set inside a line of body text (inline math, stays text);
- a display fraction 1 over x whose bar has the numerator on it (a fraction bar, not an overline);
- a ruled table whose printed header band (bold rows) and Word's TH/TD tags disagree on purpose: the
  printed sub-headers AUTO/TELEOP are tagged TD, a regular-weight row label is tagged TH, a bold one TD.
"""
from pdfmaker import Page, build, element, width

S, SMALL, RISE, DROP = 11.0, 7.15, 3.85, 1.1
COLS = (72, 200, 300, 400)
T, M, L, N, B = 270, 290, 310, 330, 350


def runs(x, base, parts, font="Helvetica"):
    """(text, size, baseline shift) parts set one after another from x."""
    out = []
    for text, size, shift in parts:
        out.append((x, base + shift, text, font, size))
        x += width(text, font, size)
    return out


SUPERSCRIPTS = [("Wire of 4 mm", S, 0), ("2", SMALL, -RISE), (" or FIRST", S, 0), ("®", SMALL, -RISE),
                (" at ", S, 0), ("1", SMALL, -RISE), ("/", S, 0), ("16", SMALL, DROP), (" in.", S, 0)]
CONTROL = [("Small print ", S, 0), ("note", SMALL, 0), (" and ", S, 0), ("RAISED", S, -RISE), (" text.", S, 0)]
EXPECTED = {
    "sup": "Wire of 4 mm<sup>2</sup> or FIRST<sup>®</sup> at <sup>1</sup>/<sub>16</sub> in.",
    "control": "Small print note and RAISED text.",
    "overline": "x̅ = mean of the points",
    "inline": "y = total of the points",
    "table": ('<tr><th rowspan="2">Award</th><th colspan="2">Points</th></tr>\n'
              '<tr><th>AUTO</th><th>TELEOP</th></tr>\n'
              '<tr><td>BEACON</td><td>4 mm<sup>2</sup></td><td>3</td></tr>\n'
              '<tr><th>PARK</th><td>1</td><td>4</td></tr>'),
    "fills": ('<tr><th>Event</th><th>Time</th></tr>\n<tr><td>Start</td><td>0:15</td></tr>\n'
              '<tr><th colspan="2">Break</th></tr>\n<tr><td>End</td><td>0:00</td></tr>'),
}
EXPECTED["bands"] = ('<tr><td>Name</td><td>Score</td></tr>\n<tr><td>Ann</td><td>3</td></tr>\n'
                     '<tr><td>Bob</td><td>4</td></tr>')
FILL_ROWS = (380, 400, 420, 440, 460)
BAND_ROWS = (490, 510, 530, 550)
FILL_COLS = (72, 200, 300)
HEADER_GREY, OTHER_GREY, BAND_GREY = 0.3, 0.8, 0.95


def table(page):
    for y in (T, L, N, B):
        page.rect(COLS[0], y - 0.25, COLS[3], y + 0.25)
    page.rect(COLS[1], M - 0.25, COLS[3], M + 0.25)
    for x in (COLS[0], COLS[1], COLS[3]):
        page.rect(x - 0.25, T, x + 0.25, B)
    page.rect(COLS[2] - 0.25, M, COLS[2] + 0.25, B)
    bold = "Helvetica-Bold"
    return {
        "award": page.tagged_text(80, M + 4, "Award", font=bold),
        "points": page.tagged_text(230, T + 14, "Points", font=bold),
        "auto": page.tagged_text(208, M + 14, "AUTO", font=bold),
        "teleop": page.tagged_text(308, M + 14, "TELEOP", font=bold),
        "beacon": page.tagged_text(80, L + 14, "BEACON"),
        "mm": page.tagged_runs(runs(208, L + 14, [("4 mm", S, 0), ("2", SMALL, -RISE)])),
        "three": page.tagged_text(308, L + 14, "3"),
        "park": page.tagged_text(80, N + 14, "PARK", font=bold),
        "one": page.tagged_text(208, N + 14, "1"),
        "four": page.tagged_text(308, N + 14, "4"),
    }


def ruled(page, r, cols, open_rows=()):
    """Horizontal rules at every row edge, vertical rules at the outer edges and between the columns
    except in the rows listed in open_rows (merged across)."""
    for y in r:
        page.rect(cols[0], y - 0.25, cols[-1], y + 0.25)
    for x in (cols[0], cols[-1]):
        page.rect(x - 0.25, r[0], x + 0.25, r[-1])
    for k in range(len(r) - 1):
        if k not in open_rows:
            for x in cols[1:-1]:
                page.rect(x - 0.25, r[k], x + 0.25, r[k + 1])


def fill_table(page):
    """All text regular weight: the first row (white text) and a full-width break row share one fill
    (the header fill); one data cell has another fill (the control)."""
    r, (c0, c1, c2) = FILL_ROWS, FILL_COLS
    for x0, x1, top, bottom, grey in ((c0, c1, r[0], r[1], HEADER_GREY), (c1, c2, r[0], r[1], HEADER_GREY),
                                      (c0, c2, r[2], r[3], HEADER_GREY), (c0, c1, r[3], r[4], OTHER_GREY)):
        page.rect(x0, top, x1, bottom, grey=grey)
    ruled(page, r, FILL_COLS, open_rows=(2,))
    texts = (("event", 80, 0, "Event", 1.0), ("time", 208, 0, "Time", 1.0), ("start", 80, 1, "Start", 0.0),
             ("t1", 208, 1, "0:15", 0.0), ("break", 80, 2, "Break", 1.0), ("end", 80, 3, "End", 0.0),
             ("t2", 208, 3, "0:00", 0.0))
    return {key: page.tagged_text(x, r[row] + 14, text, grey=grey) for key, x, row, text, grey in texts}


def band_table(page):
    """The control for the header fill: a light banding fill under the first and third rows, dark text."""
    r = BAND_ROWS
    for k in (0, 2):
        page.rect(FILL_COLS[0], r[k], FILL_COLS[2], r[k + 1], grey=BAND_GREY)
    ruled(page, r, FILL_COLS)
    texts = (("name", 80, 0, "Name"), ("score", 208, 0, "Score"), ("ann", 80, 1, "Ann"), ("s3", 208, 1, "3"),
             ("bob", 80, 2, "Bob"), ("s4", 208, 2, "4"))
    return {key: page.tagged_text(x, r[row] + 14, text) for key, x, row, text in texts}


def page_one():
    p = Page()
    p.artifact_text(72, 40, "Marks Manual")
    p.artifact_text(72, 770, "Section 1 Marks    1 of 1")
    m = {"h1": p.tagged_text(72, 80, "1 Marks", tag="H1", font="Helvetica-Bold", size=16),
         "sup": p.tagged_runs(runs(72, 110, SUPERSCRIPTS)),
         "control": p.tagged_runs(runs(72, 135, CONTROL))}
    xw = width("x", "CambriaMath", S)
    m["overline"] = p.tagged_mixed([(72, 160, "x", "CambriaMath", S), ("rule", 72, 160 - 7.7, 72 + xw, 160 - 7.1),
                                    (72 + xw, 160, " = mean of the points", "Helvetica", S)])
    m["inline_y"] = p.tagged_text(72, 185, "y", tag="Span", font="CambriaMath")
    m["inline_rest"] = p.tagged_text(72 + xw, 185, " = total of the points")
    m["fraction"] = p.tagged_mixed([(300, 212, "1", "CambriaMath", S), ("rule", 300, 214.5, 300 + xw, 215.1),
                                    (300, 226, "x", "CambriaMath", S)])
    m["caption"] = p.tagged_text(72, 260, "Table 1-1 Marks", size=9)
    m["table"] = table(p)
    m["caption2"] = p.tagged_text(72, 372, "Table 1-2 Fills", size=9)
    m["fills"] = fill_table(p)
    m["caption3"] = p.tagged_text(72, 482, "Table 1-3 Bands", size=9)
    m["bands"] = band_table(p)
    return p, m


MARKS_ROWS = [[("TD", "award"), ("TD", "points")],
              [("TH", None), ("TD", "auto"), ("TD", "teleop")],
              [("TH", "beacon"), ("TD", "mm"), ("TD", "three")],
              [("TD", "park"), ("TD", "one"), ("TD", "four")]]
FILL_TAGS = [[("TD", "event"), ("TD", "time")], [("TD", "start"), ("TD", "t1")], [("TD", "break")],
             [("TD", "end"), ("TD", "t2")]]
BAND_TAGS = [[("TH", "name"), ("TH", "score")], [("TD", "ann"), ("TD", "s3")], [("TD", "bob"), ("TD", "s4")]]


def table_tree(b, page, parent, ids, rows):
    """Word's tags, deliberately unlike the print (Marks: AUTO/TELEOP TD, BEACON TH, PARK TD)."""
    tbl = b.add(b"")
    refs = []
    for row in rows:
        tr = b.add(b"")
        kids = []
        for kind, key in row:
            cell = b.add(b"")
            if key is None:
                b.set(cell, element(kind, [], page, tr))
            else:
                para = b.add(element("P", [ids[key]], page, cell))
                b.set(cell, element(kind, [[para]], page, tr))
            kids.append([cell])
        b.set(tr, element("TR", kids, page, tbl))
        refs.append([tr])
    b.set(tbl, element("Table", refs, page, parent))
    return tbl


def tree(m):
    def make(b, refs, root):
        (pg,) = refs
        doc = b.add(b"")
        inline = b.add(b"")
        span = b.add(element("Span", [m["inline_y"]], pg, inline))
        b.set(inline, element("P", [[span], m["inline_rest"]], pg, doc))
        kids = [b.add(element("H1", [m["h1"]], pg, doc)), b.add(element("P", [m["sup"]], pg, doc)),
                b.add(element("P", [m["control"]], pg, doc)), b.add(element("P", [m["overline"]], pg, doc)),
                inline, b.add(element("P", [m["fraction"]], pg, doc)),
                b.add(element("P", [m["caption"]], pg, doc)), table_tree(b, pg, doc, m["table"], MARKS_ROWS),
                b.add(element("P", [m["caption2"]], pg, doc)), table_tree(b, pg, doc, m["fills"], FILL_TAGS),
                b.add(element("P", [m["caption3"]], pg, doc)), table_tree(b, pg, doc, m["bands"], BAND_TAGS)]
        b.set(doc, element("Document", [[k] for k in kids], pg, root))
        return [doc]
    return make


def marks_pdf():
    page, marks = page_one()
    return build([page], tree(marks))
