"""An unnamed copy named through its group: when the manual prints one name for several rows that are copies or
members (two start zones it calls only 'start zones'), each row keeps its term NOT_STATED and the answers name it
through the smallest group with a printed term: the group's term, which member it is and how many there are. It
holds wherever such a row is an entry or a reference: field things and zones, the starting rules, scoring targets
and supply places."""

import unittest

from game_model import *
from game_model.answers import answers

from .helpers import example, plus, swap


def two_start_zones(group_term=None) -> Season:
    """The example with its start zone split into two unnamed copies, grouped by a GROUPING the manual names (or,
    with group_term=Blank.NOT_STATED, does not). The second copy holds a share of the crates."""
    s = swap(example(), "zone.start", term=Blank.NOT_STATED)
    first = s.get("zone.start")
    second = Zone(id="zone.start-2", label="second start zone", term=Blank.NOT_STATED, sources=first.sources,
                  form=first.form, belongs=first.belongs, copies=first.copies, top=first.top, tape=first.tape,
                  part_of=first.part_of)
    group = Thing(id="thing.start-zones", label="start zones", term="start zones" if group_term is None else group_term,
                  sources=first.sources, kind=ThingKind.GROUPING, belongs=Belonging.EACH_ALLIANCE,
                  copies=Count(2), part_of=(), members=(first, second))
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
                         members=(s.get("zone.dock"), s.get("zone.start"), s.get("zone.start-2")))
            return plus(s, wide)
        s = two_start_zones()
        groups = {z["group"]["term"] for z in zone_entries(answers(with_wide(s)))}
        self.assertEqual(groups, {"start zones"})
        unnamed = with_wide(swap(s, "thing.start-zones", term=Blank.NOT_STATED))
        first = sorted((z["group"] for z in zone_entries(answers(unnamed))), key=lambda g: g["member"])
        self.assertEqual(first, [{"term": "alliance zones", "member": 2, "of": 3},
                                 {"term": "alliance zones", "member": 3, "of": 3}])  # control


if __name__ == "__main__":
    unittest.main()
