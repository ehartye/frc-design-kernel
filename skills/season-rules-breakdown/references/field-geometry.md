# A season's field geometry

How to give a season its field geometry: the three files in `seasons/NAME/field/` that place every structure, zone,
opening and numbered target of the season in the `game_model` field frame. The format is not repeated here: it is
`DESIGN.md` section 12.6d (the map and the extraction's record) and `game_model/DESIGN.md`, "Field geometry"
(`authored.json`, the checks and the answers). Ask `python -m game_model explain GeometryItem` (and `FieldGeometry`,
`Landmark`, `NominalDifference`) for any field.

Do this after the season's rows are written (Pass 10 done): the items are keyed by the season's own `Thing` and `Zone`
ids, and the checks read its `Location` and `Dimension` rows.

| Step | What | Done when |
|---|---|---|
| 1 | Find, download and hash the official field CAD and drawings; read the drawings | both SHA-256s recorded; the drawings are a `Document` |
| 2 | List the CAD's parts | you know each structure's assembly names and where each copy stands |
| 3 | Derive the transform; choose the asymmetric reference | a numbered target's CAD place agrees with the drawings' table |
| 4 | Write `cad.json` | every structure and moving structure the CAD draws has an item |
| 5 | Run the extraction | `extracted.json` written; a second run gives the same bytes |
| 6 | Write `authored.json` | every structure and zone has an item or a reason |
| 7 | Run the checks | `geometry` passes, from the file and from an installed copy; `season_compatibility` passes |
| 8 | Keep the season clean | `check`, statement check, and `season_compatibility --strict` pass; `answers` equal, but for the DRAWING document |

## 1. The official CAD and drawings

- **Where:** the game publisher's playing-field resources page lists the official field CAD (a STEP file, sometimes
  inside a zip) and the field drawings (a dimension drawings package; sometimes element drawings and acceptance
  checklists too). Use only the official (welded) field's files; a vendor variant is a limit noted in `cad.json`.
  If the official STEP cannot be found or read, stop and ask the owner: never type structures in by hand instead.
- **Download** each file with `curl` to a folder outside every checkout (one folder per season). CAD files and
  drawings are never committed; only the geometry derived from them is.
- **Hash:** `sha256sum FILE.step` on the STEP file as it comes out of the zip. That hash goes in `cad.sha256`; the
  extraction refuses any other file. Hash the drawings PDF the same way.
- **Read the drawings themselves**, sheet by sheet, never a restatement of them: render the sheets to images
  (`pdftopng -r 110`, or any PDF renderer) and read every number you will use off the sheet, with its tolerance
  where one is printed (a dimension in parentheses is a reference dimension and carries none). Read the element
  assembly drawings in the same package too: the controlled-dimension sheets say more controlled dimensions are in
  them, and each controlled dimension's tolerance becomes a comparison (step 7). Note the drawing number, its
  revision and its date from the title block and revision table.
- **Add the drawings to the season** (Pass 1 amended): a `Document` of kind DRAWING (version: the drawing number and
  revision; issued: the revision's date; location: the publisher's URL; sha256), and one `Source` of kind FIGURE per
  sheet you take a number from (key: drawing number and sheet; quote: only the numbers and short labels you use, as
  printed with their tolerances; never the sheet's sentences or notes, since drawings are commonly marked not to be
  reproduced).
  Write a ledger statement per number (`read_from` IMAGE), cite the sheet from the rows whose values it states, and
  regenerate the snapshot. The DRAWING document then appears in the `season` answer: add its entry to `answers.json`
  by hand from the PDF itself (step 8).
- **Identify the edition:** the STEP header's `FILE_DESCRIPTION` and `FILE_SCHEMA` lines name the AP version
  (AP214, AP242), `FILE_NAME` the export time and the exporting program, and the file's `SI_UNIT` line its length
  unit (`grep -o "SI_UNIT([^)]*)" FILE.step`; record what the file says, even where a note elsewhere says
  otherwise: every STEP is read in millimetres anyway). Write the axes you find in step 3, and every known
  difference from later drawing revisions or other field variants, into `cad.limits` (the export usually predates
  them).

## 2. List the parts

The extraction names a part by its own name after the names of the assemblies that hold it, joined by `/`. List them
once, with where each stands, before writing a single pattern:

```
python -m frc_design_kernel field-geometry --cad FIELD.step --list-parts > parts.tsv
```

Two `#` lines (the file name, part count, SHA-256 and the CAD kernel version; the frame and units), a header, then
one tab-separated row per part: the name a map pattern matches (a repeated name gets its occurrence appended,
`[1.12.1]`),
its rough box in the file's own frame in millimetres (`xmin ymin zmin xmax ymax zmax`), and, for a part with no
solid, six empty cells and why. A whole field (several thousand parts) reads in about a quarter of a minute. Then sum
boxes by assembly to see each structure, each copy and what sits under what. Names may hold characters the console
cannot print, so run Python with `-X utf8` (UTF-8 mode). Setting `PYTHONIOENCODING` is not enough if you also run in
isolated mode (`-I`), which ignores `PYTHON*` variables; `-X utf8` works in either mode. Things to notice:

