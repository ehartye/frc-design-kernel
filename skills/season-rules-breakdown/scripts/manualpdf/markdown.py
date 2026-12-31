"""Writes manual.md from the ordered blocks. The format is specified in references/manual-format.md."""
import re

from .mdparse import markers_in_table
from .textflow import plain_text, split_pages, to_markdown

PENDING = "PENDING"
BOX_LINE = "> **Box**"
DESCRIPTION_PREFIX = "> **Image description:** "
_SECTION = re.compile(r"^(\d+(?:\.\d+)*)(?=\s|$)")


def heading_level(text, tag):
    m = _SECTION.match(text)
    if m:
        return min(6, m.group(1).count(".") + 1)
    if tag and len(tag) == 2 and tag[0] == "H" and tag[1].isdigit():
        return min(6, int(tag[1]))
    return 1


def figure_alt(fig):
    return fig.caption or f"Figure on page {fig.page}"


class Writer:
    def __init__(self, page_count):
        self.page_count = page_count
        self.out = []
        self.page = 0

    def blank(self):
        if self.out and self.out[-1] != "":
            self.out.append("")

    def to_page(self, page, inline=False):
        """Writes the markers of every page up to `page`. Inline markers (inside a paragraph that continues
        on the next page) are written without blank lines around them."""
        while self.page < page:
            self.page += 1
            if not inline:
                self.blank()
            self.out.append(f"<!-- page {self.page} -->")
            if not inline:
                self.out.append("")

    def text_lines(self, glyphs, prefix="", use_bold=True, inline=False, bold_prefix=0):
        """A paragraph, split into lines at page breaks with a page marker line between them. `inline`:
        the markers before its first line are written without blank lines too (a continued paragraph,
        or a paragraph inside a box)."""
        parts = split_pages(glyphs)
        first = True
        for page, gs in parts:
            md = to_markdown(gs, use_bold)
            if not md:
                continue
            if first and bold_prefix and not md.startswith("**"):
                md = f"**{md[:bold_prefix]}**{md[bold_prefix:]}"
            if first and not inline:
                self.to_page(page)
            elif page > self.page:
                self.to_page(page, inline=True)
            first = False
            self.out.append(prefix + md)

    def unblank(self):
        while self.out and self.out[-1] == "":
            self.out.pop()

    def heading(self, block):
        text = plain_text(block.glyphs)
        level = heading_level(text, block.node.type if block.node is not None else None)
        self.to_page(block.page)
        self.blank()
        parts = split_pages(block.glyphs)
        body = " ".join(to_markdown(gs, use_bold=False) for _, gs in parts)
        self.out.append("#" * level + " " + body)
        if parts and parts[-1][0] > self.page:
            self.to_page(parts[-1][0])
        self.blank()

    def paragraph(self, block):
        """A paragraph; one that continues the paragraph before it over a page break (continuation.py)
        follows it directly, the page marker line between the two parts."""
        if block.continues:
            self.unblank()
            self.text_lines(block.glyphs, inline=True, bold_prefix=block.bold_prefix)
        else:
            self.to_page(block.page)
            self.blank()
            self.text_lines(block.glyphs, bold_prefix=block.bold_prefix)
        self.blank()

    def box(self, blocks):
        """One box: '> **Box**', then its paragraphs separated by '>' lines. Page markers inside the box
        are bare lines without blank lines around them: directly between two text lines when the
        paragraph continues (continuation.py), after the '>' separator when a new paragraph starts."""
        self.to_page(blocks[0].page)
        self.blank()
        self.out.append(BOX_LINE)
        self.out.append(">")
        for k, b in enumerate(blocks):
            if k and not b.continues:
                self.out.append(">")
            self.text_lines(b.glyphs, prefix="> ", inline=k > 0)
        self.blank()

    def figure(self, fig):
        self.to_page(fig.page)
        self.blank()
        self.out.append(f"![{figure_alt(fig)}]({fig.file})")
        self.out.append("")
        self.out.append(DESCRIPTION_PREFIX + PENDING)
        self.blank()

    def table(self, record, figures_by_id):
        """A table in the section of its first page. A table continued over pages carries the marker of
        each later page inside it, on its own line before the first row that begins on that page
        (mdparse.markers_in_table); markers of later pages on which no row begins follow the table. The
        figures inside its cells (shown in the cell as <img>) follow it with their descriptions."""
        pages = record["pages"]
        self.to_page(pages[0])
        self.blank()
        lines = record["html"].split("\n")
        before = {}
        for page, k in markers_in_table(record["grid"], self.page):
            before.setdefault(k, []).append(f"<!-- page {page} -->")
            self.page = page
        rows = [m for k, line in enumerate(lines[1:-1]) for m in before.get(k, []) + [line]]
        self.out.append("\n".join(lines[:1] + rows + lines[-1:]))
        self.blank()
        self.to_page(pages[-1])
        for row in record["grid"]:
            for cell in row:
                for fid in cell["figures"]:
                    self.figure(figures_by_id[fid])

    def finish(self):
        self.to_page(self.page_count)
        while self.out and self.out[-1] == "":
            self.out.pop()
        return "\n".join(self.out) + "\n"


def write(blocks, page_count, figures_by_id):
    w = Writer(page_count)
    i = 0
    while i < len(blocks):
        b = blocks[i]
        if b.kind in ("para", "item") and b.boxed:
            j = i
            while j < len(blocks) and blocks[j].kind in ("para", "item") and blocks[j].boxed:
                j += 1
            w.box(blocks[i:j])
            i = j
            continue
        if b.kind == "heading":
            w.heading(b)
        elif b.kind in ("para", "item", "toc"):
            w.paragraph(b)
        elif b.kind == "figure":
            w.figure(b.figure)
        elif b.kind == "table":
            w.table(b.record, figures_by_id)
        i += 1
    return w.finish()
