"""Reading the converted manual (`manual/manual.md`): pages from its page markers, words with the markup removed.

The converted manual is the only form of a manual agents read (the skill's conversion step makes it). Its format
(skills/season-rules-breakdown/references/manual-format.md): `<!-- page N -->` before each PDF page's content; one
paragraph per line; `**bold**`, `~~struck out~~`, `<sup>`/`<sub>`; boxes as `> ` blockquotes under `> **Box**`;
HTML tables; figures as images with an agent's description. Here every block becomes plain words: markup and
escapes removed, struck-out words dropped (they are deleted text), each table's cells joined in reading order,
figure images and their descriptions left out (a description is an agent's, never the manual's words), and a
paragraph that a page marker splits joined again (the page is where it starts).
"""

import html
import re
from pathlib import Path

PAGE_MARK = re.compile(r"^<!-- page (\d+) -->\s*$")
RULE_KEY = re.compile(
    r"^(?:\*\*|#{1,6}\s+\d+(?:\.\d+)*\s+(?:\*\*)?)([A-Z]{1,2}\d{1,3}(?:-[A-Z])?)(?:\*\*)?(?=[.\s*]|$)"
)
"""A numbered rule starts a paragraph in bold ('**G104 \\*Stay light.** ...' or '**G15-A. ...**') or a
numbered heading ('### 3.2.5.2 **G19**' or '### 3.2.5.2 G19')."""
STRUCK = re.compile(r"~~.*?~~|<del>.*?</del>", re.S)
TAG = re.compile(r"</?(?:sup|sub|th|td|tr|table|br)\b[^>]*>|<img\b[^>]*>", re.I)
ESCAPE = re.compile(r"\\([\\`*_\[\]<>#~&|])")
FIGURE_LINE = re.compile(r"^!\[.*\]\(figures/[^)]*\)\s*$")
DESCRIPTION = re.compile(r"^>\s*\*\*Image description:\*\*")


def plain(line: str) -> str:
    """One line of manual.md as plain words: no bold, struck-out words dropped, tags and escapes removed; a cell
    boundary or a `<br>` between a cell's entries is a space."""
    text = STRUCK.sub("", line)
    text = re.sub(r"</t[dh]>|<br\s*/?>", " ", text)
    text = TAG.sub("", text).replace("**", "")
    text = ESCAPE.sub(r"\1", text)
    return " ".join(html.unescape(text).split())


def _joins(prev: str, nxt: str) -> bool:
    """Whether a page marker between these two lines splits one paragraph (text right before and after it)."""
    def text(x: str) -> bool:
        x = x.strip()
        return bool(x) and x != ">" and not x.startswith(("<table", "<tr", "</table", "#", "<!--"))
    return text(prev) and text(nxt)


def blocks(md: str) -> list[tuple[int, str, str]]:
    """(page, raw first line, plain words) for every paragraph, heading, list item, box paragraph and table of
    the manual, in order; a paragraph a page marker splits is one block on the page where it starts."""
    lines = md.split("\n")
    out: list[tuple[int, str, str]] = []
    page, i, table = 0, 0, None
    while i < len(lines):
        line = lines[i]
        mark = PAGE_MARK.match(line)
        if mark:
            page = int(mark.group(1))
            if out and table is None and i + 1 < len(lines) and _joins(lines[i - 1], lines[i + 1]):
                nxt = lines[i + 1][2:] if lines[i + 1].startswith("> ") else lines[i + 1]
                p, raw, words = out[-1]
                glue = "" if words.endswith("-") else " "
                out[-1] = (p, raw, words + glue + plain(nxt))
                i += 2
                continue
            i += 1
            continue
        if table is not None:
            table[2].append(line)
            if line.strip().startswith("</table"):
                out.append((table[0], table[1], plain(" ".join(table[2]))))
                table = None
            i += 1
            continue
        if line.strip().startswith("<table"):
            table = (page, line, [line])
        elif line.strip() and line.strip() != ">" and not FIGURE_LINE.match(line) and not DESCRIPTION.match(line):
            body = line[2:] if line.startswith("> ") else line
            if body.strip() != "**Box**":
                out.append((page, line, plain(body)))
        i += 1
    return out


def page_text(md: str) -> list[tuple[int, str]]:
    """(PDF page, plain words) for every block of the manual, in order."""
    return [(page, words) for page, _, words in blocks(md) if words]


def rule_numbers_in(md: str) -> list[str]:
    """Numbered rules the manual prints, in order, each once: a bold key starting a paragraph."""
    seen: dict[str, None] = {}
    for _, raw, _ in blocks(md):
        m = RULE_KEY.match(raw)
        if m:
            seen.setdefault(m.group(1))
    return list(seen)


