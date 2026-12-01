"""Glyph sequences to text: styles (bold, struck out, raised, lowered), whitespace, Markdown or HTML
escaping, page breaks.

Lines are joined exactly as printed: Word prints the space at the end of a wrapped line, and a line that
ends in a hyphen continues the same word (in-person, kt-4600), so the glyphs are concatenated and nothing
is inserted or removed. The only exception is a soft hyphen (U+00AD) at a line end, which marks a word
broken by hyphenation: it is dropped and the word joined (no FIRST manual so far contains one).

Superscripts and subscripts are decided from the printed geometry, per printed line (see
vertical_positions): a glyph printed at most SMALL times the line's largest size whose baseline sits at
least RAISED times that size above the line's baseline is raised (<sup>), at least LOWERED times below it
lowered (<sub>). Word prints both at about 0.65 of the size, raised about 0.35 or lowered about 0.1.
"""
import html
import re
import statistics

from .glyphs import is_bold_font

SOFT_HYPHEN = "­"
MD_ESCAPE = set("\\*`[]<")
_ENTITY = re.compile(r"&(#\d+|#x[0-9a-fA-F]+|[A-Za-z][A-Za-z0-9]*);")
SUP, SUB, LEVEL = "sup", "sub", ""
SMALL, RAISED, LOWERED = 0.8, 0.2, 0.05


