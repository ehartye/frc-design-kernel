"""An unnamed copy named through its group: when the manual prints one name for several rows that are copies or
members (two start zones it calls only 'start zones'), each row keeps its term NOT_STATED and the answers name it
through the smallest group with a printed term: the group's term, which member it is and how many there are. It
holds wherever such a row is an entry or a reference: field things and zones, the starting rules, scoring targets
and supply places."""

import unittest
from dataclasses import replace

from game_model import *
from game_model.answers import answers

from game_model.typecheck import FieldError

from .helpers import example, plus, swap


def two_start_zones(group_term=None, ordered=True) -> Season:
    """The example with its start zone split into two unnamed copies, grouped by a GROUPING the manual names (or,
    with group_term=Blank.NOT_STATED, does not) and lists in order (or, with ordered=False, never orders). The
    second copy holds a share of the crates."""
    s = swap(example(), "zone.start", term=Blank.NOT_STATED)
    first = s.get("zone.start")
    second = Zone(id="zone.start-2", label="second start zone", term=Blank.NOT_STATED, sources=first.sources,
                  form=first.form, belongs=first.belongs, copies=first.copies, top=first.top, tape=first.tape,
                  part_of=first.part_of)
    group = Thing(id="thing.start-zones", label="start zones", term="start zones" if group_term is None else group_term,
                  sources=first.sources, kind=ThingKind.GROUPING, belongs=Belonging.EACH_ALLIANCE,
                  copies=Count(2), part_of=(), members=(first, second),
                  ordered_by=first.sources[:1] if ordered else ())
    held = Supply(id="supply.in-start-2", label="crates in the second start zone", sources=first.sources,
                  piece=s.get("piece.crate"), at=Copy(of=second, side=Side.OWN), whose=Belonging.EACH_ALLIANCE,
                  least=Count(0), most=Count(1), chosen=Choice.TEAMS_CHOOSE, share_of=(s.get("supply.crates"),))
    return plus(s, second, group, held)


def zone_entries(doc):
    return [z for z in doc["field"]["zones"] if not isinstance(z["term"], str)]


def every_ref(x, found=None):
    """Every object in the document (outside traces) that names a row: has a "term" key."""
    found = [] if found is None else found
    if isinstance(x, dict):
        if "term" in x:
            found.append(x)
        for k, v in x.items():
            if k != "trace":
                every_ref(v, found)
    elif isinstance(x, list):
        for v in x:
            every_ref(v, found)
    return found


START_1 = {"term": "start zones", "member": 1, "of": 2}
START_2 = {"term": "start zones", "member": 2, "of": 2}


