"""The skill's statement-ledger check, on the invented example's ledger: each planted defect trips its kind."""

import copy
import importlib.util
import json
import sys
import unittest
from dataclasses import replace
from pathlib import Path

from game_model import AnyOf, Coverage, Nature, Observed, Support

from .helpers import EXAMPLE, example, swap

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "season-rules-breakdown"
_spec = importlib.util.spec_from_file_location("check_statements", SKILL / "references" / "check_statements.py")
cs = importlib.util.module_from_spec(_spec)
_write, sys.dont_write_bytecode = sys.dont_write_bytecode, True  # keep the skill folder free of caches
_spec.loader.exec_module(cs)
sys.dont_write_bytecode = _write
LEDGER = [json.loads(x) for x in (SKILL / "references" / "example_statements.jsonl").read_text(encoding="utf-8")
          .splitlines() if x.strip()]
MANUAL = EXAMPLE.read_text(encoding="utf-8").split('"""')[1]  # the invented rule book in the example's docstring


def kinds(ledger, manual=None, *, of=None):
    found = cs.check(ledger, example(), manual)
    return {k for k, where, _ in found if of is None or where == of}


class StatementLedger(unittest.TestCase):
    def changed(self, sid, **fields):
        ledger = copy.deepcopy(LEDGER)
        for st in ledger:
            if st["id"] == sid:
                st.update(fields)
        return ledger

    def test_control_example_ledger(self):
        """Control: catches a check that fails to detect example ledger."""
        found = kinds(LEDGER, MANUAL)
        self.assertEqual(found & set(cs.FAILING), {"NO_STATEMENTS"})  # only the rules the example leaves out
        rules = {w for k, w, _ in cs.check(LEDGER, example(), None) if k == "NO_STATEMENTS"}
        self.assertIn("X110", rules)
        self.assertNotIn("X108", rules)

    def test_format(self):
        """Catches a regression where format no longer holds."""
        self.assertIn("FORMAT", kinds(self.changed("st.x108-3", modality="SHOULD"), of="st.x108-3"))
        self.assertIn("FORMAT", kinds(self.changed("st.x108-3", measure="TALLNESS"), of="st.x108-3"))
        bad_unit = {"least": None, "most": "1.2", "unit": "kg", "edges": "ALLOWED"}
        self.assertIn("FORMAT", kinds(self.changed("st.x108-3", number=bad_unit), of="st.x108-3"))
        ledger = copy.deepcopy(LEDGER)
        del ledger[0]["finding"]
        self.assertIn("FORMAT", kinds(ledger, of="st.x108-1"))
        self.assertEqual(kinds(LEDGER, of="st.x108-3"), set())  # control

    def test_no_rows_and_findings(self):
        """Catches a regression where no rows and findings no longer holds."""
        self.assertIn("NO_ROWS", kinds(self.changed("st.x116-1", rows=[]), of="st.x116-1"))
        noted = self.changed("st.x116-1", rows=[], finding={"layer": "STATEMENT", "note": "would not split"})
        self.assertNotIn("NO_ROWS", kinds(noted, of="st.x116-1"))  # control: a finding instead of rows
        self.assertIn("FINDINGS", kinds(noted, of="st.x116-1"))

    def test_rows_must_exist_and_cite_the_rule(self):
        """Catches a regression where rows must exist and cite the rule no longer holds."""
        self.assertIn("UNKNOWN_ROW", kinds(self.changed("st.x116-1", rows=["thing.nobody"]), of="st.x116-1"))
        self.assertIn("ROW_NOT_CITING", kinds(self.changed("st.x116-1", rows=["limit.mass"]), of="st.x116-1"))

    def test_scope(self):
        """Catches a regression where scope no longer holds."""
        out_source = swap(example(), "src.x116", coverage=Coverage.OUT_EVENT)
        found = {k for k, w, _ in cs.check(LEDGER, out_source, None) if w == "st.x116-1"}
        self.assertIn("SCOPE_MISMATCH", found)  # an in-scope statement of a rule marked out of scope
        event_part = self.changed("st.x116-1", scope="OUT_EVENT", rows=[])
        self.assertEqual(kinds(event_part, of="st.x116-1"), set())  # control: an event sentence in a covered rule
        self.assertIn("OUT_WITH_ROWS", kinds(self.changed("st.x116-1", scope="OUT_EVENT"), of="st.x116-1"))

    def test_quote_against_the_text(self):
        """Catches a regression where quote against the text no longer holds."""
        wrong = self.changed("st.x108-3", quote="A robot may be at most 1.5 m tall")
        self.assertIn("QUOTE_NOT_IN_TEXT", kinds(wrong, MANUAL, of="st.x108-3"))
        imaged = self.changed("st.x108-3", quote="A robot may be at most 1.5 m tall", read_from="IMAGE")
        self.assertNotIn("QUOTE_NOT_IN_TEXT", kinds(imaged, MANUAL, of="st.x108-3"))  # control

    def test_quote_with_a_cut(self):
        """Catches a regression where quote with a cut no longer holds."""
        cut = self.changed("st.x108-3", quote="A robot may be ... 1.2 m tall")
        self.assertNotIn("QUOTE_NOT_IN_TEXT", kinds(cut, MANUAL, of="st.x108-3"))
        wrong = self.changed("st.x108-3", quote="A robot may be ... 9.9 m tall")  # control: a piece not in the text
        self.assertIn("QUOTE_NOT_IN_TEXT", kinds(wrong, MANUAL, of="st.x108-3"))

    def test_quote_typography(self):
        """Catches a regression where quote typography no longer holds."""
        text = cs.squash("A robot’s “main” frame – at most 1.2 m")
        self.assertTrue(cs.in_text("A robot's \"main\" frame - at most", text))  # typed ' and " for the printed ones
        self.assertFalse(cs.in_text("A robot's main frame", text))  # control: words still differ

    def test_untraced_rows_are_listed(self):
        """Catches a regression where untraced rows are listed no longer holds."""
        found = {w: m for k, w, m in cs.check(LEDGER, example(), None) if k == "UNTRACED"}
        self.assertIn("ach.left-start", found["X105"])
        self.assertNotIn("X108", found)  # control: every X108 row is named by a statement
        sid = next(s["id"] for s in LEDGER if s["rule"] == "X105")
        used = self.changed(sid, object=next(s for s in LEDGER if s["id"] == sid)["object"] + ["ach.left-start"])
        traced = {w: m for k, w, m in cs.check(used, example(), None) if k == "UNTRACED"}
        self.assertNotIn("ach.left-start", traced.get("X105", ""))  # a row the statement uses, named in object

    def test_object_names_whose_view(self):
        """Catches a regression where object names whose view no longer holds."""
        viewed = self.changed("st.x116-1", object=["zone.station:OWN"])
        self.assertEqual(kinds(viewed, of="st.x116-1"), set())  # control: a side the package knows
        self.assertIn("FORMAT", kinds(self.changed("st.x116-1", object=["zone.station:THEIRS"]), of="st.x116-1"))
        self.assertIn("UNKNOWN_ROW", kinds(self.changed("st.x116-1", object=["zone.nowhere:OWN"]), of="st.x116-1"))

    def test_row_differs(self):
        """Catches a regression where row differs no longer holds."""
        self.assertEqual(kinds(LEDGER, of="st.x108-3"), set())  # control: 1.2 m is limit.height's bound
        short = {"least": None, "most": "1.5", "unit": "m", "edges": "ALLOWED"}
        self.assertIn("ROW_DIFFERS", kinds(self.changed("st.x108-3", number=short), of="st.x108-3"))
        self.assertEqual(kinds(LEDGER, of="st.x114-1"), set())  # control: the motor kind, as the row says
        self.assertIn("ROW_DIFFERS", kinds(self.changed("st.x114-1", among=[]), of="st.x114-1"))

    def test_row_differs_on_a_states_time(self):
        """Catches a regression where row differs on a states time no longer holds."""
        self.assertEqual(kinds(LEDGER, of="st.x105-2"), set())  # control: EVER_IN, as the row's ever_in
        self.assertIn("ROW_DIFFERS", kinds(self.changed("st.x105-2", holds="ONLY_IN"), of="st.x105-2"))
        self.assertIn("FORMAT", kinds(self.changed("st.x105-2", holds="SOMETIMES"), of="st.x105-2"))
        self.assertEqual(kinds(LEDGER, of="st.x113-4"), set())  # control: ENDS, and the pin has ended_by
        ends = [{"kind": "ENDS", "words": "ends once pushed"}]
        self.assertIn("ROW_DIFFERS", kinds(self.changed("st.x105-2", conditions=ends), of="st.x105-2"))
        self.assertEqual(kinds(LEDGER, of="st.x113-1"), set())  # control: STARTS, and the pin has begun_by
        starts = [{"kind": "STARTS", "words": "begins once pushed"}]
        self.assertIn("ROW_DIFFERS", kinds(self.changed("st.x105-2", conditions=starts), of="st.x105-2"))
        st = next(s for s in self.changed("st.x116-1", rows=["limit.mass"]) if s["id"] == "st.x116-1")
        self.assertIn("goes in `object`", " ".join(m for k, w, m in cs.check([st], example(), None)
                                                     if k == "ROW_NOT_CITING"))

    def test_row_differs_on_pauses_and_groups(self):
        """Catches a regression where row differs on pauses and groups no longer holds."""
        self.assertEqual(kinds(LEDGER, of="st.x113-7"), set())  # control: PAUSES, RESUMES, and the pin has a Pause
        pauses = [{"kind": "PAUSES", "words": "pauses once pushed"}]
        self.assertIn("ROW_DIFFERS", kinds(self.changed("st.x105-2", conditions=pauses), of="st.x105-2"))
        self.assertEqual(kinds(LEDGER, of="st.x145-2"), set())  # control: RUNS, as the chain's count
        self.assertIn("ROW_DIFFERS", kinds(self.changed("st.x145-2", groups="SETS"), of="st.x145-2"))
        self.assertIn("FORMAT", kinds(self.changed("st.x145-2", groups="PAIRS"), of="st.x145-2"))

    def test_row_differs_on_support(self):
        """Catches a regression where row differs on support no longer holds."""
        self.assertEqual(kinds(LEDGER, of="st.x142-3"), set())  # control: SUPPORT, and 'rests on' has support
        stacked = example().get("ach.crate-stacked")
        rests = stacked.test.conditions[0]
        touching = swap(example(), "ach.crate-stacked", test=replace(stacked.test, conditions=(
            replace(rests, support=Support.CONTACT), *stacked.test.conditions[1:])))
        found = {k for k, w, _ in cs.check(LEDGER, touching, None) if w == "st.x142-3"}
        self.assertEqual(found, {"ROW_DIFFERS"})  # 'rests on' written as contact

    def test_label_narrows_sees_every_part_of_a_definition(self):
        """Catches a regression where label narrows sees every part of a definition no longer holds."""
        never = example().get("ach.crate-never-on-floor")
        ended = Observed(nature=Nature.STATE, judged_by=never.test.judged_by, involves=never.test.involves,
                         ended_by=tuple(replace(c, touching=True) for c in never.test.conditions))
        typed = swap(example(), "ach.crate-never-on-floor", test=ended)
        self.assertEqual({k for k, w, _ in cs.check(LEDGER, typed, None) if w == "ach.crate-never-on-floor"}, set())

    def test_unquoted_items_of_a_cited_section(self):
        """Catches a regression where unquoted items of a cited section no longer holds."""
        md = ("<!-- page 3 -->\n\n## 5.2 The field\n\nEach alliance owns one bin and one perch.\n\n"
              "A. a dock zone surrounds each perch,\n\n**X116 Stay.** Drivers stay in their station.\n")
        season = swap(example(), "src.x102", key="5.2")
        one = [{"rule": "5.2", "quote": "Each alliance owns one bin and one perch"}]
        found = [(w, m) for k, w, m in cs.unquoted(one, season, md)]
        self.assertEqual([w for w, _ in found], ["5.2"])  # the item; never the numbered rule after it
        self.assertIn("a dock zone surrounds", found[0][1])
        both = one + [{"rule": "5.2", "quote": "a dock zone surrounds each perch"}]
        self.assertEqual(cs.unquoted(both, season, md), [])  # control: every item quoted

    def test_rules_for_a_probe(self):
        """Catches a regression where rules for a probe no longer holds."""
        probe = [st for st in LEDGER if st["rule"] == "X116"]
        found = {k for k, *_ in cs.check(probe, example(), None, ("X116",))}
        self.assertNotIn("NO_STATEMENTS", found)
        self.assertIn("NO_STATEMENTS", {k for k, *_ in cs.check(probe, example(), None)})  # control

    def test_statement_kit_writes_the_format(self):
        """Catches a regression where statement kit writes the format no longer holds."""
        spec = importlib.util.spec_from_file_location("statement_kit", SKILL / "references" / "statement_kit.py")
        kit = importlib.util.module_from_spec(spec)
        write, sys.dont_write_bytecode = sys.dont_write_bytecode, True  # keep the skill folder free of caches
        spec.loader.exec_module(kit)
        sys.dont_write_bytecode = write
        made = kit.st("st.x108-3", "X108", "A robot may be at most 1.2 m tall", "MUST", "thing.robot", "be tall",
                      measure="HEIGHT", number=kit.num(None, "1.2", "m"), when=["INSPECTION"], rows=["limit.height"])
        self.assertEqual(cs.check_format(made), [])
        self.assertTrue(cs.check_format({**made, "modality": "SHOULD"}))  # control

    def test_label_narrows(self):
        """Catches a regression where label narrows no longer holds."""
        self.assertEqual(kinds(LEDGER, of="ach.crate-never-on-floor"), set())  # control: its contact is typed
        bare = swap(example(), "ach.crate-never-on-floor", test=example().get("ach.crate-still-at-start").test)
        found = {k for k, w, _ in cs.check(LEDGER, bare, None) if w == "ach.crate-never-on-floor"}
        self.assertEqual(found, {"LABEL_NARROWS"})
        self.assertEqual(kinds(LEDGER, of="thing.controller"), set())  # control: a part named plainly
        qualified = swap(example(), "thing.controller", label="non-display controller")
        self.assertEqual({k for k, w, _ in cs.check(LEDGER, qualified, None) if w == "thing.controller"},
                         {"LABEL_NARROWS"})
        self.assertEqual(kinds(LEDGER, of="thing.robot-less-bumpers"), set())  # control: leaves_out types it
        label_only = swap(example(), "thing.robot-less-bumpers", leaves_out=())
        self.assertEqual({k for k, w, _ in cs.check(LEDGER, label_only, None) if w == "thing.robot-less-bumpers"},
                         {"LABEL_NARROWS"})  # 'bumpers excluded' only in the label

    def test_cases_joined_by_or_need_an_any_of(self):
        """Catches a regression where cases joined by or need an any of no longer holds."""
        cases = [{"kind": "SUPPORT", "words": "rests on another crate", "case": "A"},
                 {"kind": "CONTACT", "words": "touches the bin", "case": "B"}]
        either = self.changed("st.x142-3", conditions=cases)
        self.assertIn("ROW_DIFFERS", kinds(either, of="st.x142-3"))  # one state, its conditions all ANDed
        stacked = example().get("ach.crate-stacked")
        joined = swap(example(), "ach.crate-stacked", test=replace(stacked.test, conditions=(
            AnyOf(cases=stacked.test.conditions),)))
        found = {k for k, w, _ in cs.check(either, joined, None) if w == "st.x142-3"}
        self.assertNotIn("ROW_DIFFERS", found)  # control: the row holds one AnyOf
        bad = self.changed("st.x142-3", exceptions=[{"kind": "LEFT_OUT", "words": "x", "case": "A"}])
        self.assertIn("FORMAT", kinds(bad, of="st.x142-3"))  # control: a case is for conditions only

    def test_a_judged_act_typed_as_contact_is_wider_than_the_words(self):
        """Catches a regression where a judged act typed as contact is wider than the words no longer holds."""
        self.assertEqual(kinds(LEDGER, of="st.x117-1"), set())  # control: no demand, the contact a condition
        grab = example().get("req.no-grab-posts")
        wide = swap(example(), grab.id, demands=grab.conditions, conditions=())  # 'may not touch the posts'
        found = [m for k, w, m in cs.check(LEDGER, wide, None) if w == "st.x117-1" and k == "ROW_DIFFERS"]
        self.assertTrue(found and "wider" in found[0])
        contact = self.changed("st.x117-1", demand=["CONTACT"])  # had the words been 'may not touch'
        self.assertEqual({k for k, w, _ in cs.check(contact, wide, None) if w == "st.x117-1"}, set())
        self.assertIn("ROW_DIFFERS", kinds(contact, of="st.x117-1"))  # the words demand contact; the row has none

    def test_demand_words_and_unstated(self):
        """Catches a regression where demand words and unstated no longer holds."""
        self.assertIn("FORMAT", kinds(self.changed("st.x117-1", demand=["GRAB"]), of="st.x117-1"))
        self.assertIn("FORMAT", kinds(self.changed("st.x117-1", demand=[]), of="st.x117-1"))
        unstated = copy.deepcopy(LEDGER)
        for st in unstated:
            st.pop("demand", None) if st["id"] == "st.x117-1" else None
        self.assertIn("DEMAND_UNSTATED", kinds(unstated, of="st.x117-1"))
        self.assertNotIn("DEMAND_UNSTATED", kinds(LEDGER, of="st.x117-1"))  # control
        self.assertNotIn("DEMAND_UNSTATED", kinds(LEDGER, of="st.x108-3"))  # control: a number, a Limit


if __name__ == "__main__":
    unittest.main()