def mark_strikes(page):
    """Sets glyph.strike for glyphs crossed by a thin rule at mid height (Word draws strike-through as a
    filled rectangle 0.3-1.5 pt high through the middle of the letters, in the text colour)."""
    rules = [s for s in page.shapes if s.kind in ("rect", "line") and s.height <= 1.5 and s.width >= 1.0]
    if not rules:
        return []
    bands = {}
    for g in page.glyphs:
        if not g.text.isspace():
            for b in range(int(g.top // 4), int(g.bottom // 4) + 1):
                bands.setdefault(b, []).append(g)
    struck = []
    for r in rules:
        mid = (r.top + r.bottom) / 2
        for g in bands.get(int(mid // 4), ()):
            if g.x1 <= r.x0 + 0.3 or g.x0 >= r.x1 - 0.3:
                continue
            h = g.bottom - g.top
            if g.top + 0.35 * h <= mid <= g.bottom - 0.25 * h:
                if not g.strike:
                    struck.append(g)
                g.strike = True
    return struck


def is_new_line(prev, g):
    if g.page != prev.page:
        return True
    if g.top >= prev.bottom - 0.25 * prev.size:
        return True
    return g.x0 < prev.x1 - 2 and g.top > prev.top + 0.5 * prev.size


def split_pages(glyphs):
    """[(page, [glyphs])] in order; a new part starts where the glyph sequence moves to another page."""
    parts = []
    for g in glyphs:
        if not parts or parts[-1][0] != g.page:
            parts.append((g.page, []))
        parts[-1][1].append(g)
    return parts


def _same_line(prev, g):
    """True while g continues the printed line of prev: same page, not moving back to the left, and the
    two glyph boxes overlap vertically (a raised or lowered glyph overlaps the line it belongs to)."""
    return g.page == prev.page and g.x0 >= prev.x0 - 0.5 and g.top < prev.bottom and g.bottom > prev.top


def vertical_positions(glyphs):
    """[SUP | SUB | LEVEL] for each glyph. The sequence is cut into printed lines (_same_line); on each line
    the reference size S is the largest size of its upright, non-space glyphs and the reference baseline
    the median baseline of the glyphs larger than SMALL * S. A glyph of at most SMALL * S is SUP when its
    baseline lies at least RAISED * S above the reference, SUB when at least LOWERED * S below it. A space
    is classified the same way against the line of the glyph before it (Word prints the space typed inside
    a superscript small and raised); rotated glyphs stay LEVEL."""
    pos = [LEVEL] * len(glyphs)
    line, spaces, last = [], [], None
    for k, g in enumerate(glyphs):
        if not g.upright:
            continue
        if g.text.isspace():
            if last is not None and g.page == last.page:
                spaces.append(k)
            continue
        if last is not None and not _same_line(last, g):
            _classify(line, spaces, glyphs, pos)
            line, spaces = [], []
        line.append(k)
        last = g
    _classify(line, spaces, glyphs, pos)
    return pos


def _classify(line, spaces, glyphs, pos):
    if len(line) < 2:
        return
    size = max(glyphs[k].size for k in line)
    body = [glyphs[k].base for k in line if glyphs[k].size > SMALL * size]
    base = statistics.median(body)
    for k in line + spaces:
        g = glyphs[k]
        if g.size <= SMALL * size:
            if base - g.base >= RAISED * size:
                pos[k] = SUP
            elif g.base - base >= LOWERED * size:
                pos[k] = SUB


def styled_chars(glyphs, use_bold=True):
    """[(char, bold, strike, position)] with soft hyphens at line ends removed and whitespace runs
    collapsed; position is SUP, SUB or LEVEL (vertical_positions)."""
    out = []
    pos = vertical_positions(glyphs)
    for idx, g in enumerate(glyphs):
        nxt = glyphs[idx + 1] if idx + 1 < len(glyphs) else None
        if g.text == SOFT_HYPHEN and (nxt is None or is_new_line(g, nxt)):
            continue
        bold = use_bold and is_bold_font(g.font)
        for ch in g.text:
            if ch.isspace():
                if out and out[-1][0] != " ":
                    out.append((" ", False, False, pos[idx]))
            else:
                out.append((ch, bold, g.strike, pos[idx]))
    while out and out[0][0] == " ":
        out.pop(0)
    while out and out[-1][0] == " ":
        out.pop()
    return out


def plain_text(glyphs):
    """The characters only, without any markup (used for decisions, captions and rule headlines)."""
    return "".join(c[0] for c in styled_chars(glyphs, use_bold=False))


def _runs(chars):
    """Groups characters into ((bold, strike), [(char, position)]) runs; a space takes the style of its
    neighbours where both sides agree, otherwise it is plain; it keeps its own printed position."""
    runs = []
    for i, (ch, bold, strike, position) in enumerate(chars):
        style = (bold, strike)
        if ch == " ":
            before = chars[i - 1] if i > 0 else None
            after = chars[i + 1] if i + 1 < len(chars) else None
            both = before is not None and after is not None
            style = (before[1], before[2]) if both and before[1:3] == after[1:3] else (False, False)
            if not any(c is not None and c[3] == position for c in (before, after)):
                position = LEVEL   # a raised space only joins raised text next to it
        if runs and runs[-1][0] == style:
            runs[-1][1].append((ch, position))
        else:
            runs.append([style, [(ch, position)]])
    return [(style, items) for style, items in runs]


def md_escape(text, at_start):
    """The text with Markdown markup characters backslash-escaped (md_escape_chars)."""
    return "".join(md_escape_chars(text, at_start))


def md_escape_chars(text, at_start):
    """Backslash-escapes only what would otherwise become Markdown markup: \\ * ` [ ] < always; _ at a word
    edge; ~ next to another ~; & that would start an entity; # and > at the start of a paragraph. A
    single printed ~ ("~13 mm") stays as it is. Returns the escaped text of each character."""
    out = []
    for i, ch in enumerate(text):
        prev = text[i - 1] if i > 0 else " "
        nxt = text[i + 1] if i + 1 < len(text) else " "
        if ch in MD_ESCAPE or \
                (ch == "_" and not (prev.isalnum() and nxt.isalnum())) or \
                (ch == "~" and (prev == "~" or nxt == "~")) or \
                (ch == "&" and _ENTITY.match(text, i)) or \
                (ch in "#>" and at_start and i == 0):
            out.append("\\" + ch)
        else:
            out.append(ch)
    return out


def _tagged(pieces, positions):
    """Joins escaped character pieces, wrapping each raised or lowered stretch in <sup> or <sub>."""
    out, cur = [], LEVEL
    for piece, p in zip(pieces, positions):
        if p != cur:
            if cur:
                out.append(f"</{cur}>")
            if p:
                out.append(f"<{p}>")
            cur = p
        out.append(piece)
    if cur:
        out.append(f"</{cur}>")
    return "".join(out)


def _split_space(items):
    """(leading spaces, core items, trailing spaces) of a run."""
    text = "".join(ch for ch, _ in items)
    lead = len(text) - len(text.lstrip(" "))
    trail = len(text) - len(text.rstrip(" "))
    return text[:lead], items[lead:len(items) - trail], text[len(text) - trail:]


def to_markdown(glyphs, use_bold=True):
    """Markdown for a glyph sequence: **bold**, ~~struck out~~, <sup>/<sub>, everything else escaped."""
    pieces = []
    for (bold, strike), items in _runs(styled_chars(glyphs, use_bold)):
        lead, core, trail = _split_space(items)
        if not core:
            pieces.append(lead + trail)
            continue
        escaped = md_escape_chars("".join(ch for ch, _ in core), at_start=not pieces)
        body = _tagged(escaped, [p for _, p in core])
        if bold:
            body = f"**{body}**"
        if strike:
            body = f"~~{body}~~"
        pieces.append(lead + body + trail)
    return "".join(pieces)


def to_html(glyphs):
    """HTML text for a table cell: escaped, struck-out text in <del>, raised and lowered text in <sup> and
    <sub>, no other markup."""
    pieces = []
    for (_, strike), items in _runs(styled_chars(glyphs, use_bold=False)):
        lead, core, trail = _split_space(items)
        body = _tagged([html.escape(ch, quote=False) for ch, _ in core], [p for _, p in core])
        if strike and core:
            body = f"<del>{body}</del>"
        pieces.append(lead + body + trail)
    return "".join(pieces)


def struck_runs(glyphs):
    """The struck-out words of a glyph sequence, as plain text runs (for conversion.json)."""
    out, cur = [], []
    for g in glyphs:
        if g.strike and not g.text.isspace():
            cur.append(g.text)
        elif g.strike:
            if cur:
                cur.append(" ")
        elif cur:
            out.append("".join(cur).strip())
            cur = []
    if cur:
        out.append("".join(cur).strip())
    return [r for r in out if r]
