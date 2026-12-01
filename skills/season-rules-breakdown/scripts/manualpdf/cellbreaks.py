"""Paragraph and line breaks inside a table cell (references/manual-format.md, "Breaks inside a cell").

A cell's text is written line by line where the PDF prints separate entries, joined by `<br>`; a line
that only wraps reads as one space. `<br>` stands between:
  - two paragraphs of the cell (its P, LI or other block elements, or a figure set as a paragraph of its
    own), unless the second continues the first: it starts on the printed line where the first ends, or
    it starts on the next page and the paragraph boundary rule for body text (continuation.decide) finds
    evidence for one paragraph;
  - two printed lines of one paragraph separated by a typed line break: the first line ends with a
    printed space, and the next line's first word, with the spaces printed between the two lines, would
    have fitted on it. It would have fitted when its right end lies at or left of the right end of the
    widest line printed in the same column (the cells with the same left and right edges, on that page),
    or, for a centred paragraph (its lines on that page, leading spaces included, share one centre and do
    not all start at one x), when the line's width with the word is at most the column's widest line.
    Word moves a word to the next line only when it does not fit, and every cell of a column has the same
    width and margins, so text printed further right in the column proves the room.
Every other line end inside a paragraph is a wrap and reads as one space (the space Word prints at the
line end; nothing after a hyphen). The PDF proves a wrap when the line with the word would be wider than
the cell, or, for two lines that start at one x, would end beyond the cell's right edge. A line end that
is neither proven a typed break nor proven a wrap cannot be decided from the PDF: it stays joined and is
recorded as undecided. Every `<br>`, every joined pair of paragraphs and every undecided line end is
recorded in the table's conversion.json record (`cell_breaks`).
"""
from .continuation import FOR, SAME_LINE, SAME_X, decide, line_starts

BR = "<br>"


def _glyphs(items):
    return [g for what, v in items if what == "glyphs" for g in v]


def _has_ink(glyphs):
    return any(not g.text.isspace() for g in glyphs)


def printed_lines(glyphs):
    """The printed lines of a glyph sequence, as dicts: `start` (index of the first ink glyph), `lead` (of
    the first glyph printed on the line, leading spaces included), `last` (of the last ink glyph), x0 (of
    the lead glyph), x1 (right end of the last ink glyph), page, base, `first_word` (width of the line's
    first word), and for every line but the last: `gap`, the width of the spaces printed between it and
    the next line, and `space_end`, whether it ends with a printed space on its own baseline."""
    starts = line_starts(glyphs)
    lines = []
    for k, s in enumerate(starts):
        end = starts[k + 1] if k + 1 < len(starts) else len(glyphs)
        last = max(i for i in range(s, end) if not glyphs[i].text.isspace())
        lead = s
        while lead > 0 and glyphs[lead - 1].text.isspace() and glyphs[lead - 1].page == glyphs[s].page and \
                abs(glyphs[lead - 1].base - glyphs[s].base) <= SAME_LINE:
            lead -= 1
        word = s
        while word + 1 < end and not glyphs[word + 1].text.isspace():
            word += 1
        lines.append({"start": s, "lead": lead, "last": last, "x0": glyphs[lead].x0, "x1": glyphs[last].x1,
                      "page": glyphs[s].page, "base": glyphs[s].base,
                      "first_word": glyphs[word].x1 - glyphs[s].x0})
    for a, b in zip(lines, lines[1:]):
        between = glyphs[a["last"] + 1:b["start"]]
        a["gap"] = sum(g.x1 - g.x0 for g in between)
        a["space_end"] = bool(between) and abs(between[0].base - glyphs[a["last"]].base) <= SAME_LINE
    return lines


def _centred(lines):
    centres = [(ln["x0"] + ln["x1"]) / 2 for ln in lines]
    starts = [ln["x0"] for ln in lines]
    return len(lines) > 1 and max(centres) - min(centres) <= SAME_X and max(starts) - min(starts) > SAME_X


class Columns:
    """The widest printed line (right end and width) of every column of one table, per page: cells with
    the same left and right edges on a page form a column."""

    def __init__(self):
        self.right, self.width = {}, {}

    def add(self, glyphs, boxes):
        if not _has_ink(glyphs):
            return
        for ln in printed_lines(glyphs):
            box = boxes.get(ln["page"])
            if box is None:
                continue
            key = (ln["page"], box[0], box[2])
            self.right[key] = max(self.right.get(key, ln["x1"]), ln["x1"])
            self.width[key] = max(self.width.get(key, 0.0), ln["x1"] - ln["x0"])


