# Seasons

Five real seasons written in the rules model (`game_model`). They show that the model fits real games. Nothing in the
library reads this folder, and it is the only place in the repository that names a game or a season.

Each season was written by a tester who had never seen the model, from the season's converted manual alone, by
following [the method](../skills/season-rules-breakdown/SKILL.md). All five were described cleanly in the same round.
Each is kept as its tester wrote it.

| Folder | What is in it |
|---|---|
| `YEAR/season/season.py` | The season's rows. Some seasons split them into parts that `season.py` runs in order. |
| `YEAR/season/quotes.json` | Every numbered rule's words and page, from `python -m game_model quotes`. |
| `YEAR/season/statements.jsonl` | The statement ledger: each fact of the manual and the rows that carry it. |
| `YEAR/season/README.*` | The tester's notes on the season. |

## Check a season

A season reads its converted manual when it loads. The manuals are not in this repository. Convert the season's
official game manual with the skill's first step into `YEAR/manual/` (git ignores that folder), then:

```
# Each season imports the skill's statement helpers; put them on the path first.
export PYTHONPATH=skills/season-rules-breakdown/references        # PowerShell: $env:PYTHONPATH = "skills/season-rules-breakdown/references"
python -m game_model check seasons/YEAR/season/season.py
python -m game_model todo seasons/YEAR/season/season.py --manual seasons/YEAR/manual/manual.md
```

Each season was `check`-clean, with no numbered rule left not entered, when it was added.
A season changes only by a kernel pull request that lists every amended row with its manual source; `check`,
`todo --manual` and the statement check stay clean.

## The source manuals

Each season was written from the official game manual whose PDF has this SHA-256. A season's `Document` row names
the manual as its tester read it. Convert that same file: another edition (a later team update) may move pages or
change a rule, and `todo` then reports what differs.

| Season | Pages | SHA-256 of the PDF | PDF creation date (its metadata) |
|---|---|---|---|
| 2022 | 136 | `44edf74d18d561f397eba1eef4a804ef51b6d97eecb0e9113ed1ffe88920ddad` | 2022-04-12 |
| 2023 | 142 | `b97e41fc77db8f67bd7f3c77c6f859825f58df92b08699a4bd6d192a1997fcc8` | 2023-04-11 |
| 2024 | 153 | `1b7e1dc3fe1b1bd64d97a482d7e78eb419ec77d611a15226a16b0c7011069b94` | 2024-04-09 |
| 2025 | 164 | `dc6aa9ddbeba25c679c58bae746bde14dba2af79a61a65d8c5f575ca6cdfd523` | 2025-04-08 |
| 2026 | 166 | `5c67300fc412a1eed8ca9dc37fb6644aee05795a2befed1f69736643cbf95139` | 2026-05-07 |

These are late-season editions. No manual prints an issue date, so each season's `Document.issued` and
`Game.evidence_cutoff` are the creation date its PDF's metadata records. Each `Document.location` is the address the
publisher gives for the manual; the file there is replaced with each new edition, so it may now serve a later edition
than the copy with this digest.

A season loads the converter's text and tables. Figure descriptions are written by an agent after converting (the
skill's describe step); a season loads and checks the same without them. This was tried on one season with a fresh
conversion.
