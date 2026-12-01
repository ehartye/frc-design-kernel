"""Paragraph boundaries where Word's tag tree and the printed page disagree.

Word's tagged PDF writes a paragraph that crosses a page as two paragraph elements, sometimes puts the
first paragraph of the next page (or the next list item) into the element before, and sometimes leaves
the rest of a paragraph in a separate element. The tag tree's grouping is the default; the layout
overrides it only with evidence (references/manual-format.md, "Paragraph boundaries"). For text A that
ends where text B starts:

Evidence against one paragraph (any):
  - one is in a box, the other is not;
  - B's first character has another font size than A's last;
  - B starts with a list marker;
  - B's first line does not start at the left edge of the paragraph's continuation lines (A's lines after
    its first; or, if A has one line, B's own second line);
  - B's first word, after the space printed at the end of A's last line, would have fitted on that line
    (at or below the right end of the widest line of A and B).
Evidence for one paragraph (all, and nothing against):
  - A's last line is full: last end + space + B's first word reaches the paragraph's wrap bound (the
    smallest end + space + next word of any of its wrapped lines; Word wraps a line only when the next
    word does not fit, so the wrap edge lies below every such sum);
  - A's last line ends with the space Word prints at a wrap (after anything but a hyphen), or with a
    hyphen and no space, so the parts read back exactly (one space between them, none after a hyphen);
  - A does not end with sentence punctuation (. : ; ! ?, before closing brackets and quotes): a paragraph
    that ends a sentence on a full last line looks exactly like one that goes on;
  - on the same page: B's first line follows A's last at the paragraph's own line pitch (no paragraph
    spacing between them).
Neither: the PDF cannot decide (for example one line on each side).

Applied as:
  page break, two elements    joined on evidence for (B is written after the page marker line)
  page break, one element     split on evidence against
  same page, one element      split where a line starts with the list marker kind of the element's
                              first line at that line's left edge (a second list item in one element)
  same page, two elements     joined when B starts on the printed line where A ends (B's first character
                              starts where A's last, its space included, ends, on the same baseline), or
                              on the next line with evidence for
Every page-break decision and every split or join on a page is recorded in conversion.json
(`paragraph_breaks`).
"""
import re

from .blocks import HEADINGS, Block, is_boxed
from .textflow import is_new_line, plain_text

TEXT_KINDS = ("para", "item")
LIST_MARKER = re.compile(r"^(?:([•▪◦■□o−–\-])|([A-Za-z])\.|(\d+)\.|\(?([A-Za-z0-9])\))\s")
SENTENCE_END = set(".:;!?")
CLOSERS = ")]}”’\"'»"
HYPHENS = "-‐"
SAME_X = 0.75       # pt: two lines start at the same left edge
SAME_SIZE = 0.05    # pt
SAME_LINE = 0.5     # pt: baselines of one printed line; a character starting where the last one ends
SAME_PITCH = 0.3    # pt: equal line pitches
FOR, AGAINST, UNDECIDED = "for", "against", "undecided"


def line_starts(glyphs):
    """Indexes of the glyphs that start a printed line (spaces never start one)."""
    starts, prev = [], None
    for i, g in enumerate(glyphs):
        if g.text.isspace():
            continue
        if prev is None or is_new_line(prev, g):
            starts.append(i)
        prev = g
    return starts


def lines_of(glyphs):
    """The printed lines of a glyph sequence, each with its glyphs (trailing spaces included)."""
    starts = line_starts(glyphs)
    return [glyphs[s:e] for s, e in zip(starts, starts[1:] + [len(glyphs)])]


def _ink(line):
    return [g for g in line if not g.text.isspace()]


def _first_word(line):
    """Width of the line's first word (its glyphs up to the first space)."""
    word = []
    for g in line:
        if g.text.isspace():
            if word:
                break
            continue
        word.append(g)
    return word[-1].x1 - word[0].x0


def _wrap_gap(line):
    """What the line's end needs before the next word: the printed space's width after a wrap, 0 after a
    hyphen with no space (the word goes on), None if it ends otherwise."""
    last = line[-1]
    if last.text.isspace():
        return last.x1 - last.x0
    if last.text in HYPHENS:
        return 0.0
    return None


