# Converted manual format

`python skills/season-rules-breakdown/scripts/manual_convert.py MANUAL.pdf OUT_DIR` turns a FIRST Robotics Competition game manual
(a tagged PDF exported from Microsoft Word) into the files below. The same PDF always gives byte-identical
files. This document is the exact specification; the audit (`manual_audit.py`) reads the files back by it.

## Files

| File | Contents |
|---|---|
| `OUT_DIR/manual.md` | The manual as Markdown with HTML tables (this specification). The only file agents read. |
| `OUT_DIR/figures/p<page>-<n>.png` | One image per figure, rendered at 200 dpi, cropped to the figure plus 2 pt. `n` counts figures on the page from the top. Conversion removes any other `p*-*.png` there (and any other `t*-p*.png` in `audit/tables/`), so the folders hold exactly this conversion's images. |
| `OUT_DIR/conversion.json` | Provenance and the record the audit checks against (see below). |
| `OUT_DIR/figures.json` | Figure id to `{"image_sha256", "description"}`: each description bound to the sha256 of the PNG it describes (`--describe` writes the entries, the agent who looked at the image writes the description). Kept across conversions. |
| `OUT_DIR/audit/tables.md` | Table verification checklist (one line per table). |
| `OUT_DIR/audit/tables/t<n>-p<page>.png` | Each table region rendered at 200 dpi, one image per page the table covers. |
| `OUT_DIR/audit/report.json` | Result of the last audit run (also stored in `conversion.json` under `audit`). |

## manual.md

Blocks are separated by one blank line. The kinds of line:

### Page markers

`<!-- page N -->` on a line of its own, before the content of PDF page N (N counts from 1). Every page has
exactly one marker, in order, including pages without content. Everything up to the next marker is the
content of page N, with two exceptions:

- A paragraph that continues on the next page has the marker on its own line between its two parts,
  without blank lines around it (in a box the text lines keep their `> ` prefix; the marker line has
  none). To read the paragraph, drop the marker line and join the two parts with one space, or with
  nothing when the first part ends in a hyphen (the word goes on, as at any line end). Whether the text
  continues is decided from the PDF by the rules in "Paragraph boundaries" below; a marker line with a
  blank line (or, in a box, a `>` line) before it is between two paragraphs.
