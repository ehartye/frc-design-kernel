"""Every type, field and word has a meaning the tool prints, with its unit."""

import json
import re
import typing
import unittest
from dataclasses import fields
from pathlib import Path

from game_model import QUANTITY_TYPES, ROW_TYPES, VALUE_TYPES, WORD_TYPES
from game_model.cli import run
from game_model.comply import Claim
from game_model.geometry_types import GEOMETRY_TYPES
from game_model.explain import (all_meanings, changed_meanings, explain_field, explain_type, field_docs, meaning,
                                unit_of)
from game_model.quantities import Quantity
from game_model.score import AllianceLog, Happened, MatchLog, PenaltyGiven
from game_model.timeline import Step, Timeline
from game_model.typecheck import hints

DOCUMENTED = (*ROW_TYPES, *VALUE_TYPES, Happened, PenaltyGiven, AllianceLog, MatchLog, Claim,
              Timeline, Step, *GEOMETRY_TYPES)


def has_quantity(t) -> bool:
    args = typing.get_args(t)
    if args:
        return any(has_quantity(a) for a in args)
    return isinstance(t, type) and issubclass(t, Quantity)


class SelfDocumenting(unittest.TestCase):
    def test_every_type_has_a_meaning(self):
        """Catches a regression where every type has a meaning no longer holds."""
        for t in (*DOCUMENTED, *WORD_TYPES, *QUANTITY_TYPES):
            self.assertGreater(len(meaning(t)), 10, t.__name__)

    def test_every_field_has_a_meaning_and_unit(self):
        """Catches a regression where every field has a meaning and unit no longer holds."""
        for t in DOCUMENTED:
            for name, tname, unit, doc in field_docs(t):
                self.assertGreater(len(doc), 10, f"{t.__name__}.{name} has no meaning")
                self.assertTrue(unit, f"{t.__name__}.{name} has no unit text")
                if has_quantity(hints(t)[name]):
                    self.assertNotEqual(unit, "no unit", f"{t.__name__}.{name} holds a quantity but prints no unit")

    def test_control_missing_doc_is_caught(self):
        """Control: catches a check that fails to detect missing doc is caught."""
        from dataclasses import dataclass, field

        @dataclass
        class Undocumented:
            x: int = field(default=0)
        self.assertEqual(field_docs(Undocumented)[0][3], "")

    def test_every_word_has_a_meaning(self):
        """Catches a regression where every word has a meaning no longer holds."""
        for w in WORD_TYPES:
            for m in w:
                self.assertIsInstance(m.value, str, f"{w.__name__}.{m.name}")
                self.assertGreater(len(m.value), 8, f"{w.__name__}.{m.name}")

    def test_every_quantity_has_a_base_unit(self):
        """Catches a regression where every quantity has a base unit no longer holds."""
        for q in QUANTITY_TYPES:
            self.assertIn(q.base, q.units)
            self.assertEqual(q.units[q.base], 1)
            self.assertIn(q.base, unit_of(q))

    def test_tool_prints_every_type_and_field(self):
        """Catches a regression where tool prints every type and field no longer holds."""
        for t in (*DOCUMENTED[: len(ROW_TYPES) + len(VALUE_TYPES)], *WORD_TYPES, *QUANTITY_TYPES):
            text = explain_type(t.__name__)
            self.assertIn(t.__name__, text)
            self.assertNotIn("No type", text)
        for t in (*ROW_TYPES, *VALUE_TYPES):
            for f in fields(t):
                self.assertIn("unit:", explain_field(t.__name__, f.name))

    def test_geometry_types_are_explained(self):
        """Catches a field-geometry type (what a season's field files hold) that `explain` and `types` do not know,
        or whose meanings are not frozen: each is explained field by field, listed in the index, and has its
        meanings. Control: a name that is no type is not explained."""
        index, frozen = run(["types"]), all_meanings()
        for t in GEOMETRY_TYPES:
            self.assertIn(t.__name__, index)
            self.assertNotIn("No type", explain_type(t.__name__))
            self.assertIn(t.__name__, frozen)
            for f in fields(t):
                self.assertIn(f"{t.__name__}.{f.name}", frozen)
        self.assertIn("No type", explain_type("FieldGeometryX"))  # control

    def test_unknown_name_suggests(self):
        """Catches a regression where unknown name suggests no longer holds."""
        self.assertIn("Did you mean", explain_type("Lim"))

    def test_old_meanings_never_change(self):
        """Catches a meaning whose text changed, an entry kept for a type, field or word the model no longer has,
        and a live name with no entry: a meaning never changes, and it is removed only together with what it
        describes (owner's rule). Controls: each of the three is caught."""
        from game_model.explain import meaning_problems
        snapshot = json.loads((Path(__file__).resolve().parents[2] / "game_model" / "meanings.json")
                              .read_text(encoding="utf-8"))
        self.assertEqual(meaning_problems(snapshot), [])
        altered = dict(snapshot, **{"Limit.most": "something else"})
        self.assertEqual(meaning_problems(altered), ["changed: Limit.most"])  # control: a kept text changed
        stale = dict(snapshot, **{"Gone.field": "a field the model no longer has"})
        self.assertEqual(meaning_problems(stale), ["stale: Gone.field"])  # control: removed with its type
        lacking = {k: v for k, v in snapshot.items() if k != "Limit.most"}
        self.assertEqual(meaning_problems(lacking), ["missing: Limit.most"])  # control: a live name keeps its entry
        self.assertEqual(changed_meanings(altered), ["Limit.most"])

    def test_cli_learning_commands(self):
        """Catches a regression where cli learning commands no longer holds."""
        for argv in (["guide"], ["types"], ["explain", "Award.assessed"], ["checks"], ["example"], ["patterns"]):
            self.assertGreater(len(run(argv)), 100, argv)
        fields_view = run(["types", "--fields"])
        self.assertIn("overruled_value=Blank.NOT_STATED", fields_view)  # a default, shown
        self.assertIn("Tested: ACTOR OTHER_ROBOT RECEIVER", fields_view)
        self.assertNotIn("Tested: ", run(["types"]))  # control: the plain index lists no words

    def test_patterns_put_the_whole_phrase_first(self):
        """Catches a regression where patterns put the whole phrase first no longer holds."""
        from game_model.patterns import matching
        found = matching(["either", "robot"])
        self.assertIn("either robot", found[0][0].lower())
        self.assertGreater(len(found), 1)  # control: patterns holding both words apart still follow
        self.assertNotIn("either robot", found[-1][0].lower())

    def test_patterns_name_real_types_and_words(self):
        """Catches a regression where patterns name real types and words no longer holds."""
        from game_model.patterns import PATTERNS
        self.assertIn("STATED_BY_MAKER", run(["patterns", "nominal"]))
        self.assertIn("No pattern matches", run(["patterns", "zzzz"]))  # control
        names = set(re.findall(r"\b([A-Z][a-z]+[A-Z]\w*|[A-Z][a-z]+)\.([A-Z_]{3,})\b",
                               " ".join(a + " " + b for a, b in PATTERNS)))
        known = {t.__name__: t for t in WORD_TYPES}
        for kind, member in names:
            if kind in known:
                self.assertIn(member, known[kind].__members__, f"{kind}.{member}")


