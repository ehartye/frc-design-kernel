"""Reads manual.md back, exactly as references/manual-format.md defines it (used by the audit and by
--describe/--embed). Pure standard library."""
import html
import re
from html.parser import HTMLParser

PAGE = re.compile(r"^<!-- page (\d+) -->$")
FIGURE = re.compile(r"^!\[(.*)\]\((figures/p\d+-\d+\.png)\)$")
DESCRIPTION = "> **Image description:**"
BOX = "> **Box**"
HEADING = re.compile(r"^(#{1,6}) (.*)$")
INLINE_TAG = re.compile(r"</?(sup|sub)>")


class Document:
    def __init__(self):
        self.markers = []        # page numbers in the order the markers appear
        self.body = {}           # page -> list of text lines (markup removed)
        self.tables = []         # [(page section at the table's start, html without page marker lines)]
        self.table_markers = []  # per table: [(page, number of rows before the marker)]
        self.figures = []        # [{"file", "alt", "page", "description", "line"}]
        self.problems = []       # format violations


def unescape_md(text):
    """Body text without Markdown markup: \\X -> X, the ** (bold) and ~~ (struck out) markers and the
    <sup> <sub> tags (raised, lowered) removed. A printed '<' is always escaped, so a bare tag is markup."""
    out, i = [], 0
    while i < len(text):
        ch = text[i]
        tag = INLINE_TAG.match(text, i)
        if ch == "\\" and i + 1 < len(text) and text[i + 1] in "\\*_`~[]<>&#!":
            out.append(text[i + 1])
            i += 2
        elif text.startswith("**", i) or text.startswith("~~", i):
            i += 2
        elif tag:
            i = tag.end()
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def inline_tag_problem(text):
    """Why the <sup>/<sub> tags of a line are not well formed (each opened and closed again, not nested,
    not empty), or None."""
    open_tag, start = None, 0
    for m in INLINE_TAG.finditer(re.sub(r"\\.", "", text)):
        closing, name = m.group(0).startswith("</"), m.group(1)
        if not closing and open_tag is None:
            open_tag, start = name, m.end()
        elif closing and open_tag == name and m.start() > start:
            open_tag = None
        else:
            return f"<{name}> tags nested, unopened or empty"
    return f"<{open_tag}> not closed" if open_tag else None


def parse(text):
    doc = Document()
    page = 0
    lines = text.split("\n")
    for k, line in enumerate(lines):
        why = inline_tag_problem(line)
        if why:
            doc.problems.append(f"line {k + 1}: {why}")
    i = 0
    while i < len(lines):
        line = lines[i]
        m = PAGE.match(line)
        if m:
            page = int(m.group(1))
            doc.markers.append(page)
            i += 1
            continue
        if line.startswith("<table"):
            j = i
            while j < len(lines) and lines[j] != "</table>":
                j += 1
            start, kept, inside = page, [], []
            for k in range(i, min(j + 1, len(lines))):
                m = PAGE.match(lines[k])
                if not m:
                    kept.append(lines[k])
                    continue
                page = int(m.group(1))
                doc.markers.append(page)
                inside.append((page, sum(1 for x in kept if x.startswith("<tr"))))
                nxt = next((x for x in lines[k + 1:j] if not PAGE.match(x)), "</table>")
                if not kept[-1].endswith("</tr>") or not nxt.startswith("<tr"):
                    doc.problems.append(f"line {k + 1}: a page marker inside a table must stand on its own line "
                                        "between two rows (after </tr>, before <tr>)")
            doc.tables.append((start, "\n".join(kept)))
            doc.table_markers.append(inside)
            i = j + 1
            continue
        m = FIGURE.match(line)
        if m:
            doc.figures.append({"alt": m.group(1), "file": m.group(2), "page": page, "description": None, "line": i})
            i += 1
            continue
        if line.startswith(DESCRIPTION):
            parts = [line[len(DESCRIPTION):].strip()]
            j = i + 1
            while j < len(lines) and lines[j].startswith(">"):
                parts.append(lines[j][1:].strip())
                j += 1
            desc = " ".join(p for p in parts if p)
            if doc.figures and doc.figures[-1]["description"] is None:
                doc.figures[-1]["description"] = desc
            else:
                doc.problems.append(f"line {i + 1}: image description without a figure before it")
            i = j
            continue
        if line == BOX:
            i += 1
            continue
        if line.startswith(">"):
            body = line[2:] if line.startswith("> ") else line[1:]
            doc.body.setdefault(page, []).append(unescape_md(body))
            i += 1
            continue
        m = HEADING.match(line)
        if m:
            doc.body.setdefault(page, []).append(unescape_md(m.group(2)))
        elif line.strip():
            doc.body.setdefault(page, []).append(unescape_md(line))
        i += 1
    return doc


class _TableParser(HTMLParser):
    """One <table>: rows of cells {text, th, rowspan, colspan, images}."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows, self.cell = [], None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "tr":
            self.rows.append([])
        elif tag in ("td", "th"):
            self.cell = {"text": [], "th": tag == "th", "rowspan": int(a.get("rowspan") or 1),
                         "colspan": int(a.get("colspan") or 1), "images": []}
        elif tag == "img" and self.cell is not None:
            self.cell["images"].append(a.get("src"))
            self.cell["text"].append(" ")
        elif tag == "br" and self.cell is not None:
            self.cell["text"].append(" ")

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell is not None:
            self.cell["text"] = normalize_space("".join(self.cell["text"]))
            self.rows[-1].append(self.cell)
            self.cell = None

    def handle_data(self, data):
        if self.cell is not None:
            self.cell["text"].append(data)


def parse_table(table_html):
    p = _TableParser()
    p.feed(table_html)
    return p.rows


def cell_text_from_record(cell_html):
    """The plain text of a cell as stored in conversion.json (HTML with <del>, <sup>, <sub>, <img> and the
    <br> between printed lines, which reads as a space)."""
    t = re.sub(r"<img [^>]*>|<br>", " ", cell_html)
    t = re.sub(r"</?(del|sup|sub)>", "", t)
    return normalize_space(html.unescape(t))


def row_pages(grid):
    """The page each row of a table record (conversion.json `grid`) begins on: the first page printing
    any of its own cells (a row split by a page break and joined begins on its first page); None for a
    row that prints nothing."""
    return [min((p for c in row for p in c["pages"]), default=None) for row in grid]


def markers_in_table(grid, start_page):
    """[(page, number of rows before the marker)]: the page markers manual.md writes inside a table that
    starts in the section of page start_page. The marker of each later page stands directly before the
    first row that begins on that page; the marker of a page on which no row begins stands with the
    marker of the next page on which one does (pages after the table's last row begins are marked after
    the table)."""
    out, page = [], start_page
    for k, p in enumerate(row_pages(grid)):
        while p is not None and page < p:
            page += 1
            out.append((page, k))
    return out


def normalize_space(text):
    return re.sub(r"\s+", " ", text).strip()