- A table that continues over a page break is written once, in the section of its first page (that
  page's marker comes before its caption). The marker of each later page stands inside the table, on its
  own line between `</tr>` and `<tr>`, directly before the first row that begins on that page, so every
  row is in the section of the page it begins on. A row that a page break split and the conversion joined
  (see Tables) begins on its first page. A later page on which no row begins (a tall row runs over it)
  has its marker directly before the next page's marker, inside the table, or after `</table>` when no
  later row begins. Its pages are listed in `conversion.json`.

```
Table 9-9 Sample allotments

<table>
<tr><th>Item</th><th>Limit</th></tr>
<tr><td>Widget A</td><td>2</td></tr>
<!-- page 58 -->
<tr><td>Widget B</td><td>4</td></tr>
</table>
```

The printed footer number of every page is compared with N; see `pages` in conversion.json.

### Headings

`#` to `######` and a space, then the heading as printed. The level is the number of parts of the section
number the heading starts with (`6` -> `#`, `6.5` -> `##`, `10.6.6` -> `###`); a heading without a section
number takes the level of its tag (H1 -> `#`, H2 -> `##`, ...). A heading is text tagged as a heading in
the PDF (structure element or marked content).

### Paragraphs and list items

Body text in reading order, one paragraph per line (lines of the PDF joined). Lines are joined exactly as
printed: Word prints the space at the end of a wrapped line, and a line ending in a hyphen continues the
same word (`in-person`, `kt-4600_red`), so nothing is inserted and no hyphen is removed. Only a soft
hyphen (U+00AD) at the end of a line is dropped (a soft break). Whitespace runs become one space.

Characters are written exactly as printed (Unicode as the PDF maps it): fractions (`40⅜ in.`), units,
symbols (`≤ Ω °`), typographic quotes and dashes, capitals as printed. Two documented corrections apply
to Word's font maps (references in `scripts/manualpdf/glyphs.py`): Wingdings/Symbol private-use glyphs are
written as the character they print (`▪`); a Cambria Math glyph mapped to the same code point twice is one
character. Bullets are written as printed (`•`). A glyph without a character stops the conversion; U+FFFD never appears
in manual.md.

List items are paragraphs that keep their printed marker (`• `, `▪ `, `o `, `A. `, `1. `); nesting is not
indented. Table-of-contents entries are paragraphs as printed, leader dots included.

Inline markup, and nothing else:

- `**bold**` for text in a bold font (not used inside headings). A numbered rule keeps its key and headline
  as printed, e.g. `**R101 \*Approved actuators.** The only actuators and ...` (each rule key with its page and
  headline is also listed in `conversion.json` under `rules`).
- `~~struck out~~` for text crossed by a strike-through line. Struck-out words are never live text: always
  read them as deleted. Text added in a revision colour stays plain text.
- `<sup>...</sup>` for text printed raised and smaller, `<sub>...</sub>` for text printed lowered and
  smaller, in body text, headings and table cells alike; the characters stay as printed
  (`mm<sup>2</sup>`, `Round 2<sup>1</sup>`, `FIRST<sup>®</sup>`, `GAMENAME<sup>SM</sup>`,
  `<sup>1</sup>/<sub>16</sub> in.`). The rule, per printed line (consecutive glyphs of the paragraph or
  cell that do not move back left and overlap vertically): S is the largest font size on the line, B the
  median baseline of its glyphs larger than 0.8 S. A glyph of at most 0.8 S whose baseline is at least
  0.2 S above B is raised; at least 0.05 S below B, lowered. A space is judged the same way and joins a
  raised or lowered neighbour. Smaller text on the baseline and full-size raised text stay level; so
  does text the PDF prints full size on the baseline even where another edition shows it raised
  (`GAMENAMETM`). A printed `<` is always escaped, so a bare `<sup>`/`<sub>` is always this markup; the
  tags are never nested or empty (the audit checks).
- Backslash escapes only where text would otherwise be markup: `\` `*` `` ` `` `[` `]` `<` always, `_` at a
  word edge, `~` next to another `~`, `&` that would start an entity, and `#` or `>` at the start of a
  paragraph. A single printed `~` (`(~13 mm)`) is written as is.

Math set inline in a line of text (Cambria Math, as in `𝑥̅ = arithmetic mean ...`) is text, written as
the PDF maps it. An overline accent that Word drew as a rule instead of a character (some exports draw
x̄ as 𝑥 plus a bar; later ones write U+0305) is read as U+0305 after its letter, so both read `𝑥̅`. The
rule (scripts/manualpdf/source.py, used by the conversion and the audit alike): a filled rule at most
1 pt high, in the same marked content as one math-font glyph, spanning that glyph's width (left ends
within 0.5 pt, right ends within 1 pt), above the glyph's x-height and below one size over its baseline,
with no glyph overlapping it sideways whose baseline lies on it or up to 0.4 of the size above it (a
fraction bar has its numerator there). Display equations are figures (see Figures).

### Paragraph boundaries

Paragraphs come from the PDF's tag tree, but Word's tags and the printed page disagree in known ways: a
paragraph that crosses a page is tagged as two paragraphs; the first paragraph of the next page (or the
next list item) is sometimes tagged inside the element before; the rest of a paragraph is sometimes left
in a separate element. The tag tree's grouping stands unless the layout gives evidence. For text A that
ends where text B begins (on the next line, of the same page or the next page):

Evidence **against** one paragraph (any one): A is in a box and B is not, or the reverse; B's first
character has another font size than A's last; B starts with a list marker; B's first line does not start
at the left edge of the paragraph's continuation lines (A's lines after its first, or, when A has one
line, B's second line); B's first word, after the space printed at the end of A's last line, would have
fitted on that line (at or below the right end of the widest line of A and B).

