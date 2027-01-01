# Seasons

Thirteen real seasons written in the rules model (`game_model`). They are the kernel's season data: what is the same for
every team (the rules, scoring, clock, piece supply, robot limits and field). Each season's snapshot is installed with
the package as the data package `game_model_seasons`, so `python -m game_model seasons` lists them and every command
that reads a season takes `--season YEAR`. Projects hold no rules files. This folder is the only place in the
repository that names a game or a season.

Each season was first written by a tester who had never seen the model, from the season's converted manual alone, by
following [the method](../skills/season-rules-breakdown/SKILL.md). It has since been amended only by sourced rows.

| Folder | What is in it |
|---|---|
| `YEAR/season/season.py` | The season's rows. Some seasons split them into parts that `season.py` runs in order. |
| `YEAR/season/quotes.json` | Every numbered rule's words and page, from `python -m game_model quotes`. |
| `YEAR/season/statements.jsonl` | The statement ledger: each fact of the manual and the rows that carry it. |
| `YEAR/season/README.*` | The tester's notes on the season. |
| `YEAR/snapshot.json` | The season's rows as data, written from `season.py` by `python -m game_model snapshot`. It loads without the manual or the skill's helpers, so it is what the installed package, CI and every consumer read. It records the model format it was written in; a snapshot of another format is refused, with the remedy to regenerate it. |
| `YEAR/answers.json` | The expected answers: the answers document (`python -m game_model answers`) this season must give, written from the manual and not from the rows. Each entry keeps a `manual` key (page and lines) saying where the manual states it. |
| `YEAR/score-cases.json` | Scoring cases written from the manual (some seasons): a match log and the match points the manual's point table and ceilings give it, each citing its page and lines. `tests/game_model/test_seasons.py` scores each against the committed snapshot. |

## The expected answers

Each `answers.json` was written blind: its author read only the season's manual, never its rows. A second reader then
compared it with what the season answers, difference by difference, against the manual. Each difference was settled
in one of three ways: the season was wrong (a sourced amendment), the answers code was wrong (fixed, test first), or
the expected answers were wrong (corrected, citing the manual passage). Where the manual reads two ways, the season's
reading is kept and the choice is recorded for the owner. An expected answer is never changed without a manual
citation.

`tests/game_model/test_seasons.py` checks that the answers from each committed snapshot equal its `answers.json`
(`trace` and `manual` left out, everything else exact), that each snapshot is what its `season.py` writes today
(where the manual is present), and that an installed copy answers a real season from its shipped snapshot.

Citations: every answer row, size and limit in `answers.json` carries `manual`, a list of `{page, lines}` naming the
converted manual's lines (`YEAR/manual/manual.md`) and the page its page markers give where the passage begins. The
clock's single values are cited in `clock.manual`, a map from each value's name (`alliances`, `robots_per_alliance`,
`teams_per_alliance`, `match_end`) to such a list. A value an official drawing prints (a field structure's drawn size)
may cite the drawing instead, on any answer row: `{"source": "<id of a Source in a DRAWING document of the season>",
"printed": "<the value or label as the drawing prints it>"}`; a manual's lines are always cited as `{page, lines}`. A
nested reference to another entry (a `part_of`, a target, a
member, a penalty, a period, a phase in `in_phases`, a condition) carries no `manual`: it is cited where its own entry
is. `tests/game_model/test_citations.py` checks each of these and, where the manual is present, that the lines exist
on that page.

## Regenerate a snapshot

After any change to a season's rows, or to the model, regenerate the snapshot in the same pull request (the manual
must be present, see below):

```
export PYTHONPATH=skills/season-rules-breakdown/references PYTHONIOENCODING=utf-8
python -m game_model snapshot seasons/YEAR/season/season.py --out seasons/YEAR/snapshot.json
```

A change to what a season's answers should be (a row amended, or the answers code changed) changes `answers.json` in
the same pull request, with the manual citation for each changed answer.

## Changing a season

A season changes only by a kernel pull request that lists every amended row with its manual source. `check`,
`todo --manual` and the statement check stay clean, the snapshot is regenerated, and `answers.json` still matches.

## Check a season

A season reads its converted manual when it loads. The manuals are not in this repository. Convert the season's
official game manual with the skill's first step into `YEAR/manual/` (git ignores that folder), then:

