# Converting a game manual PDF for agents

Agents read the converted `manual.md` and its figures, never the PDF. The format is specified in
`manual-format.md`. Requirements: Python 3.14 with exactly pdfplumber 0.11.11, pdfminer.six 20260107,
pypdfium2 5.15.2 and pillow 13.0.0 (the scripts check this and print the install command).

## Procedure

1. **Convert.** `python skills/season-rules-breakdown/scripts/manual_convert.py MANUAL.pdf OUT_DIR`
   Done when it exits 0 and prints `audit: every mechanical check passed.` It writes `manual.md`,
   `figures/`, `conversion.json`, `audit/tables.md` and `audit/tables/`. If it fails there is no
   `manual.md`; see "Failures" below. Converting again into the same OUT_DIR keeps the agents' work:
   every description in `figures.json` whose image is unchanged is embedded again, and every table
   verification whose HTML is unchanged stays in `audit/tables.md`; a changed or new figure or table is
   pending again (steps 3-5 for those only).
2. **Fix nothing by hand in manual.md.** Do not edit text, tables or markers. Done when the only
   changes after step 1 come from `--embed` (step 4) and the `verified:` fields (step 5).
3. **Describe every figure.** `python skills/season-rules-breakdown/scripts/manual_convert.py --describe OUT_DIR` lists the figures
   without a description and writes an entry for each into `OUT_DIR/figures.json`:
   `"p35-1": {"image_sha256": "...", "description": ""}`. The sha256 binds the description to the PNG
   as it is now: leave it as written. Open each PNG and write, in plain words, what it shows, every
   label and number on it, and what it is for (which rule, dimension or field element it illustrates).
   For an equation, write the formula out in words and symbols, including every fraction, bracket and
   variable. Put the text in `"description"`. If the entry has a `"previous_description"` (written for
   an earlier image, or without a binding), it is only a draft: check every word of it against the
   image now shown before reusing any of it. Done when every listed entry has a description; a
   description needs at least two sentences, or must name every label of the figure.
4. **Embed.** `python skills/season-rules-breakdown/scripts/manual_convert.py --embed OUT_DIR` writes into `manual.md` every
   description that is bound to the current image. Done when it exits 0 (it lists any figure still
   without a valid description, and why).
5. **Verify every table.** Open `OUT_DIR/audit/tables.md`. For each line, open the image(s) listed after
   `images:` and compare them with the HTML on the same line cell by cell: text, empty cells, row and
   column spans, header cells, struck-out text. `<sup>`/`<sub>` stand for text printed raised/lowered
   and smaller (`mm<sup>2</sup>` is a printed mm²). A line break inside a printed cell after a hyphen or
   dash follows the PDF's own text (`4410-4420`, `field –light` are as printed): do not mark a missing
   space there. `<br>` stands where the cell prints separate entries on separate lines (one item or
   part number per line, `Allowed` over `(two per bracket)`); a line that only wraps is one space. A wrap written
   as `<br>`, or two printed entries run together, is a difference; but where conversion.json's
   `cell_breaks` lists the line end as `undecided`, the PDF cannot tell, and a space there is not a
   difference. Header cells (`<th>`) are the cells printed as headers (bold label, header fill, header
   rows); see manual-format.md. Page marker lines between rows are not part of the table (the HTML on
   the checklist line leaves them out). Write `verified: yes` at the end of the line, or
   `verified: no <what differs>`. Do not change anything else on the line. Done when no `verified:` field
   is blank. A `no` means the converter is wrong for that table: report it with the note; never patch
   the table in manual.md.
6. **Audit.** `python skills/season-rules-breakdown/scripts/manual_audit.py OUT_DIR MANUAL.pdf`. Done when it exits 0 and prints
   `audit passed: manual.md is ready for use.` Repeat steps 3-5 for anything it lists as pending.
7. **Use manual.md.** Only after step 6 passes. Cite rules and tables by page from the page markers; in a
   table that runs over pages, a row's page is the last marker above it (markers stand between rows).

## Failures and what to do

Never fall back to reading the PDF or to another extraction; every failure is either an agent step still
open or a converter problem to report with the message.

