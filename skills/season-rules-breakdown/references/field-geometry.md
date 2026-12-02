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
| 1 | Find, download and hash the official field CAD; find the drawings | the file's SHA-256 is recorded and checked |
| 2 | List the CAD's parts | you know each structure's assembly names and where each copy stands |
| 3 | Derive the transform; choose the asymmetric reference | a numbered target's CAD place agrees with the drawings' table |
| 4 | Write `cad.json` | every structure and moving structure the CAD draws has an item |
| 5 | Run the extraction | `extracted.json` written; a second run gives the same bytes |
| 6 | Write `authored.json` | every structure and zone has an item or a reason |
| 7 | Run the checks | `geometry` passes, from the file and from an installed copy |
| 8 | Keep the season clean | `check`, `todo --manual`, the statement check and `answers` unchanged |

## 1. The official CAD and drawings

- **Where:** the game publisher's playing-field resources page lists the official field CAD (a STEP file, sometimes
  inside a zip) and the field drawings (a dimension drawings package; sometimes element drawings and acceptance
  checklists too). Use only the official (welded) field's files; a vendor variant is a limit noted in `cad.json`.
  If the official STEP cannot be found or read, stop and ask the owner: never type structures in by hand instead.
- **Download** each file with `curl` to a folder outside every checkout (one folder per season). CAD files and
  drawings are never committed; only the geometry derived from them is.
- **Hash:** `sha256sum FILE.step` on the STEP file as it comes out of the zip. That hash goes in `cad.sha256`; the
  extraction refuses any other file. Compare it with any hash already recorded for the season (the wiki's source
  notes) and say so.
- **Identify the edition:** the STEP header's `FILE_DESCRIPTION` and `FILE_SCHEMA` lines name the AP version
  (AP214, AP242), `FILE_NAME` the export time and the exporting program, and the file's `SI_UNIT` line its length
  unit (`grep -o "SI_UNIT([^)]*)" FILE.step`; record what the file says, even where a note elsewhere says
  otherwise: every STEP is read in millimetres anyway). Write the axes you find in step 3, and every known
  difference from later drawing revisions or other field variants, into `cad.limits` (the export usually predates
  them).

## 2. List the parts

The extraction names a part by its own name after the names of the assemblies that hold it, joined by `/`. List them
once, with where each stands, before writing a single pattern:

```python
import json
from frc_design_kernel.measure.field_geometry import read_parts
from frc_design_kernel.kernel import footprint

parts = read_parts("FIELD.step", (1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0))   # the file's own frame, millimetres
rows = [{"name": n, "box": footprint.rough_box(p.solids())} for n, p in parts.items() if p.held]
json.dump(rows, open("parts.json", "w", encoding="utf-8"), indent=0)
```

A whole field (several thousand parts) reads in about half a minute. Then sum boxes by assembly to see each
structure, each copy and what sits under what. Run scripts that read these files with `-X utf8`, not `-I`: names
may hold characters the console cannot print. Things to notice:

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
  usually draws one: name it for what it shows and say why in the item's note; a setting the CAD does not draw is
  authored, if a drawing gives it, or noted as missing.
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

What CAD cannot give, each item citing the season's `Source` rows (`source.cited`), and each number's drawing sheet
in its `note` or the file's `notes`:

- `identity`: the season's year and its manual's sha256 (the MANUAL `Document` row).
- `boundary`: the field's plan outline from the drawings.
- **Zones** as shapes: an outline per convex piece and a band. Measure to the tape edge the zone's `Tape` word
  names (INCLUDED: the line's far edge; EXCLUDED: its near edge); where the season states none, say which edge you
  used. A zone the season calls infinitely tall needs a number for its top: use one convention for every such zone
  and state it in the notes. A zone formed by structures follows them; read the manual's figure for where.
- **A PLANE zone** as an opening: its outline is the plane's extent, `through` the direction a crossing goes.
- **Openings** (an absence of material): the outline in its plane and the direction pieces pass through.
- **Clearance volumes** (the space under an arm), **starting zones and lines** not drawn as tape, and **staging
  places** that are not structures (a setup frame lifted before play: say so in its note).
- `reasons`: every structure and zone with no item, with why: part of another item's pieces (name it), not drawn
  in the CAD or the drawings, carried by each robot, off the field, or the complement of another zone.
- `landmarks`: the converted reference table; `numbered`: which copy carries which official number.
- `nominal_differences` and `comparisons`: step 7.

## 7. The checks

```
python -m game_model geometry seasons/NAME/snapshot.json            # the checkout's field folder
python -m game_model geometry --season NAME --json                  # from an installed copy of the kernel
```

`--season` reads the installed data package, so run it from a copy installed with `pip install --target`, as the
installed-copy test does. Each problem names its check:

- **keys, coverage:** a wrong id, an alliance on a shared row, or a structure or zone with neither item nor reason.
- **locations, orientation:** an item away from its stated place or landmark. More than a few millimetres off means
  the transform, the copy keys or a `within` is wrong. The check also turns the record half way round and expects
  it to fail; if it does not, the reference cannot tell the ends apart: choose another.
- **sizes:** a stated size the record draws beyond tolerance (25.4 mm unless a `comparisons` entry gives the
  drawings' own). First check the item: does it hold parts that are not the Thing's (a base running under a
  neighbour, an arm resting outside the wall)? If the item is right, the drawings and CAD win: list the difference in
  `nominal_differences` with the manual's value, the drawn value, `drawn_from` (the part and why it differs) and
  the fixed reason. Never change the `Dimension` row. A structure turned on the field (its WIDTH along x) needs a
  `comparisons` entry with `along`.

Then make a control of your own: a copy with one landmark's alliance swapped, or a size listing removed, must fail.

## 8. Keep the season clean

`check`, `todo --manual` and the statement check must report the same counts as before; `answers` must equal the
season's `answers.json` with `field.geometry` (and `trace`, `manual`) left out. `answers.json` is written from the
manual and never holds geometry. If a stated coordinate needed a `Location` amendment, regenerate the snapshot and
list the amended row in the pull request, as for any season change.
