"""The expected answers cite the manual: each answer row of a season's answers.json, each size and each limit says
where the manual states it (`manual`: a list of {page, lines}, or of {source, printed} for a value an official drawing
prints), and so does each clock value (`clock.manual`, a map from the value's name to such a list); a nested reference
to another entry carries no `manual` (it is cited where its own entry is). Where the converted manual is present, each cited line exists in it and lies on the cited page by
its page markers. The comparison drops `manual`, so only this checks the citations themselves."""

import json
import re
import unittest
from pathlib import Path

from game_model.vocab import Blank
from tests.game_model.helpers import example

ROOT = Path(__file__).resolve().parents[2]
SEASONS = ROOT / "seasons"
FAMILIES = ("season", "clock", "limits", "scoring", "supply", "field")
PAGE_MARK = re.compile(r"<!-- page (\d+) -->")
CLOCK_VALUES = ("alliances", "robots_per_alliance", "teams_per_alliance", "match_end")
"""The clock's single values, cited in `clock.manual` (each the name of its value)."""


def _entries(path: str, value: object):
    """(path, entry) for each entry of a list, or of each list one level inside a dict (the field's size)."""
    if isinstance(value, list):
        yield from ((f"{path}[{i}]", e) for i, e in enumerate(value))
    elif isinstance(value, dict):
        for k, v in value.items():
            if isinstance(v, list):
                yield from ((f"{path}.{k}[{i}]", e) for i, e in enumerate(v))


def _sizes(path: str, x: object):
    """(path, size) for every entry of a `sizes` list inside an answer row, at any depth."""
    if isinstance(x, dict):
        for k, v in x.items():
            if k == "sizes" and isinstance(v, list):
                yield from ((f"{path}.sizes[{i}]", s) for i, s in enumerate(v))
            if k not in ("trace", "manual"):
                yield from _sizes(f"{path}.{k}", v)
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from _sizes(f"{path}[{i}]", v)


def wrapper(path: str, entry: object) -> bool:
    """An envelope entry: the needed fact (`what`) that wraps its limits, or says the manual states none
    (`not_stated`). Its limits are cited one by one; the wrapper itself is not an answer the manual states."""
    return path.startswith("limits.envelope[") and isinstance(entry, dict) and "what" in entry and (
        "limits" in entry or "not_stated" in entry)


def cited_rows(doc: dict):
    """(path, entry) for every answer row that must cite the manual: each entry of a family's lists (envelope
    wrappers exempt), each size inside one, and each limit inside an envelope entry."""
    for family in FAMILIES:
        for key, value in doc.get(family, {}).items():
            if key == "manual":  # a family's map of citations (clock.manual) cites; it is not an answer row
                continue
            for path, entry in _entries(f"{family}.{key}", value):
                if wrapper(path, entry):
                    yield from ((f"{path}.limits[{i}]", lim) for i, lim in enumerate(entry.get("limits", [])))
                else:
                    yield path, entry
                yield from _sizes(path, entry)


def line_numbers(lines: object) -> list[int] | None:
    """The cited line numbers ('771', '1293-1295' or a list of numbers), or None for words."""
    if isinstance(lines, list) and lines and all(isinstance(n, int) for n in lines):
        return lines
    if isinstance(lines, int):
        return [lines]
    if isinstance(lines, str) and re.fullmatch(r"\d+", lines):
        return [int(lines)]
    if isinstance(lines, str) and re.fullmatch(r"\d+-\d+", lines):
        a, b = (int(n) for n in lines.split("-"))
        return list(range(a, b + 1)) if a <= b else None
    return None


def page_numbers(page: object) -> set[int] | None:
    """The cited page (a number) or pages ('39-40'), or None when it is neither."""
    if isinstance(page, int) and not isinstance(page, bool):
        return {page}
    if isinstance(page, str) and re.fullmatch(r"\d+-\d+", page):
        a, b = (int(n) for n in page.split("-"))
        return set(range(a, b + 1)) if a <= b else None
    return None


def drawings(season) -> set[str]:
    """The ids of a season's Sources in a DRAWING document: what a drawing citation may name."""
    from game_model.base import Source
    from game_model.vocab_docs import DocKind
    return {s.id for s in season.of_type(Source) if s.document.kind is DocKind.DRAWING}


def drawn(c: object, sources: set[str]) -> bool:
    """A usable drawing citation: {source, printed}, the id of a Source in a DRAWING document of the season and the
    value or label the drawing prints, as printed."""
    return (isinstance(c, dict) and set(c) == {"source", "printed"} and c["source"] in sources
            and isinstance(c["printed"], str) and bool(c["printed"].strip()))