class NamedThroughItsGroup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = answers(two_start_zones())

    def test_each_copy_entry_carries_its_group(self):
        """Catches two unnamed copies answered as two identical entries ('no name' twice), which no reader can tell
        apart or match: each zone entry carries its group's term, which member it is and how many. Control: the
        named dock zone carries no group."""
        groups = sorted((z["group"] for z in zone_entries(self.doc)), key=lambda g: g["member"])
        self.assertEqual(groups, [START_1, START_2])
        for z in zone_entries(self.doc):
            self.assertEqual(z["term"], {"not_stated": "the manual prints no name for it"})
        dock = next(z for z in self.doc["field"]["zones"] if z["term"] == "dock zone")
        self.assertNotIn("group", dock)  # control

    def test_every_reference_to_a_copy_names_its_group(self):
        """Catches a copy named through its group in its own entry but as a bare 'no name' where another answer
        refers to it: the starting rule, the scoring target and the supply place name it the same way, with
        whose copy it is. Control: the group's own entry lists its members by the same names."""
        start = self.doc["field"]["starting"][0]["demands"][0]["in_zone"]["zones"]
        self.assertEqual(start, [{"term": {"not_stated": "the manual prints no name for it"}, "group": START_1,
                                  "side": "OWN"}])
        left = next(a for a in self.doc["scoring"]["awards"] if a["term"] == "left start zone")
        self.assertEqual([t.get("group") for t in left["targets"]], [START_1])
        held = [x for x in self.doc["supply"]["supplies"] if x["at"].get("group")]
        self.assertEqual([x["at"]["group"] for x in held], [START_2])
        group = next(t for t in self.doc["field"]["things"] if t["term"] == "start zones")
        self.assertEqual(sorted(m["group"]["member"] for m in group["members"]), [1, 2])  # control
        unnamed = [r for r in every_ref(self.doc) if isinstance(r["term"], dict) and "zone" in str(r)]
        self.assertEqual([r for r in unnamed if "group" not in r and r.get("form")], [])

    def test_the_member_is_its_place_in_the_group(self):
        """Catches a member number that follows the order rows were written in, or the content of the copy, rather
        than its place in the group: listing the group's members the other way round swaps the numbers. Control:
        the rows written in reverse order answer the same."""
        s = two_start_zones()
        flipped = swap(s, "thing.start-zones", members=(s.get("zone.start-2"), s.get("zone.start")))
        start = answers(flipped)["field"]["starting"][0]["demands"][0]["in_zone"]["zones"][0]
        self.assertEqual(start["group"], START_2)
        self.assertEqual(answers(Season(list(reversed(list(s))))), self.doc)  # control

    def test_no_group_without_a_printed_name(self):
        """Catches a group named when the manual prints no name for it, or a member of a named group named
        through it although it has a term of its own. Control: the named group names its unnamed members."""
        plain = answers(two_start_zones(Blank.NOT_STATED))
        self.assertEqual([r for r in every_ref(plain) if "group" in r], [])
        named = swap(two_start_zones(), "zone.start", term="first start zone")
        first = next(z for z in answers(named)["field"]["zones"] if z["term"] == "first start zone")
        self.assertNotIn("group", first)
        self.assertTrue([r for r in every_ref(self.doc) if "group" in r])  # control

    def test_the_smallest_named_group_names_it(self):
        """Catches a copy named through a wider group it also belongs to (all the zones of an alliance) when a
        narrower named group lists it. Control: with the narrow group unnamed, the wider one names it."""
        def with_wide(s):
            wide = Thing(id="thing.alliance-zones", label="alliance zones", term="alliance zones",
                         sources=s.get("zone.start").sources, kind=ThingKind.GROUPING,
                         belongs=Belonging.EACH_ALLIANCE, copies=Count(3), part_of=(),
                         members=(s.get("zone.dock"), s.get("zone.start"), s.get("zone.start-2")),
                         ordered_by=s.get("zone.start").sources[:1])
            return plus(s, wide)
        s = two_start_zones()
        groups = {z["group"]["term"] for z in zone_entries(answers(with_wide(s)))}
        self.assertEqual(groups, {"start zones"})
        unnamed = with_wide(swap(s, "thing.start-zones", term=Blank.NOT_STATED))
        first = sorted((z["group"] for z in zone_entries(answers(unnamed))), key=lambda g: g["member"])
        self.assertEqual(first, [{"term": "alliance zones", "member": 2, "of": 3},
                                 {"term": "alliance zones", "member": 3, "of": 3}])  # control


START_UNORDERED = {"term": "start zones", "of": 2}