- A top assembly is usually `PART-NUMBER: Name <instance>`, so a pattern is `*Name <2>/...`, not `*/Name <2>/...`.
- Copies of one structure are told apart by their instance numbers or, better, by `within` (where the part's
  middle lies in the field frame). Check which instance is which copy from the boxes, never from the number alone.
- Tape lines are often drawn as thin solids, and pieces as solids too: use them (lines become items; pieces show
  staging places).
- Fasteners and cable ties need no item: leave them unmapped (`unmappedParts` counts them).

## 3. The transform and the asymmetric reference

**The frame.** The `game_model` field frame: origin at the carpet's centre, on the carpet; +x toward the blue end;
+y to the left of +x seen from above; z up; metres. Find, from the part boxes:

1. the origin: the perimeter, carpet and centre line are symmetric about it; the carpet's top face is z = 0;
2. which CAD axis runs the field's length, and which way the blue end lies (an element the manual places at one
   end, or the numbered targets below);
3. which way +y points: an element the manual puts on one long side (a scoring table, a gate, a numbered target);
   +y must be the left of +x seen from above.

Write `transform.axes` (the signed CAD axis along field x, y and z) and `offsetMm`. Signed right-angle axes only;
the map refuses a mirror. If you seem to need one, an axis sign is wrong.

**The asymmetric reference.** Use the drawings' table of numbered target positions (each target's id, x, y, z and
facing), when the season has one; otherwise a landmark the drawings place that a half turn about the centre would
move to where nothing is. Convert every row into the field frame (write the conversion in `authored.json`'s notes,
for example x = (half length − X), y = (half width − Y), heading = rotation + 180°) and keep the converted rows for
`landmarks`. Before writing the map, compare a few targets' CAD boxes with the converted table: they should agree
within a few millimetres. If they do not, the transform is wrong.

## 4. The map (`cad.json`)

One item per copy of each `FIXED_STRUCTURE` and `MOVING_STRUCTURE` Thing the CAD draws, keyed `of`, `alliance`,
`copy`. Add items for markings, FEATURE points (the middle of a bar a height is stated to) and the numbered targets
(poses), which the consumers need even though coverage does not count them.

- **Copies:** the official number where the manual numbers copies (a target's id, a numbered station: as in
  `Location.copy`); otherwise a convention you state once in the notes (for example: copy 1 is the one on the +y
  side), the same for both alliances.