def uncited(doc: dict, sources: set[str] = frozenset()) -> list[str]:
    """The answer rows with no usable citation: no `manual`, an empty one, or an entry that is neither {page, lines}
    with a page and numbered lines nor a drawing citation ({source, printed}, `drawn`) naming one of `sources`. A
    season document may cite page 1 in words (the PDF's cover and headers)."""
    found = []
    for path, entry in cited_rows(doc):
        cites = entry.get("manual") if isinstance(entry, dict) else None
        if not isinstance(cites, list) or not cites:
            found.append(path)
            continue
        for c in cites:
            cover = path.startswith("season.documents[") and isinstance(c, dict) and c.get("page") == 1
            if drawn(c, sources):
                continue
            if not isinstance(c, dict) or set(c) != {"page", "lines"} or page_numbers(c["page"]) is None or (
                    line_numbers(c["lines"]) is None and not cover):
                found.append(f"{path}: {c!r}")
    return found


def _cites(c: object, sources: set[str] = frozenset()) -> bool:
    """A usable citation: {page, lines} with a page and numbered lines, or a drawing citation (`drawn`)."""
    return drawn(c, sources) or (isinstance(c, dict) and set(c) == {"page", "lines"}
                                 and page_numbers(c["page"]) is not None and line_numbers(c["lines"]) is not None)


def clock_uncited(doc: dict, sources: set[str] = frozenset()) -> list[str]:
    """The clock values `clock.manual` does not cite with a non-empty list of usable citations."""
    cites = doc.get("clock", {}).get("manual")
    if not isinstance(cites, dict):
        return ["clock.manual"]
    return [f"clock.manual.{k}" for k in CLOCK_VALUES
            if not isinstance(cites.get(k), list) or not cites[k] or not all(_cites(c, sources) for c in cites[k])]


def _holders(x: object, path: str):
    """The path of every dict in the document that holds a `manual` key (`trace` skipped)."""
    if isinstance(x, dict):
        if "manual" in x:
            yield path
        for k, v in x.items():
            if k not in ("trace", "manual"):
                yield from _holders(v, f"{path}.{k}" if path else k)
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from _holders(v, f"{path}[{i}]")


def stray_citations(doc: dict) -> list[str]:
    """Paths of `manual` keys on anything but an answer row (`cited_rows`) or the clock's map: a nested reference
    (part_of, targets, members, penalties, periods, in_phases, played_by, conditions) carries none."""
    allowed = {path for path, _ in cited_rows(doc)} | {"clock"}
    return [p for p in _holders(doc, "") if p not in allowed]


def every_citation(x: object, path: str = ""):
    """(path, citation) for every entry of every `manual` list in the document, at any depth, and of each list in
    the clock's `manual` map."""
    if isinstance(x, dict):
        for k, v in x.items():
            if k == "manual" and isinstance(v, list):
                yield from ((path, c) for c in v)
            elif k == "manual" and isinstance(v, dict):
                for name, cites in v.items():
                    yield from ((f"{path}.manual.{name}", c) for c in (cites if isinstance(cites, list) else ()))
            elif k != "trace":
                yield from every_citation(v, f"{path}.{k}")
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from every_citation(v, f"{path}[{i}]")


def pages_by_line(manual: str) -> list[int | None]:
    """The page of each line of a converted manual (index = line number, from 1), by its page markers."""
    pages, page = [None], None
    for line in manual.splitlines():
        mark = PAGE_MARK.fullmatch(line.strip())
        page = int(mark.group(1)) if mark else page
        pages.append(page)
    return pages


def misplaced(doc: dict, manual: str) -> list[str]:
    """Citations whose numbered lines are not in the manual, or whose page is not the page the cited text begins
    on (a passage may run onto the next page)."""
    pages, found = pages_by_line(manual), []
    for path, c in every_citation(doc):
        if not isinstance(c, dict):
            continue
        lines, cited = line_numbers(c.get("lines")), page_numbers(c.get("page"))
        if lines is None or cited is None:
            continue
        if any(n < 1 or n >= len(pages) for n in lines):
            found.append(f"{path}: {c!r} is past the manual's {len(pages) - 1} lines")
        elif pages[lines[0]] not in cited:
            found.append(f"{path}: {c!r} begins on page {pages[lines[0]]}")
    return found


def season_folders() -> list[Path]:
    return sorted(p.parents[1] for p in SEASONS.glob("*/season/season.py"))