class NumberedOnlyWhereTheManualOrders(unittest.TestCase):
    """A member's number is written only where the manual lists the group's members in an order (`ordered_by`): a
    reader of the manual alone could not number copies it never orders."""

    def test_an_unordered_group_numbers_no_member(self):
        """Catches a member number made up from the order a season happened to list copies in, where the manual
        never orders them (two start zones it calls only 'start zones'): each entry and reference names the group and
        how many members it has, and no member. Control: the same group, ordered by the manual, numbers them."""
        doc = answers(two_start_zones(ordered=False))
        groups = [r["group"] for r in every_ref(doc) if "group" in r]
        self.assertTrue(groups)
        self.assertEqual([g for g in groups if g != START_UNORDERED], [])
        start = doc["field"]["starting"][0]["demands"][0]["in_zone"]["zones"][0]
        self.assertEqual(start["group"], START_UNORDERED)
        ordered = answers(two_start_zones())["field"]["starting"][0]["demands"][0]["in_zone"]["zones"][0]
        self.assertEqual(ordered["group"], START_1)  # control

    def test_only_a_group_is_ordered_and_only_by_its_own_source(self):
        """Catches a group marked ordered with no citation among its sources, or an order given to a row that is
        not a group: the row is refused when written. Control: a group ordered by one of its own sources is
        accepted."""
        s = two_start_zones()
        group = s.get("thing.start-zones")
        stray = next(x for x in s.of_type(Source) if x not in group.sources)
        fields = {f: getattr(group, f) for f in ("id", "label", "term", "sources", "kind", "belongs", "copies",
                                                 "part_of", "members")}
        with self.assertRaises(FieldError):
            Thing(**fields, ordered_by=(stray,))
        dock = s.get("zone.dock")
        with self.assertRaises(FieldError):
            Thing(id="thing.marker", label="marker", term=Blank.NOT_STATED, sources=dock.sources,
                  kind=ThingKind.MARKING, belongs=Belonging.SHARED, copies=Count(1), part_of=(),
                  ordered_by=dock.sources[:1])
        self.assertEqual(Thing(**fields, ordered_by=group.sources[:1]).ordered_by, group.sources[:1])  # control

    def test_each_member_of_an_unordered_group_keeps_its_entry(self):
        """Catches the members of an unordered group, answered alike, collapsing into one entry of a list that
        names several of them (a state about either start zone listing one target): the list keeps one entry per
        row, identical entries repeated. Control: one row named twice is still one entry."""
        def left_from(s, *zones):
            left = s.get("ach.left-start")
            cond = replace(left.test.conditions[0], zones=tuple(Copy(of=s.get(z), side=Side.OWN) for z in zones))
            return swap(s, "ach.left-start", test=replace(left.test, conditions=(cond,)))

        def targets(s):
            return next(a for a in answers(s)["scoring"]["awards"] if a["term"] == "left start zone")["targets"]
        s = two_start_zones(ordered=False)
        both = targets(left_from(s, "zone.start", "zone.start-2"))
        self.assertEqual([t["group"] for t in both], [START_UNORDERED, START_UNORDERED])
        self.assertEqual(len(targets(left_from(s, "zone.start", "zone.start"))), 1)  # control


def bin_targets(doc) -> list[dict]:
    """The targets of the example's 'crate in bin' awards."""
    return [t for a in doc["scoring"]["awards"] if a["term"] == "crate in bin" for t in a["targets"]]


class NamedThroughItsWhole(unittest.TestCase):
    def test_an_unnamed_ungrouped_reference_names_its_wholes(self):
        """Catches a reference to a row the manual does not name and no named group lists (the slots of one shelf, an
        unnamed wall): it read as a bare 'no name', which no reader of the manual can match. It carries `part_of`,
        the references of the wholes it is part of, and `copies`, as a FEATURE does. Controls: the named bin, and
        the unnamed bin in a named group, carry neither."""
        unnamed = swap(example(), "thing.bin", term=Blank.NOT_STATED)
        got = bin_targets(answers(unnamed))
        self.assertTrue(got)
        for t in got:
            self.assertEqual(t["part_of"], [{"term": "field", "roles": []}])
            self.assertIn("copies", t)
        for t in bin_targets(answers(example())):  # control: a named row
            self.assertNotIn("part_of", t)
        bin_ = unnamed.get("thing.bin")
        group = Thing(id="thing.bins", label="bins", term="bins", sources=bin_.sources, kind=ThingKind.GROUPING,
                      belongs=Belonging.EACH_ALLIANCE, copies=Blank.NOT_APPLICABLE, part_of=(), members=(bin_,))
        for t in bin_targets(answers(plus(unnamed, group))):  # control: named through its group
            self.assertEqual(t["group"], {"term": "bins", "of": 1})
            self.assertNotIn("part_of", t)


if __name__ == "__main__":
    unittest.main()