def wrap_bounds(lines):
    """(lowest, highest) wrap edge consistent with the lines of one paragraph. Line pairs whose next word
    would have fitted below the widest line are not wraps (a line break typed in the text) and give no
    bound; the upper bound is None when no pair gives one."""
    low = max(_ink(ln)[-1].x1 for ln in lines)
    high = None
    for a, b in zip(lines, lines[1:]):
        gap = _wrap_gap(a)
        if gap is None:
            continue
        need = _ink(a)[-1].x1 + gap + _first_word(b)
        if need > low and (high is None or need < high):
            high = need
    return low, high


def marker_kind(text):
    """The kind of list marker a text starts with (the bullet itself, 'A.', '1.', '(a)'), or None."""
    m = LIST_MARKER.match(text)
    if not m:
        return None
    bullet, letter, number, paren = m.groups()
    return bullet or ("A." if letter else "1." if number else "(a)")


def decide(glyphs_a, glyphs_b, boxed_a, boxed_b):
    """(verdict, reason): FOR, AGAINST or UNDECIDED one paragraph, for text A followed by text B on the
    next line (of the same page or the next)."""
    if boxed_a != boxed_b:
        return AGAINST, "one is in a box, the other is not"
    la, lb = lines_of(glyphs_a), lines_of(glyphs_b)
    last, first = _ink(la[-1]), _ink(lb[0])
    if abs(last[-1].size - first[0].size) > SAME_SIZE:
        return AGAINST, "font size changes"
    if marker_kind(plain_text(glyphs_b)):
        return AGAINST, "the next text starts with a list marker"
    if len(la) > 1 or len(lb) > 1:
        left = _ink(la[1] if len(la) > 1 else lb[1])[0].x0
        if abs(first[0].x0 - left) > SAME_X:
            return AGAINST, "the next text's first line is not at the paragraph's continuation indent"
    gap = _wrap_gap(la[-1])
    low, high = wrap_bounds(la + lb)
    need = last[-1].x1 + (gap or 0.0) + _first_word(lb[0])
    if need <= low:
        return AGAINST, "the next text's first word would have fitted on the last line"
    if len(la) == 1 and len(lb) == 1:
        return UNDECIDED, "one line on each side: no continuation indent to compare"
    if gap is None:
        return UNDECIDED, "the last line ends neither with a printed space nor with a hyphen"
    if gap and last[-1].text in HYPHENS:
        return UNDECIDED, "the last line ends with a hyphen and a space: the parts would not read back exactly"
    if high is None or need < high:
        return UNDECIDED, "the paragraph's lines do not show that the last line is full"
    end = plain_text(glyphs_a).rstrip(CLOSERS)
    if end and end[-1] in SENTENCE_END:
        return UNDECIDED, "a sentence ends on the full last line"
    return FOR, "full last line, same indent, font and container"


def _same_pitch(glyphs_a, glyphs_b):
    """True when B's first line follows A's last (same page) at the line pitch of A's and B's own lines
    (every pair of their consecutive lines on one page; all must agree)."""
    la = [_ink(ln) for ln in lines_of(glyphs_a)]
    lb = [_ink(ln) for ln in lines_of(glyphs_b)]
    pitches = [y[0].base - x[0].base for part in (la, lb) for x, y in zip(part, part[1:]) if x[0].page == y[0].page]
    if not pitches or max(pitches) - min(pitches) > SAME_PITCH:
        return False
    step = lb[0][0].base - la[-1][0].base
    return abs(step - pitches[0]) <= SAME_PITCH


def _entry(where, one_element, joined, verdict, reason, a, b):
    page = next(g for g in b if not g.text.isspace()).page
    return {"page": page, "where": where, "one_element": one_element, "joined": joined, "evidence": verdict,
            "reason": reason, "before": plain_text(a)[-40:], "after": plain_text(b)[:40]}


def _piece(block, glyphs, ctx):
    """A paragraph split off an element: its own box status; a heading when all its text is tagged as
    heading text."""
    ink = [g for g in glyphs if not g.text.isspace()]
    kind = "heading" if all(g.tag in HEADINGS for g in ink) else block.kind
    b = Block(kind, block.node, block.seq)
    b.glyphs, b.level = glyphs, block.level
    b.place(ink[0].page, ink[0].top, ink[-1].page)
    b.boxed = kind != "heading" and is_boxed(block.node, glyphs, ctx)
    return b


