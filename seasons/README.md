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