Evidence **for** one paragraph (all, and nothing against): A's last line is full (its end, plus the space
printed after it, plus B's first word, reaches the paragraph's wrap bound: the smallest such sum over the
paragraph's own wrapped lines, since Word wraps only when the next word does not fit); A's last line ends
with the space Word prints at a wrap, or with a hyphen and no space; A does not end with sentence
punctuation (`. : ; ! ?`, before closing brackets or quotes); on the same page, B's first line follows
A's last at the paragraph's own line pitch (no paragraph spacing).

When there is evidence neither way (one line on each side; a sentence that ends on a full last line,
which looks exactly like a paragraph that goes on) the PDF cannot decide and the tag tree's grouping
stands. Applied:

| Where | Tag tree | Written as |
|---|---|---|
| page break | two elements | one paragraph (marker line between the parts) only on evidence for; otherwise two |
| page break | one element | two paragraphs only on evidence against; otherwise one (marker line between the parts) |
| same page | one element | two paragraphs where a line starts with the list marker kind of the element's first line, at that line's left edge (a second list item tagged inside the first) |
| same page | two elements | one paragraph when B starts on the printed line where A ends (B's first character begins where A's last character, its space included, ends, on the same baseline), or on the next line on evidence for |

Every decision at a page break, and every split or join on a page, is listed in conversion.json under
`paragraph_breaks` with its evidence and reason.

### Boxes

The manual's shaded commentary boxes (blue boxes beside rules) are blockquotes whose first line is
`> **Box**`, followed by a `>` line and the box's paragraphs, each line prefixed `> ` and paragraphs
separated by a `>` line. A page marker inside a box is a bare line: directly between two text lines when
a paragraph continues, after the `>` separator when a new paragraph starts on the new page:

```
> **Box**
>
> The intent of this rule is to keep teams
<!-- page 41 -->
> from ... (one paragraph, continued on page 41)
>
> Another paragraph.
>
<!-- page 42 -->
> A new paragraph that starts on page 42.
```

Anything not inside such a blockquote is not box text. A paragraph is a box paragraph when a shading
rectangle runs under its first line across the full width of its text (a highlight covers only some words).

### Tables

The caption paragraph (`Table 3-2 ...`) comes on its own line before the table. The table is HTML:

```
<table>
<tr><th rowspan="2">Award</th><th colspan="2">Points</th></tr>
<tr><th>AUTO</th><th>TELEOP</th></tr>
<tr><th>BEACON</th><td>2</td></tr>
...
</table>
```

- `<th>` for cells printed as header cells, `<td>` for the others (see "Header cells"); `rowspan`/`colspan`
  for merged cells.
- One `<tr>` per line (page marker lines may stand between rows, see Page markers); cell text is
  HTML-escaped (`&amp; &lt; &gt;`); the cell's separate printed entries are separated by `<br>` and a
  line that only wraps reads as one space (see "Breaks inside a cell"); struck-out text in a cell is
  `<del>...</del>`, raised and lowered text `<sup>...</sup>` and `<sub>...</sub>` (as in body text); an
  empty cell is `<td></td>`.
- A figure inside a cell (an equation, a picture) is `<img src="figures/p<page>-<n>.png" alt="...">` in the
  cell; the figure's `![...]` line and description follow the table.
- A table continued over a page break is one table: header rows repeated at the top of the next page are
  dropped (listed in conversion.json), a row that Word split at the break is joined back into one row, and
  a framed last row that Word tagged outside the table (alone at the top of the next page, inside the
  table's border frame) is taken in.

#### Header cells

Header cells are decided from what the PDF prints, never from Word's TH/TD tags (Word tags plain first
columns and plain full-width rows TH, and leaves printed sub-header rows TD):