def columns_of(cells):
    """Columns of a table from its cells: (paragraphs, boxes) pairs, a paragraph being a list of items."""
    cols = Columns()
    for paras, boxes in cells:
        for para in paras:
            cols.add(_glyphs(para), boxes)
    return cols


def typed_breaks(glyphs, boxes, cols, note):
    """Indexes of the glyphs (first ink of a line) that follow a typed line break; `note(kind, reason,
    glyphs before, glyphs after)` records each break and each undecided line end."""
    lines = printed_lines(glyphs)
    found = set()
    for a, b in zip(lines, lines[1:]):
        box = boxes.get(a["page"])
        if b["page"] != a["page"] or not a["space_end"] or box is None:
            continue
        key = (a["page"], box[0], box[2])
        same_page = [ln for ln in lines if ln["page"] == a["page"]]
        right = a["x1"] + a["gap"] + b["first_word"]
        width = right - a["x0"]
        before, after = glyphs[a["lead"]:b["start"]], glyphs[b["start"]:]
        if right <= cols.right[key]:
            found.add(b["start"])
            note("line", "the next word would have fitted on the line (left of the column's widest line)",
                 before, after)
        elif _centred(same_page) and width <= cols.width[key]:
            found.add(b["start"])
            note("line", "the next word would have fitted on the centred line (within the column's widest "
                         "line)", before, after)
        elif (width <= box[2] - box[0]) and (abs(a["x0"] - b["x0"]) > SAME_X or right <= box[2]):
            note("undecided", f"the next word would have ended {right - cols.right[key]:.1f} pt beyond the "
                              f"column's widest line, {box[2] - right:.1f} pt inside the cell's edge: kept as a "
                              f"wrap", before, after)
    return found


def _same_line(a, b):
    """B's first character is printed on the line where A's last character is."""
    last = [g for g in a if not g.text.isspace()][-1]
    first = next(g for g in b if not g.text.isspace())
    return first.page == last.page and abs(first.base - last.base) <= SAME_LINE and first.x0 >= last.x1 - SAME_LINE


def _merge(paras, note):
    """Joins a paragraph to the one before it where it continues it (same printed line, or the next page
    with evidence for one paragraph)."""
    out = []
    for para in paras:
        prev = out[-1] if out else None
        a, b = (_glyphs(prev) if prev else []), _glyphs(para)
        if prev is not None:
            joined, why = False, "a new paragraph of the cell"
            if not (_has_ink(a) and _has_ink(b)):
                pass
            elif _same_line(a, b):
                joined, why = True, "the next paragraph starts on the printed line where this one ends"
            elif next(g for g in b if not g.text.isspace()).page != [g for g in a if not g.text.isspace()][-1].page:
                verdict, reason = decide(a, b, False, False)
                joined, why = verdict == FOR, f"page break: {reason}"
            if joined:
                note("one paragraph", why, a, b)
                if prev[-1][0] == "glyphs" and para[0][0] == "glyphs":
                    prev[-1] = ("glyphs", prev[-1][1] + para[0][1])
                    prev.extend(para[1:])
                else:
                    prev.extend(para)
                continue
            note("paragraph", why, a, b)
        out.append(list(para))
    return out


def lines_of_cell(paras, boxes, cols, note):
    """The cell's printed entries: a list of item lists (('glyphs', [...]) / ('figure', f)), written with
    `<br>` between them. Paragraphs with no content are left out."""
    out = []
    printed = [p for p in paras if _has_ink(_glyphs(p)) or any(what != "glyphs" for what, _ in p)]
    for para in _merge(printed, note):
        glyphs = _glyphs(para)
        breaks = typed_breaks(glyphs, boxes, cols, note) if _has_ink(glyphs) else set()
        at = {id(glyphs[i]) for i in breaks}
        current = []
        for what, val in para:
            if what != "glyphs":
                current.append((what, val))
                continue
            part = []
            for g in val:
                if id(g) in at:
                    if part:
                        current.append(("glyphs", part))
                    if current:
                        out.append(current)
                    current, part = [], []
                part.append(g)
            if part:
                current.append(("glyphs", part))
        out.append(current)
    return out


def join(pieces):
    """Cell HTML from the HTML of each entry (entries that print nothing are left out)."""
    return BR.join(p for p in pieces if p)