def expected(folder: Path) -> dict:
    return json.loads((folder / "answers.json").read_text(encoding="utf-8"))


def season_drawings(folder: Path) -> set[str]:
    """The drawing Sources of a season's committed snapshot."""
    from game_model.snapshots import read_snapshot
    return drawings(read_snapshot(folder / "snapshot.json"))


INVENTED_MANUAL = "<!-- page 1 -->\nA crate is a cube.\n<!-- page 2 -->\nA bin holds 3 crates.\n"
"""An invented two-page manual: line 2 is on page 1, line 4 on page 2."""


def invented(**rows) -> dict:
    """An invented answers document: a cited document, a cited phase and whatever rows are given."""
    doc = {"season": {"documents": [{"kind": "MANUAL", "manual": [{"page": 1, "lines": "the cover"}]}]},
           "clock": {"phases": [{"kind": "PHASE", "manual": [{"page": 1, "lines": "2"}]}]},
           "limits": {}, "scoring": {}, "supply": {}, "field": {}}
    for key, value in rows.items():
        family, name = key.split("__")
        doc[family][name] = value
    return doc


class EveryAnswerCitesTheManual(unittest.TestCase):
    def test_every_answer_row_cites_the_manual(self):
        """Catches an expected answer that says nothing of where the manual states it (a row, a size or a limit
        with no `manual`, an empty one, or one with no page or numbered lines), which no reviewer can check
        against the manual. Control: an invented document with one uncited row, one uncited size and one
        uncited limit reports exactly those three, and the cited rows and the envelope wrapper are not reported."""
        checked = []
        for folder in season_folders():
            with self.subTest(season=folder.name):
                self.assertEqual(uncited(expected(folder), season_drawings(folder)), [])
                checked.append(folder.name)
        self.assertTrue(checked)
        cited = {"page": 2, "lines": "4"}
        doc = invented(field__things=[{"term": "bin", "manual": [cited], "sizes": [{"measure": "WIDTH"}]},
                                      {"term": "rack"}],
                       limits__envelope=[{"what": "width", "limits": [{"measure": "WIDTH", "manual": [cited]},
                                                                       {"measure": "WIDTH"}]}])
        self.assertEqual(uncited(doc), ["limits.envelope[0].limits[1]", "field.things[0].sizes[0]",
                                        "field.things[1]"])  # control

    def test_a_value_a_drawing_prints_cites_the_drawing(self):
        """Catches a value the official drawings print (a structure's drawn size) that can cite only the manual: a
        citation {source, printed} naming a Source of a DRAWING document, with the printed value, is accepted on
        any answer row. Controls: an unknown source id, a manual Source in the drawing form, an empty printed text
        and an extra key are each reported."""
        from game_model.base import Document, Source
        from game_model.vocab_docs import Coverage, DocKind, SourceKind
        from game_model import Season
        sheet = Document(id="doc.sheets", label="field drawings", kind=DocKind.DRAWING, version="A",
                         issued=Blank.NOT_STATED)
        drawing = Source(id="src.sheet-3", label="sheet 3", key="sheet 3", kind=SourceKind.FIGURE, document=sheet,
                         page=3, quote="73.00 +1.00 -1.00", coverage=Coverage.COVERED)
        sources = drawings(Season([*example(), drawing]))
        self.assertEqual(sources, {"src.sheet-3"})
        good = {"source": "src.sheet-3", "printed": "73.00 +1.00 -1.00"}
        self.assertEqual(uncited(invented(field__things=[{"term": "bump", "manual": [good]}]), sources), [])
        for bad in ({"source": "src.nothing", "printed": "73.00"}, {"source": "src.x102", "printed": "73.00"},
                    {"source": "src.sheet-3", "printed": " "}, {**good, "page": 3}):
            with self.subTest(citation=bad):
                doc = invented(field__things=[{"term": "bump", "manual": [bad]}])
                self.assertEqual(len(uncited(doc, sources)), 1)  # control
        self.assertIn("src.x102", {s.id for s in example().of_type(Source)})  # a manual Source of the season

    def test_only_a_season_document_cites_page_one_in_words(self):
        """Catches a citation in words standing in for lines anywhere but the season's own document, whose
        cover and running headers have no line to cite. Control: the same words on a phase are reported."""
        self.assertEqual(uncited(invented()), [])
        words = invented(clock__phases=[{"kind": "PHASE", "manual": [{"page": 1, "lines": "the cover"}]}])
        self.assertEqual(len(uncited(words)), 1)  # control