- A cell is **printed as a header** when its text begins with a bold word (every character before its
  first space is in a bold font: `AUTO`, `Round`, `**BONUS** - every robot ...`, `**PHASE 1** (2:10 -
  1:45)`), or when its background is the table's **header fill**: the one fill colour (not white) that
  every cell of the first row has, when the first row is printed reversed out on it: its text is printed
  in white, or the fill is dark (relative luminance below 0.4; some exports give reversed-out text a dark
  ink colour that renders white) (`10-minute pause` on the header colour). A light banding fill under dark
  text is not a header fill. A
  cell's background is the smallest filled rectangle of at least 3 pt each way under the centre of its
  box.
- The **header band** is the top rows of the table in which every cell with text is printed as a header,
  and at least the rows the table repeats at the top of a continued page. Every cell of the band is
  `<th>`, empty cells included.
- Below the band a cell is `<th>` when it is printed as a header (a bold row label, a full-width break
  row on the header fill) and `<td>` otherwise: regular-weight names, values and notes are data cells
  even where Word tagged them TH. A layout table (below) has no header cells.

`th` in conversion.json's grid records the decision.

#### Breaks inside a cell

A cell that prints several entries on separate lines (one item per line, several part numbers, `Allowed`
over `(two per bracket)`) keeps them apart with `<br>`: `<td>Widget A<br>Widget B</td>`. A line that
ends only because the cell is narrow (the text goes on) is joined by one space, as in body text. `<br>`
stands between:

- two paragraphs of the cell (its P, LI or other block elements, or a figure set as a paragraph of its
  own), unless the second continues the first: it starts on the printed line where the first ends, or it
  starts on the next page (a row split by a page break and joined) and the rules of "Paragraph
  boundaries" find evidence for one paragraph;
- two printed lines of one paragraph that a typed line break separates: the first line ends with a
  printed space, and the next line's first word, with the spaces printed between the two lines, would
  have fitted on it: its right end lies at or left of the right end of the widest line printed in the same
  column (the cells with the same left and right edges, on that page), or, for a centred paragraph (its
  lines on that page, leading spaces included, share one centre within 0.75 pt and do not all start at
  one x), the line's width with the word is at most the width of the column's widest line. Word moves a
  word to the next line only when it does not fit, and the cells of a column share their width and
  margins, so text printed further right in the column proves the room.

Every other line end inside a paragraph is a wrap and reads as one space (nothing after a hyphen, and
nothing where the line ends without a printed space, as printed). A line that starts with a dash or a bracketed
letter is no evidence: wrapped text can start that way. The PDF proves a wrap when the line with the word would
be wider than the cell, or, for two lines that start at one x, would end beyond the cell's right edge.
A line end proven neither way (the word would have ended beyond the column's widest line but inside the
cell, for example a short header line over a two-column span) cannot be decided from the PDF: it stays
joined by a space and is listed as `undecided`. conversion.json lists every `<br>`, every pair of
paragraphs read as one, and every undecided line end in the table's `cell_breaks`.

Text printed in side-by-side columns (a borderless layout table or Word text columns, such as a list of
names in three columns) is written as a table with one row and one cell per column, the column's
paragraphs separated by `<br>` as in any cell. It is recognised by the page drawing one column top to bottom and then
jumping back up and to the right for the next; its column edges are open edges midway between the
columns, and conversion.json marks it `"layout": true`.

How table grids are resolved (all from the PDF; the audit re-checks the result):

1. Rows and cells come from the PDF's tag tree (Table/TR/TH/TD). A vertically merged cell is written by
   Word as an empty cell without content in each row below its first (or, in other exports, not at all).
2. Column boundaries are the drawn vertical edges inside the table (border rules, cell-shading edges, the
   ends of border segments between rows). Where two neighbouring cells of a row have nothing drawn between
   their text, the boundary is open and lies midway in the gap ("open edge"; listed as `open` in
   conversion.json).
3. Each row's cells take consecutive columns, each wide enough for its text; a drawn vertical rule crossing
   a row is always a cell edge; a column a row does not fill continues the merged cell above it (only if
   no drawn horizontal rule separates them, when the export does not write continuations). Of the placings
   that satisfy this, the one whose text sits best in its cells is taken; two equally good, different
   placings stop the conversion.