```
# Each season imports the skill's statement helpers; put them on the path first.
export PYTHONPATH=skills/season-rules-breakdown/references        # PowerShell: $env:PYTHONPATH = "skills/season-rules-breakdown/references"
python -m game_model check seasons/YEAR/season/season.py
python -m game_model todo seasons/YEAR/season/season.py --manual seasons/YEAR/manual/manual.md
python skills/season-rules-breakdown/references/check_statements.py seasons/YEAR/season/statements.jsonl seasons/YEAR/season/season.py --manual seasons/YEAR/manual/manual.md
```

Each season is `check`-clean, with no numbered rule left not entered and no statement ROW_DIFFERS.

## The source manuals

Each season was written from the official game manual whose PDF has this SHA-256. A season's `Document` row names
the manual as its tester read it. Convert that same file: another edition (a later team update) may move pages or
change a rule, and `todo` then reports what differs.

| Season | Pages | SHA-256 of the PDF | Version as printed (running headers) |
|---|---|---|---|
| 2014 | 111 | `b7b8fcf4df25b416d643ec7ab1b08ebcb3ec71a53c8b88256338435f28bdb088` | not printed (per-section Revision History tables; latest 4/08/2014 in Section 5.7) |
| 2015 | 65 | `fb0f1666040aba8353339674f240f81f1fbbe2ca1f565ea08aaf5a403eec9786` | not printed |
| 2016 | 114 | `1e32a87d7094908eea56a3bcd966feb2a1f9fd752d94b4dbc2a13dd8ec132ec9` | Section 1 V1, Section 2 V12, Section 3 V12, Section 4 V17, Section 5 V13, Section 6 V4 |
| 2017 | 135 | `80042839c16f60b405a4b686fb8d4823c79f8558c4565337cac729dee9ca6105` | not printed (isolated marks: p.21 V12, p.49 V6, p.135 V4) |
| 2018 | 133 | `e1dac45e5d2277f0e88222330458ebb3fdf2579700444218279e4a56235035c7` | V0 to V11, per section |
| 2019 | 133 | `5fbf42414e55df6afe995df61c288813504c5da157a8dee379ee4f13c3442c6e` | Section 10 V14 (other sections print no revision mark) |
| 2020 | 135 | `8f18b8f3fa258326eb9803190c393ecb4b2d50cbd0c6fa3094a9a5405d48ab7e` | V0 to V9, per section |
| 2021 | 123 | `9a76f2cb79eb86fc66b9f516994fe1ceb14487b07556a3e1eecba032a248fb80` | V0 to V2, per section |
| 2022 | 136 | `44edf74d18d561f397eba1eef4a804ef51b6d97eecb0e9113ed1ffe88920ddad` | V0 to V10, per section |
| 2023 | 142 | `b97e41fc77db8f67bd7f3c77c6f859825f58df92b08699a4bd6d192a1997fcc8` | V0 to V12, per section |
| 2024 | 153 | `1b7e1dc3fe1b1bd64d97a482d7e78eb419ec77d611a15226a16b0c7011069b94` | V0 to V13, per section |
| 2025 | 164 | `dc6aa9ddbeba25c679c58bae746bde14dba2af79a61a65d8c5f575ca6cdfd523` | V0 to V13, per section |
| 2026 | 166 | `5c67300fc412a1eed8ca9dc37fb6644aee05795a2befed1f69736643cbf95139` | Version: TU22 |

These are late-season editions. No manual prints an issue date (not on its cover, in its running headers or footers,
nor in a revision table), so each season's `Document.issued` and `Game.evidence_cutoff` are Blank.NOT_STATED and the
SHA-256 identifies the edition; the dates the PDFs' metadata records are not printed on them, so they are not used.
Each `Document.version` copies the revision marks the PDF's running headers print (the converted manual drops running
headers). Each `Document.location` is the address the publisher gives for the manual; the file there is replaced
with each new edition, so it may later serve another edition than the copy with this digest (on 2026-12-01 each
address still served the copy with the recorded digest).

A season loads the converter's text and tables. Figure descriptions are written by an agent after converting (the
skill's describe step); a season loads and checks the same without them. This was tried on one season with a fresh
conversion.

## Field geometry and FIRST's materials

`YEAR/field/` holds a season's field geometry: where each structure, zone, opening and numbered target stands, in
the `game_model` field frame. It is derived from FIRST's official field CAD and Field Dimension Drawings, and from the
game manual. Those files are not in this repository: download them from FIRST at the addresses below. The derived
geometry is a simplified reading of them (convex pieces, measured places), not a copy, and where it differs FIRST's
own files govern. Each season's `field/cad.json` records the CAD file it was read from (URL, file name, SHA-256) and
its known limits; `field/authored.json` names the drawing revision and sheet of every value it takes from the
drawings, and the season's `Document` rows record the drawings' URL, revision and SHA-256.