- **Whole or parts:** a part may belong to only one shape. Where a Thing and its parts are both rows, give items to
  the parts the rules and sizes name, and give the whole either an item of its remaining parts or a reason ("the
  union of its parts' items"). Avoid making a part's own Dimension compare against a piece of something else.
- **Pieces:** a concave structure, or an arm over open space, is several pieces. Prefer `pieces` (each listed group
  one piece) to `cutAt` on a big assembly: `cutAt` slices every solid. Keep any clearance open: a bar that crosses
  over a drivable space is its own piece, and anything low at its far end (a mount resting on a wall) another.
- **Poses:** a target's pose is its flat panel's front face. Where the image is on both faces, `facing` only picks
  the front: choose it from the structure (away from the structure it is mounted on, or into the field for a wall
  target), never from the table you will check it against; the position and heading then come from the CAD.
- **Moving structures:** one configuration per setting the season names, named in words (never a row id). The CAD
  usually draws one: name it for what it shows and say why in the item's note. Author every setting the CAD does
  not draw in `authored.json` (step 6) from the drawn part and what the manual says of its motion (the part turned
  about its hinge by the stated angle), cited to that text and the drawings and marked approximate in its note.
- **Notes:** every choice: the source and its hash, the frame and how it was checked, the reference, the copy
  conventions, what was left unmapped and why. Each item may carry a `note`.

A pattern that matches nothing is refused with the closest names; every pattern is checked before anything slow runs.

## 5. Run the extraction

```
python -m frc_design_kernel field-geometry --cad FIELD.step --map seasons/NAME/field/cad.json --out seasons/NAME/field/extracted.json
```

About a minute per hundred parts named, plus half a minute to read the file. Then:

- **Look at every item's extents** (a few lines of Python over `extracted.json`): plan, band and piece count against
  the drawings. A wrong `within` or a missing pattern shows here first.
- **Compare the poses** with the converted table: position and heading of every numbered target.
- **Skipped parts:** every part read as empty is listed under `skipped.parts`. An item whose every part is empty is
  under `skipped.items`: author it in `authored.json` from the drawings. A partly empty item keeps its other parts;
  say in its note what is missing.
- **Determinism:** run it a second time to another file and compare the bytes (`cmp`). They must be identical.

## 6. `authored.json`

What CAD cannot give. Each item cites the `Source` rows that state its numbers (`source.cited`): the drawing
sheets it is measured from (step 1) and the manual text that defines it. A manual section that only points to the
drawings states no number: cite the sheet. Landmarks cite the sheet that tables them. Each note names the sheet and
the dimension used:

- `identity`: the season's year and its manual's sha256 (the MANUAL `Document` row).
- `boundary`: the field's plan outline from the drawings.
- **Zones** as shapes: an outline per convex piece and a band. Measure to the tape edge the zone's `Tape` word
  names (INCLUDED: the line's far edge; EXCLUDED: its near edge); where the season states none, say which edge you
  used. Write a top the season leaves UNBOUNDED or NOT_STATED as `null` (no top), never a stand-in number; where a
  drawing states the top, use it and cite the sheet. A zone formed by structures follows them; read the manual's figure
  for where.
- **A PLANE zone** as an opening: its outline is the plane's extent, `through` the direction a crossing goes; its
  upper corners' heights are `null` when the zone has no top, by the same rule.
- **Openings** (an absence of material): the outline in its plane and the direction pieces pass through.
- **Clearance volumes** (the space under an arm), and **starting zones and lines** not drawn as tape.
- **Setup fixtures** removed before play (a frame that stages pieces and is lifted before the match) are never
  shapes: a shape is an obstacle in play. Give them a reason that says so. The place they stage pieces in is a
  zone: if the season has no row for it, add one (step 8) with the drawn extent, and give it an item.
- **A setting of a moving structure** the CAD does not draw (step 4): a `configurations` entry with that setting's
  name only; it joins the extracted settings of the same item.
- `reasons`: every structure and zone with no item, with why: part of another item's pieces (name it), not drawn
  in the CAD or the drawings, carried by each robot, off the field, or the complement of another zone.
- `landmarks`: the converted reference table; `numbered`: which copy carries which official number.
- `nominal_differences` and `comparisons`: step 7.

## 7. The checks

```
python -m game_model geometry seasons/NAME/snapshot.json            # the checkout's field folder
python -m game_model geometry --season NAME --json                  # from an installed copy of the kernel
python -m frc_design_kernel.trials.season_compatibility seasons/NAME/snapshot.json --strict
```

`--season` reads the installed data package, so run it from a copy installed with `pip install --target`, as the
installed-copy test does. Each problem names its check:

- **keys, coverage:** a wrong id, an alliance on a shared row, or a structure or zone with neither item nor reason.
- **locations, orientation:** an item away from its stated place or landmark. More than a few millimetres off means
  the transform, the copy keys or a `within` is wrong. The check also turns the record half way round and expects
  it to fail; if it does not, the reference cannot tell the ends apart: choose another.
- **sizes:** a stated size the record draws beyond tolerance (25.4 mm unless a `comparisons` entry gives the
  drawings' own). First check the item: does it hold parts that are not the Thing's (a base running under a
  neighbour, an arm resting outside the wall)? Then read the drawings' own value for the same measure (step 1). If
  they draw it on one part, piece or copy, say so in a `comparisons` entry (`items`, `pieces`) and it is compared
  there; put a controlled dimension's tolerance in `tolerance`. Piece numbers count from 0 in `extracted.json`'s
  order (by band, then outline), not the order the map lists the parts: read them from the record. Only where the item
  is right and the drawings give
  no value of their own that agrees, list the difference in `nominal_differences` with the manual's value, the
  drawn value, `drawn_from` (the part, the drawings' value or that they state none, and why it differs) and the
  fixed reason. Never change the `Dimension` row. A structure turned on the field (its WIDTH along x) needs a
  `comparisons` entry with `along`. A Dimension of a part with no item (a target's height, an opening's edge) is
  compared through a `comparisons` entry naming the items it is measured on; the report lists every one skipped. A distance from a line or face needs the
  full measured edge in plan. Use a thin shape along the edge so a point off its centre is measured to that
  edge, and use a point where the drawing starts its dimension at a particular point.
  Where the record cannot measure what the manual measures (from a face no piece stops at, say) and the value would
  pass or fail only by an artefact, skip it: `{"dimension": ..., "skip": "<why, with the value the CAD gives>",
  "cited": [...]}`. Never leave a near-miss or list a different measurement.

Then make a control of your own: a copy with one landmark's alliance swapped, or a size listing removed, must fail.

## 8. Keep the season clean

`check` and the statement check must pass, and `todo --manual` must report every new sheet `Source` ENTERED (the
other counts as before); `answers` must equal the season's `answers.json` with `field.geometry` (and `trace`, `manual`)
left out. `answers.json` is written from the manual and the drawings and never holds geometry: its new entries are
the DRAWING document in `season.documents` (step 1) and the entries of any row added for the geometry (a place the
drawings draw, or a size that tells two unnamed parts apart, which `geometry` asks for when their entries coincide),
each written by hand from the manual and the drawings. A value only a drawing states cites its sheet,
`{"source": "<the sheet's Source id>", "printed": "<as printed>"}`, in place of manual lines. A coordinate the drawings
table (a numbered target's x, y, z)
goes into its `Location` row, citing the sheet. List every amended row in the pull request, as for any season
change.