def rule_texts(md: str) -> dict[str, dict]:
    """Each numbered rule's words, from its key to the next rule or heading (headline, items, notes, boxes,
    tables, figure captions; markup removed): {key: {"page": n, "text": words}}, n the PDF page of the page
    marker before the rule's first words. A key printed in several places keeps its longest passage."""
    found: dict[str, dict] = {}
    key, buf, start = None, [], 0

    def close() -> None:
        text = " ".join(" ".join(buf).split())
        if key and len(text) > len(found.get(key, {}).get("text", "")):
            found[key] = {"page": start, "text": text}
    for page, raw, words in blocks(md):
        m = RULE_KEY.match(raw)
        if m or raw.startswith("#"):
            close()
            key, buf, start = (m.group(1), [], page) if m else (None, [], page)
        if key and words:
            buf.append(words.lstrip("#").strip() if m and raw.startswith("#") else words)
    close()
    return found


CELL = re.compile(r"<(t[hd])\b([^>]*)>(.*?)</t[hd]>", re.S)
SPAN = re.compile(r'(rowspan|colspan)="?(\d+)')


def tables(md: str) -> list[dict]:
    """Every HTML table of the manual, in order: {"n", "caption", "page", "rows"}. The caption is the line printed
    just before the table (its "Table N-M ..." caption, or the heading over it). Each row: {"page": the PDF page it
    begins on (a page marker inside the table moves it), "cells": [{"text", "entries" (one per `<br>`-separated
    entry), "header", "rowspan", "colspan"}] as printed, "values": one text per column with every merged cell
    filled into each row and column it spans, "quote": the row's own printed words in reading order (a merged cell
    belongs to the first row it spans), which is exactly in the text the statement check and `quotes` read}."""
    out: list[dict] = []
    lines = md.split("\n")
    page, i, caption = 0, 0, ""
    while i < len(lines):
        line = lines[i].strip()
        mark = PAGE_MARK.match(line)
        if mark:
            page = int(mark.group(1))
        elif line.startswith("<table"):
            start, rows, held = page, [], {}
            while not lines[i].strip().startswith("</table"):
                i += 1
                row = lines[i].strip()
                mark = PAGE_MARK.match(row)
                if mark:
                    page = int(mark.group(1))
                elif row.startswith("<tr"):
                    rows.append(_row(row, page, held))
            out.append({"n": len(out) + 1, "caption": caption, "page": start, "rows": rows})
        elif line and not FIGURE_LINE.match(line) and not DESCRIPTION.match(line) and line != ">":
            caption = plain(line.lstrip("#").strip())
        i += 1
    return out


def _row(raw: str, page: int, held: dict[int, list]) -> dict:
    """One `<tr>` line: its cells as printed and its values with the cells merged from rows above filled in.
    `held` maps a column to [text, rows still to fill] for rowspans running down from earlier rows."""
    cells, values, col = [], [], 0
    for tag, attrs, body in CELL.findall(raw):
        spans = {k: int(v) for k, v in SPAN.findall(attrs)}
        cell = {"text": plain(body), "entries": [plain(e) for e in re.split(r"<br\s*/?>", body) if plain(e)],
                "header": tag == "th", "rowspan": spans.get("rowspan", 1), "colspan": spans.get("colspan", 1)}
        cells.append(cell)
        while col in held:
            values.append(held[col][0])
            held[col][1] -= 1
            if not held[col][1]:
                del held[col]
            col += 1
        for _ in range(cell["colspan"]):
            values.append(cell["text"])
            if cell["rowspan"] > 1:
                held[col] = [cell["text"], cell["rowspan"] - 1]
            col += 1
    while col in held:
        values.append(held[col][0])
        held[col][1] -= 1
        if not held[col][1]:
            del held[col]
        col += 1
    return {"page": page, "cells": cells, "values": values,
            "quote": " ".join(c["text"] for c in cells if c["text"])}


def find_table(md: str, name: str) -> dict:
    """The table whose caption starts with `name` (or contains it, when no caption starts with it), or whose
    number in `tables` is `name`."""
    found = tables(md)
    if name.isdigit() and 0 < int(name) <= len(found):
        return found[int(name) - 1]
    for test in (lambda c: c.lower().startswith(name.lower()), lambda c: name.lower() in c.lower()):
        hits = [t for t in found if test(t["caption"])]
        if hits:
            return hits[0]
    raise ValueError(f"no table captioned {name!r}; `table manual/manual.md` lists every table with its caption")


def read_manual(path: str | Path) -> str:
    """The converted manual's text (manual/manual.md, UTF-8). Anything else is refused: the text dump and the PDF
    are never read."""
    p = Path(path)
    if p.is_dir():
        p = p / "manual.md"
    if p.suffix.lower() != ".md":
        raise ValueError(f"{path}: give the converted manual, manual/manual.md (skills/season-rules-breakdown/"
                         f"references/manual-conversion.md); a PDF or a text dump is never read")
    text = p.read_text(encoding="utf-8")
    if "<!-- page 1 -->" not in text:
        raise ValueError(f"{path}: no page markers ('<!-- page 1 -->'): not a converted manual")
    return text