| Season | FIRST's source files |
|---|---|
| 2014 | [Game manual](https://firstfrc.blob.core.windows.net/frcarchive/2014/2014-game-manual.pdf) · [Arena Layout and Marking, FE-00037 Rev B](https://web.archive.org/web/20140910152420id_/http://www.usfirst.org/sites/default/files/uploadedFiles/Robotics_Programs/FRC/Game_and_Season__Info/2014/fe-00037_RevB.pdf) · [Game-specific drawings](https://firstfrc.blob.core.windows.net/frcarchive/2014/2014-game-specific-field-drawings.pdf) · [Field CAD STEP archive](https://damassets.autodesk.net/content/dam/autodesk/www/industries/education/docs/FIRST-2014-Field-STEP.zip) |
| 2015 | [Game manual](https://firstfrc.blob.core.windows.net/frcarchive/2015/2015-game-manual.pdf) · [Field Assembly, FE-00038 Rev 1](https://firstfrc.blob.core.windows.net/frcarchive/2015/2015-layout-markings.pdf) · [Game-specific drawings](https://firstfrc.blob.core.windows.net/frcarchive/2015/2015-recycle-rush-game-specific-drawings.pdf) · [Field CAD STEP archive](https://damassets.autodesk.net/content/dam/autodesk/www/industries/education/docs/FRC_FieldModel_2015_STEP.zip) |
| 2016 | [Game manual](https://firstfrc.blob.core.windows.net/frc2016manuals/GameManual/FRC-2016-game-manual.pdf) · [Field Assembly, FE-00039 rev A](https://firstfrc.blob.core.windows.net/frc2016manuals/2016FieldAssembly.pdf) · [Basic Field Drawings](https://firstfrc.blob.core.windows.net/frc2016manuals/2016BasicFieldDrawings.pdf) · [Field Components](https://firstfrc.blob.core.windows.net/frc2016manuals/2016FieldComponents) · [Field CAD (Onshape Public AP214 mirror)](https://cad.onshape.com/documents/088aedee3fd54b37a7bc89df/w/269713943b1ff05b5f4f1393/e/80eb1f928e0f0f358d5a1b81) |
| 2017 | [Game manual](https://firstfrc.blob.core.windows.net/frc2017/Manual/2017FRCGameSeasonManual.pdf) · [Field Assembly, FE-00040 rev A](https://firstfrc.blob.core.windows.net/frc2017/Drawings/2017FieldAssembly.pdf) · [Basic Field Drawings](https://firstfrc.blob.core.windows.net/frc2017/Drawings/2017BasicFieldDrawings.pdf) · [Field Components](https://firstfrc.blob.core.windows.net/frc2017/Drawings/2017FieldComponents.pdf) · [Field CAD (Onshape Public AP214 mirror)](https://cad.onshape.com/documents/9d4eb9a725a73b248440ad91/w/d609ba49aeaf5b6a7e5b7f85/e/81e3cafca3836cd484952c60) |
| 2018 | [Game manual](https://firstfrc.blob.core.windows.net/frc2018/Manual/2018FRCGameSeasonManual.pdf) · [Layout and Marking, FE-00041 rev 1](https://firstfrc.blob.core.windows.net/frc2018/Drawings/LayoutandMarkingDiagram.pdf) · [Season-specific drawings](http://firstfrc.blob.core.windows.net/frc2018/Drawings/FieldDrawings-FIRSTPOWERUPspecific.pdf) · [Evergreen drawings](https://firstfrc.blob.core.windows.net/frc2018/Drawings/FieldDrawings-evergreen.pdf) · [Field CAD (SolidWorks archive)](https://firstfrc.blob.core.windows.net/frc2018/Drawings/2018FIRSTPOWERUP-SolidWorksModels.zip) |
| 2019 | [Game manual](https://firstfrc.blob.core.windows.net/frc2019/Manual/2019FRCGameSeasonManual.pdf) · [Layout and Marking, FE-00042 rev A](https://firstfrc.blob.core.windows.net/frc2019/DrawingPackages/LayoutandMarkingDiagram.pdf) · [Season-specific drawings](https://firstfrc.blob.core.windows.net/frc2019/DrawingPackages/FieldDrawings-DESTINATIONDEEPSPACEspecific.pdf) · [Evergreen drawings](https://firstfrc.blob.core.windows.net/frc2019/DrawingPackages/FieldDrawings-evergreen.pdf) · [Field CAD (SolidWorks archive)](https://firstfrc.blob.core.windows.net/frc2019/DrawingPackages/2019DESTINATIONDEEPSPACE-SolidWorksModels.zip) |
| 2020 | [Game manual](https://firstfrc.blob.core.windows.net/frc2020/Manual/2020FRCGameSeasonManual.pdf) · [Layout and Marking, FE-2020 rev C](https://firstfrc.blob.core.windows.net/frc2020/PlayingField/LayoutandMarkingDiagram.pdf) · [Season-specific drawings](https://firstfrc.blob.core.windows.net/frc2020/PlayingField/2020FieldDrawing-SeasonSpecific.pdf) · [Evergreen drawings](https://firstfrc.blob.core.windows.net/frc2020/PlayingField/2020FieldDrawings-Evergreen.pdf) · [Field CAD (Onshape FE-2021 rev D equivalent)](https://cad.onshape.com/documents/64c9a36aa14dd9954d373667/w/923414dccbd21a86b90509b3/e/ab8019f2342c82f78d7c8004) |
| 2021 | [Game manual](https://firstfrc.blob.core.windows.net/frc2021/Manual/2021FRCGameManual.pdf) · [Layout and Marking, FE-2021 rev D](https://firstfrc.blob.core.windows.net/frc2021/PlayingField/2021LayoutMarkingDiagram.pdf) · [Season-specific drawings](https://firstfrc.blob.core.windows.net/frc2021/PlayingField/2021FieldDrawings-SeasonSpecific.pdf) · [Field CAD (Onshape)](https://cad.onshape.com/documents/64c9a36aa14dd9954d373667/w/923414dccbd21a86b90509b3/e/ab8019f2342c82f78d7c8004) |
| 2022 | [Game manual](https://firstfrc.blob.core.windows.net/frc2022/Manual/2022FRCGameManual.pdf) · [Layout and Marking](https://firstfrc.blob.core.windows.net/frc2022/FieldAssets/2022LayoutMarkingDiagram.pdf) · [Game-specific drawings](https://firstfrc.blob.core.windows.net/frc2022/FieldAssets/2022FieldDrawings-RAPIDREACTSpecific.pdf) · [Field CAD STEP archive](https://firstfrc.blob.core.windows.net/frc2022/FieldAssets/RAPIDREACT2022Field-STEP.zip) |
| 2023 | [Game manual](https://firstfrc.blob.core.windows.net/frc2023/Manual/2023FRCGameManual.pdf) · [Field drawings, including FE-2023 rev A](https://firstfrc.blob.core.windows.net/frc2023/FieldAssets/2023FieldDrawings.zip) · [Field CAD STEP archive](https://firstfrc.blob.core.windows.net/frc2023/FieldAssets/CHARGEDUP2023Field-STEP.zip) |
| 2024 | [Game manual](https://firstfrc.blob.core.windows.net/frc2024/Manual/2024GameManual.pdf) · [Layout and Marking, FE-2024 rev A](https://firstfrc.blob.core.windows.net/frc2024/FieldAssets/2024LayoutMarkingDiagram.pdf) · [Field CAD STEP archive](https://firstfrc.blob.core.windows.net/frc2024/FieldAssets/CRESCENDO2024Field-STEP.zip) |
| 2025 | [Game manual](https://firstfrc.blob.core.windows.net/frc2025/Manual/2025GameManual.pdf) · [Field drawings, including FE-2025 rev C](https://firstfrc.blob.core.windows.net/frc2025/FieldAssets/2025FieldDrawings.pdf) · [Field CAD STEP archive](https://firstfrc.blob.core.windows.net/frc2025/FieldAssets/2025Field-STEP.zip) |
| 2026 | Game manual: <https://firstfrc.blob.core.windows.net/frc2026/Manual/2026GameManual.pdf> · Field Dimension Drawings, FE-2026 rev B: <https://firstfrc.blob.core.windows.net/frc2026/FieldAssets/2026-field-dimension-dwgs.pdf> · Field CAD (STEP, welded field): <https://firstfrc.blob.core.windows.net/frc2026/FieldAssets/FE-2026-rev-rebuilt-playing-field.step> |

The game manuals, field designs, drawings and CAD are FIRST's copyrighted material. FIRST's required disclaimer:

> © 2025 For Inspiration and Recognition of Science and Technology (FIRST). Used by special permission. All rights
> reserved. FIRST is not overseeing, involved with, or responsible for this activity, product, or service.