| Message (conversion or audit) | Meaning | What to do |
|---|---|---|
| `preflight failed: ... need exactly ...` | A library is missing or at another version. | Run the install command printed with it, then rerun. |
| `the PDF has no tag tree` | The PDF was not exported with document structure tags. | Get the tagged PDF FIRST publishes (Word export with tags). |
| `page N: unplaced characters: ...` | Printed text belongs to no paragraph, table, figure or header/footer. | Report it with the page and text; the converter needs a rule for this layout. |
| `page N: glyph ...: the font maps this glyph to U+FFFD` / `has no Unicode mapping` / `private-use glyph` | A character cannot be identified exactly. | Report it; a new font mapping must be added to `glyphs.py`. |
| `table on pages A-B: ...` (cannot be placed, fits in more than one way, columns overlap, crossed by a drawn rule, glyph outside the cell's box, glyph inside the table area but not part of any cell) | The table's grid cannot be resolved exactly. | Report the page and message; do not reconstruct the table yourself. |
| `page numbers: ...` | A printed footer number differs from the PDF page without a consistent offset. | Check the PDF is complete (no missing or extra pages); report otherwise. |
| `glyphs: page N: X printed characters not accounted for ...; Y characters in the output that the page does not print` | manual.md or conversion.json lost or added characters on that page (for example after a hand edit). | Undo hand edits by converting again (step 1, then redo steps 3-5); if it persists, report it. |
| `pages: page markers are not exactly 1..N` | Markers were removed, repeated or reordered. | Convert again; never edit markers. |
| `format: line N: <sup> not closed` / `tags nested, unopened or empty` | A `<sup>`/`<sub>` tag in manual.md was broken (a hand edit). | Convert again; never edit manual.md. |
| `tables: tN ...: covered 0 times` / `not bounded by the table's column edges` / `lies in 0 cells` / `holds characters ...` | conversion.json or manual.md no longer describes the table that is printed. | Convert again; report if it persists. |
| `tables: tN: a table continues on page P but was not joined` | Two parts of one table were written as two tables. | Report it (converter problem). |
| `tables: tN: page markers inside the table are ...` / `tN row R: begins on page P but is written in the section of page Q` / `format: line N: a page marker inside a table must stand on its own line between two rows` | A page marker inside a table was moved or removed (a hand edit). | Convert again; never edit markers. |
| `tables: tN (pages ...): verified field is blank` (pending) | Step 5 not done for that table. | Do step 5. |
| `tables: tN: marked as not matching its image: ...` | An agent found a difference. | Report the table and note; the table must not be used until the converter is fixed. |
| `figures: pX-n ...: description is still PENDING` (pending) | Steps 3-4 not done for that figure. | Do steps 3 and 4. |
| `figures: pX-n ...: description is PENDING; figures.json describes an earlier image` (pending) | The figure was rendered differently after it was described. | Step 3 (`--describe` moves the old text to `previous_description`), look at the new image, then step 4. |
| `figures: pX-n ...: the description was written for a different image` | manual.md carries a description whose `image_sha256` in figures.json is not this PNG's. | Step 3 for that figure (look at the image again), then step 4. |
| `figures: pX-n ...: the description in manual.md is not bound to its image in figures.json` | The description was put into manual.md without a figures.json entry bound to the image (a hand edit, or an old string-only figures.json). | Step 3, look at the image, write the description into the entry, step 4. |
| `figures: pX-n ...: the description in manual.md differs from figures.json` | manual.md was edited by hand. | Write the description into figures.json and run step 4; never edit manual.md. |
| `figures: pX-n: ... is not the image the conversion rendered` | A PNG in `figures/` was replaced or modified after conversion. | Convert again (step 1); descriptions of unchanged images are kept. |
| `figures.json ...: entry ... must be {"image_sha256": ..., "description": ...}` / `is not valid JSON` (conversion or audit) | figures.json was written by hand in another shape. | Fix the entry to the shape `--describe` writes (or delete the file and redo step 3); conversion refuses to run while it is invalid, so no description is silently lost. |
| `figures: ...: placeholder` / `needs at least two sentences, or must name every label` | The description is not a real description. | Rewrite it after looking at the image, then `--embed`. |
| `figures: figures/X.png is not a figure of this conversion` | An image in `figures/` belongs to no figure (left from another conversion or copied in). | Convert again (it removes such files); never describe it. |
| `figures: ... missing or empty` / `referenced N times` | A figure file or its reference is gone or duplicated. | Convert again; redo steps 3-5 for what is pending. |
| `source: ... sha256 differs` | The audit was given a different PDF than the one converted. | Use the same PDF file. |