SKILLS = Path(__file__).resolve().parents[2] / "skills"
CONVERTER = ("scripts", "tests")
"""The PDF-to-Markdown converter inside the skill: maintained by the coordinator and reinstalled every round."""
CONVERTER_DOCS = ("manual-conversion.md", "manual-format.md")
"""The converter's own references (the coordinator's): not this package's words."""


def frontmatter(text: str) -> dict[str, str]:
    """The `key: value` lines between the opening and closing '---' of a skill file."""
    head = text.split("---", 2)[1] if text.startswith("---") else ""
    return dict(line.split(": ", 1) for line in head.strip().splitlines() if ": " in line)


class MethodSkill(unittest.TestCase):
    """The breakdown method ships as skills/<name>/SKILL.md and points at the package's commands."""

    def test_skill_shape(self):
        """Catches a regression where skill shape no longer holds."""
        skills = [p for p in SKILLS.iterdir() if p.is_dir()]
        self.assertTrue(skills)
        self.assertEqual(frontmatter("no frontmatter"), {})  # control
        for folder in skills:
            text = (folder / "SKILL.md").read_text(encoding="utf-8")
            head = frontmatter(text)
            self.assertEqual(head.get("name"), folder.name)
            self.assertGreater(len(head.get("description", "")), 40)
            self.assertIn("new season", head.get("when_to_use", ""))
            self.assertLess(len(text.split("---", 2)[2].splitlines()), 500)
            for p in folder.rglob("*"):  # detail one level deep, in references/; the converter's scripts and tests
                top = p.relative_to(folder).parts
                self.assertIn(top[0], ("SKILL.md", "references", *CONVERTER), p)
                if top[0] == "references" and "__pycache__" not in top:
                    self.assertLessEqual(len(top), 2, p)

    def test_skill_points_at_real_commands_and_patterns(self):
        """Catches a regression where skill points at real commands and patterns no longer holds."""
        from game_model.cli import parser
        from game_model.patterns import matching
        known = set(next(a for a in parser()._actions if a.dest == "cmd").choices)
        text = " ".join(p.read_text(encoding="utf-8") for p in SKILLS.rglob("*.md"))
        for word in set(re.findall(r"`patterns ([a-z][a-z ]*?)`", text)):
            self.assertTrue(matching(word.split()), f"`patterns {word}` finds nothing")
        self.assertFalse(matching(["zzzz"]))  # control
        named = set(re.findall(r"python -m game_model ([a-z]+)", text))
        self.assertLessEqual(named, known)
        self.assertNotIn("frobnicate", known)  # control
        for name in ("guide", "explain", "patterns", "check", "todo", "score", "cost", "robot"):
            self.assertIn(f"`{name}", text)


if __name__ == "__main__":
    unittest.main()