def split_element(block, ctx, records):
    """The block, or the paragraphs it splits into (page breaks with evidence against one paragraph; a
    second list item inside the element)."""
    glyphs = block.glyphs
    starts = line_starts(glyphs)
    first_line = glyphs[starts[0]:starts[1]] if len(starts) > 1 else glyphs
    kind = marker_kind(plain_text(first_line))
    first_x = _ink(first_line)[0].x0
    cuts, boxed = [0], [block.boxed]
    for k in range(1, len(starts)):
        s = starts[k]
        g = glyphs[s]
        prev = glyphs[starts[k - 1]]
        a = glyphs[cuts[-1]:s]
        if g.page != prev.page:
            end = next((starts[j] for j in range(k + 1, len(starts)) if glyphs[starts[j]].page != g.page),
                       len(glyphs))
            b = glyphs[s:end]
            nxt = is_boxed(block.node, b, ctx)
            verdict, reason = decide(a, b, boxed[-1], nxt)
            records.append(_entry("page break", True, verdict != AGAINST, verdict, reason, a, b))
            if verdict == AGAINST:
                cuts.append(s)
                boxed.append(nxt)
        elif kind and abs(g.x0 - first_x) <= SAME_X and \
                marker_kind(plain_text(glyphs[s:starts[k + 1] if k + 1 < len(starts) else len(glyphs)])) == kind:
            records.append(_entry("same page", True, False, AGAINST,
                                  "a second list item with the element's marker starts inside the element", a,
                                  glyphs[s:]))
            cuts.append(s)
            boxed.append(is_boxed(block.node, glyphs[s:], ctx))
    if len(cuts) == 1:
        return [block]
    parts = [glyphs[c:e] for c, e in zip(cuts, cuts[1:] + [len(glyphs)])]
    pieces = [_piece(block, gs, ctx) for gs in parts]
    pieces[0].boxed = block.boxed
    return pieces


def _same_line(a, b):
    """B's first character starts where A's last character (its space included) ends, on its baseline."""
    last, first = a.glyphs[-1], next(g for g in b.glyphs if not g.text.isspace())
    ink = next(g for g in reversed(a.glyphs) if not g.text.isspace())
    return first.page == ink.page and abs(first.base - ink.base) <= SAME_LINE and \
        abs(first.x0 - last.x1) <= SAME_LINE


def join_same_page(blocks, records):
    """Merges text blocks that continue the paragraph before them on the same page."""
    out = []
    for b in blocks:
        a = out[-1] if out else None
        if a is None or a.kind not in TEXT_KINDS or b.kind not in TEXT_KINDS or b.page != a.last_page \
                or a.boxed != b.boxed:
            out.append(b)
            continue
        if _same_line(a, b):
            where, reason = "same line", "the next text starts on the printed line where the paragraph ends"
        else:
            verdict, reason = decide(a.glyphs, b.glyphs, a.boxed, b.boxed)
            if verdict != FOR or not _same_pitch(a.glyphs, b.glyphs):
                out.append(b)
                continue
            where, reason = "next line", reason + ", line pitch without paragraph spacing"
        records.append(_entry(where, False, True, FOR, reason, a.glyphs, b.glyphs))
        a.glyphs = a.glyphs + b.glyphs
        a.last_page = max(a.last_page, b.last_page)
    return out


def mark(blocks, ctx):
    """Applies the paragraph boundary rules; sets `continues` on every text block that continues the
    paragraph before it over a page break. Returns (blocks, records)."""
    records, split, split_off = [], [], set()
    for b in blocks:
        if b.kind in TEXT_KINDS:
            pieces = split_element(b, ctx, records)
            split_off.update(id(p) for p in pieces[1:])      # their boundaries are decided already
            split += pieces
        else:
            split.append(b)
    out = join_same_page(split, records)
    for a, b in zip(out, out[1:]):
        if a.kind not in TEXT_KINDS or b.kind not in TEXT_KINDS or b.page != a.last_page + 1 \
                or id(b) in split_off:
            continue
        verdict, reason = decide(a.glyphs, b.glyphs, a.boxed, b.boxed)
        b.continues = verdict == FOR
        records.append(_entry("page break", False, b.continues, verdict, reason, a.glyphs, b.glyphs))
    records.sort(key=lambda r: r["page"])
    return out, records