class CitationsSitOnlyOnAnswers(unittest.TestCase):
    def test_manual_only_on_answer_entries(self):
        """Catches a citation copied onto a nested reference (a `part_of`, a target, a member, a penalty, a period,
        a phase in `in_phases`, a condition): the reference is cited where its own entry is, so a copy there
        cites a passage that does not state it (round 2's G1). Control: on an invented document, `manual` on a
        part_of reference, a penalty and a period is reported exactly there, and `manual` on an entry, a size,
        an envelope limit and the clock's map is not."""
        for folder in season_folders():
            with self.subTest(season=folder.name):
                self.assertEqual(stray_citations(expected(folder)), [])
        cited = [{"page": 2, "lines": "4"}]
        ok = invented(field__things=[{"term": "bin", "manual": cited, "part_of": [{"term": "field"}],
                                      "sizes": [{"measure": "WIDTH", "manual": cited}]}],
                      limits__envelope=[{"what": "width", "limits": [{"measure": "WIDTH", "manual": cited}]}])
        ok["clock"]["manual"] = {"alliances": cited}
        self.assertEqual(stray_citations(ok), [])
        bad = invented(field__things=[{"term": "bin", "manual": cited,
                                       "part_of": [{"term": "field", "manual": cited}]}],
                       limits__mass=[{"measure": "MASS", "manual": cited,
                                      "penalties": [{"term": "FOUL", "manual": cited}],
                                      "when": [{"kind": "PHASE", "manual": cited}]}])
        self.assertEqual(stray_citations(bad), ["limits.mass[0].penalties[0]", "limits.mass[0].when[0]",
                                                "field.things[0].part_of[0]"])  # control

    def test_clock_values_are_cited(self):
        """Catches a clock value (alliances, robots and teams per alliance, the match's end) with no citation, the
        only answers no reviewer could check against the manual (round 2's G7): `clock.manual` maps each to a list
        of {page, lines}. Control: an invented clock citing three of the four, and one citing a page in words,
        are each reported; one citing all four is not."""
        for folder in season_folders():
            with self.subTest(season=folder.name):
                self.assertEqual(clock_uncited(expected(folder), season_drawings(folder)), [])
        cite = [{"page": 2, "lines": "4"}]
        full = invented()
        full["clock"]["manual"] = {k: cite for k in CLOCK_VALUES}
        self.assertEqual(clock_uncited(full), [])
        short = invented()
        short["clock"]["manual"] = {k: cite for k in CLOCK_VALUES[:3]}
        self.assertEqual(clock_uncited(short), ["clock.manual.match_end"])  # control: one left out
        words = invented()
        words["clock"]["manual"] = {**{k: cite for k in CLOCK_VALUES},
                                    "alliances": [{"page": 2, "lines": "the cover"}]}
        self.assertEqual(len(clock_uncited(words)), 1)  # control: no numbered lines
        self.assertEqual(clock_uncited(invented()), ["clock.manual"])  # control: no map at all


class CitationsMatchTheManual(unittest.TestCase):
    def test_cited_lines_are_in_the_manual_on_the_cited_page(self):
        """Catches a citation to a line the manual does not have, or to the wrong page (a reviewer would read the
        wrong passage). Skipped for a season whose converted manual is absent (CI). Control: on an invented
        manual, a line past its end and a line cited on the wrong page are each reported, and a passage that
        begins on its page and runs onto the next is not."""
        for folder in season_folders():
            manual = folder / "manual" / "manual.md"
            if manual.is_file():
                with self.subTest(season=folder.name):
                    self.assertEqual(misplaced(expected(folder), manual.read_text(encoding="utf-8")), [])
        good = invented(supply__pieces=[{"term": "crate", "manual": [{"page": 1, "lines": "2-4"}]}])
        self.assertEqual(misplaced(good, INVENTED_MANUAL), [])
        past = invented(supply__pieces=[{"term": "crate", "manual": [{"page": 2, "lines": "9"}]}])
        self.assertEqual(len(misplaced(past, INVENTED_MANUAL)), 1)  # control: past the end
        wrong = invented(supply__pieces=[{"term": "crate", "manual": [{"page": 1, "lines": [4]}]}])
        self.assertEqual(len(misplaced(wrong, INVENTED_MANUAL)), 1)  # control: wrong page
        clock = invented()
        clock["clock"]["manual"] = {"alliances": [{"page": 1, "lines": "4"}]}
        self.assertEqual(len(misplaced(clock, INVENTED_MANUAL)), 1)  # control: the clock's map is read too


if __name__ == "__main__":
    unittest.main()
