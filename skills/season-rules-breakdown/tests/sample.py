"""The test manual: two pages with everything the converter must handle exactly.

Page 1: running header and footer, a heading, a paragraph with a fraction and a struck-out word, a
shaded box, a table caption and a ruled table with a column span ("Points") and a row span ("Award").
Page 2: the table continues (one Table element per page, header rows repeated), then a figure caption
and a vector figure with a drawn label, then a closing paragraph.
"""
from pdfmaker import Page, build, element, width

ROWS1 = (210, 230, 250, 270)
ROWS2 = (72, 92, 112, 132)
COLS = (72, 200, 300, 400)


def furniture(page, number):
    page.artifact_text(72, 40, "Sample Game Manual")
    page.artifact_text(72, 770, f"Section 1 Introduction    {number} of 2")


def table_rules(page, rows):
    top, mid, low, bottom = rows
    for y in (top, low, bottom):
        page.rect(COLS[0], y - 0.25, COLS[3], y + 0.25)
    page.rect(COLS[1], mid - 0.25, COLS[3], mid + 0.25)          # not under "Award" (row span)
    for x in (COLS[0], COLS[1], COLS[3]):
        page.rect(x - 0.25, top, x + 0.25, bottom)
    page.rect(COLS[2] - 0.25, mid, COLS[2] + 0.25, bottom)       # not through "Points" (column span)


def table_cells(page, rows, last_row):
    """Draws the table text; returns MCIDs: award, points, auto, teleop, then the last row's three."""
    top, mid, low, _ = rows
    points_x = (COLS[1] + COLS[3]) / 2 - width("Points", "Helvetica-Bold") / 2
    ids = [page.tagged_text(80, mid + 4, "Award", font="Helvetica-Bold"),
           page.tagged_text(points_x, top + 14, "Points", font="Helvetica-Bold"),
           page.tagged_text(208, mid + 14, "AUTO"),
           page.tagged_text(308, mid + 14, "TELEOP")]
    ids += [page.tagged_text(x, low + 14, t) for x, t in zip((80, 208, 308), last_row)]
    return ids


def pages():
    p1, p2 = Page(), Page()
    furniture(p1, 1)
    m = {"h1": p1.tagged_text(72, 100, "1 Introduction", tag="H1", font="Helvetica-Bold", size=16)}
    a = "Size limit is 40½ in. and the "
    xo = 72 + width(a)
    m["p"] = p1.tagged_runs([(72, 130, a, "Helvetica", 11.0), (xo, 130, "old", "Helvetica", 11.0),
                             (xo + width("old"), 130, " rule applies.", "Helvetica", 11.0)])
    p1.rect(xo, 126.5, xo + width("old"), 127.0, artifact=False)                 # strike-through
    p1.rect(72, 150, 540, 172, grey=0.85)                                         # box shading
    m["box"] = p1.tagged_text(80, 165, "Note: this boxed comment explains the rule.")
    m["cap1"] = p1.tagged_text(72, 195, "Table 1-1 Sample points", size=9)
    table_rules(p1, ROWS1)
    m["t1"] = table_cells(p1, ROWS1, ("BEACON", "2", "3"))
    furniture(p2, 2)
    table_rules(p2, ROWS2)
    m["t2"] = table_cells(p2, ROWS2, ("PARK", "1", "4"))
    m["cap2"] = p2.tagged_text(72, 160, "Figure 1-1 Robot arm", size=9)
    m["fig"] = p2.tagged_drawing([[(100, 280), (150, 180), (250, 180), (300, 280)],
                                  [(100, 280), (150, 260), (250, 260), (300, 280)]], [(180, 232, "Arm")])
    m["end"] = p2.tagged_text(72, 320, "End of sample.")
    return [p1, p2], m


def table_tree(b, page, root, ids):
    award, points, auto, teleop, c0, c1, c2 = ids
    table = b.add(b"")
    cells = [[("TH", [award]), ("TH", [points])],
             [("TH", []), ("TD", [auto]), ("TD", [teleop])],
             [("TH", [c0]), ("TD", [c1]), ("TD", [c2])]]
    rows = []
    for row in cells:
        tr = b.add(b"")
        kids = []
        for kind, mcids in row:
            cell = b.add(b"")
            if mcids:
                p = b.add(element("P", mcids, page, cell))
                b.set(cell, element(kind, [[p]], page, tr))
            else:
                b.set(cell, element(kind, [], page, tr))
            kids.append([cell])
        b.set(tr, element("TR", kids, page, table))
        rows.append([tr])
    b.set(table, element("Table", rows, page, root))
    return table


def tree(marks):
    def make(b, refs, root):
        p1, p2 = refs
        doc = b.add(b"")
        kids = [b.add(element("H1", [marks["h1"]], p1, doc)), b.add(element("P", [marks["p"]], p1, doc)),
                b.add(element("P", [marks["box"]], p1, doc)), b.add(element("P", [marks["cap1"]], p1, doc)),
                table_tree(b, p1, doc, marks["t1"]), table_tree(b, p2, doc, marks["t2"]),
                b.add(element("P", [marks["cap2"]], p2, doc)),
                b.add(element("Figure", [marks["fig"]], p2, doc, b" /Alt (robot arm)")),
                b.add(element("P", [marks["end"]], p2, doc))]
        b.set(doc, element("Document", [[k] for k in kids], p1, root))
        return [doc]
    return make


def sample_pdf(tagged=True, stray_text=False):
    """The test manual as bytes. stray_text adds printed text that belongs to nothing (no tag, not an
    artifact), which the converter must refuse."""
    pgs, marks = pages()
    if stray_text:
        pgs[1].ops.append(b"BT /F1 11 Tf 400 400 Td (stray) Tj ET")
    return build(pgs, tree(marks), tagged=tagged)