4. Row boundaries are the drawn horizontal edges between rows, or the middle of the gap between them.

### Figures

```
![Figure 5-24 DRIVER STATION dimensions](figures/p35-1.png)

> **Image description:** PENDING
```

The alt text is the figure's caption (the `Figure ...` paragraph just before or after it), or
`Figure on page N`. The image is the figure's region: its pictures and drawings together with the labels
printed on it. The description is the agent's description (one line) from `figures.json`, embedded by
conversion and by `--embed` only while it is bound to the PNG's current sha256; otherwise `PENDING`.
A figure is:

- a Figure element of the tag tree (its images and drawings, on one page);
- a picture that is part of the document but not in a Figure element;
- a display equation (Cambria Math text such as stacked fractions), rendered like FIRST's own text edition
  renders equations. Math glyphs that are untagged, or whose element holds nothing but math glyphs on
  the page, are grouped by touching ink; a group is an equation figure unless it is inline math: every
  glyph decodes to a character, all sit on one baseline (within 0.1 of their size), and a body glyph
  (not math, not a space, not owned by a figure) on that baseline begins or ends within one size of the
  group. Inline math stays text (`𝑥̅ = arithmetic mean ...`).

Text printed inside a figure is a label of that figure, not body text; labels are listed per figure in
conversion.json. Decorative pictures (logos and page decoration marked as artifacts) are not figures; they
are listed under `removed`.

### Removed

Running headers and footers (artifact text in the top 12 % or bottom 10 % of the page) are not in
manual.md; their lines are listed per page in conversion.json.

## conversion.json

- `source`: file name, sha256, page count. `converter`: version and exact library versions.
- `pages`: for every page, `header_lines`, `footer_lines` (removed), `printed_number` / `printed_value` (the
  page number printed in the footer), `number_check`. `page_numbering`: explained differences (a run of
  pages numbered with a constant offset). A printed number that differs from the PDF page without such an
  explanation stops the conversion.
- `tables`: per table `id` (`t1`...), `caption`, `pages`, `rows`, `cols`, `column_edges` (x and
  `drawn`/`open`), `regions` (box per page), `grid` (per cell: `text` as in the HTML, `th`, `row`, `col`,
  `rowspan`, `colspan`, `boxes` per page, `glyphs` per page (the printed characters), `figures`),
  `repeated_header_rows` (dropped repeats with their characters and boxes), `split_rows_joined`,
  `tag_tables_joined` (how many Table elements formed it), `cell_breaks` (per decision of "Breaks inside a
  cell": `row`, `col` (from 0, as in `grid`), `page`, `kind` (`paragraph` and `line` are written as
  `<br>`; `one paragraph` and `undecided` as a space), `br`, `reason`, and the text `before` and `after`).
  The page each row begins on (the first page of any of its cells' `pages`) places the page markers
  inside the table.
- `figures`: `id`, `file`, `page`, `kind` (`image`, `drawing`, `equation`), `bbox`, `caption`, `labels`
  (printed lines), `label_glyphs`, `alt_text_in_pdf` (Word's alt text, often machine-made; not a
  description), `png_sha256` (the rendered PNG; descriptions are bound to it in figures.json).
- `paragraph_breaks`: per decision (see "Paragraph boundaries") `page` (where B starts), `where`
  (`page break`, `same page`, `same line`, `next line`), `one_element`, `joined`, `evidence` (`for`,
  `against`, `undecided`), `reason`, and the 40 characters `before` and `after` the boundary.
- `removed`: decorative images. `rules`: rule keys with headline and page. `struck_out`: struck-out text per
  page. `structure_repairs`: every place where the PDF's tag tree was repaired (an element nested under
  content on another page; an element reachable only through the ParentTree; a line of marked content that
  no element referenced). `audit`: the last audit result.
