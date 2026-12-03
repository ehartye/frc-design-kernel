"""The types of a season's field geometry: what the reader (geometry.py) makes of a season's two field files,
extracted.json (the CAD extraction's output) and authored.json (what CAD cannot give), read together. Every coordinate
is in the one field frame (`explain Location`), lengths in metres and angles in degrees, as plain numbers: they are
drawn or modelled values, not amounts a manual states. The form of the files is in DESIGN.md ("Field geometry")."""

from dataclasses import field

from .base import Checked, record
from .vocab import Alliance, Blank, Word

NA = Blank.NOT_APPLICABLE


class GeometryKind(Word):
    """What a field-geometry item gives."""
    SHAPE = ("Convex pieces, each an outline seen from above with the heights it fills; for a moving structure, the "
             "pieces of each configuration.")
    POINT = "One position: a station, a place a piece is set, the centre of something."
    POSE = "A position and the way a flat face looks from it (heading and pitch), such as a sensing target's."
    OPENING = ("A flat outline that pieces, robots or a person's reach pass through or cross, and the direction they "
               "pass: an opening in a structure, or a plane a rule tests reaching past. An unbounded plane (a zone "
               "whose top is UNBOUNDED) has its upper corners' height null: it runs up without end. Only an author "
               "gives one, from the drawings.")


@record
class PlanPiece(Checked):
    """One convex piece of a shape item: an outline seen from above and the heights it fills. A concave thing, or an
    arm over open space, is several pieces."""
    plan: tuple[tuple[float, ...], ...] = field(
        doc="The outline's corners, each [x, y] in metres in the field frame, in turning order; at least 3, convex.")
    band: tuple[float, ...] = field(
        doc="[bottom, top]: the heights it fills above the carpet, in metres, bottom first. A zone's top the season "
            "leaves UNBOUNDED or NOT_STATED is null in the files and the answers (infinite here), never a stand-in "
            "number; a thing's top is always a number.")
    rough: bool = field(
        doc="True when the extraction kept a convex piece around a part it could not split or cut exactly, so the "
            "piece may fill space the part does not. False (the default): the piece is the part's own.", default=False)


@record
class ItemSource(Checked):
    """Where an item's numbers come from: CAD parts, cited sources,
    or both for a moving structure with an authored setting (the official CAD parts the extraction read, the season's
    Source rows an author drew it from)."""
    cad_parts: tuple[str, ...] = field(
        doc="The names of the official CAD file's parts the extraction made it from (the assemblies holding each, "
            "joined by '/'). Empty when no part of it was extracted.", default=())
    skipped_parts: tuple[str, ...] = field(
        doc="Parts its map named that the CAD reader read as empty, so they are not in it. Empty when none.",
        default=())
    cited: tuple[str, ...] = field(
        doc="Ids of the season's Source rows an author drew it from (a drawing, a figure, a rule). Empty when no "
            "part of it was authored.", default=())


@record
class Configuration(Checked):
    """One setting of a moving structure that the season names (raised, lowered), with its own pieces."""
    name: str = field(doc="The setting's name in words, never a row id (the answers print it).")
    pieces: tuple[PlanPiece, ...] = field(doc="Its convex pieces in that setting, at least one.")
    source: ItemSource = field(doc="Where the pieces of this setting come from.")
    note: str = field(doc="Words for people about this setting (an authored setting's note: how it was drawn); "
                          "never read by a calculation. Empty (the default) when none.", default="")


@record
class GeometryItem(Checked):
    """One placed copy of a field Thing or Zone: its shape, point, pose or opening in the field frame. It is keyed by
    the row, the alliance and the copy; no two items share a key."""
    of: str = field(doc="Id of the season's Thing or Zone row that this item places.")
    alliance: Alliance | Blank = field(
        doc="Whose copy it is, for a row each alliance has its own of; Blank.NOT_APPLICABLE for a shared row.")
    copy: int = field(doc="The copy number the season's field notes give, the same numbering for both alliances; "
                          "where the manual numbers copies, that numbering.")
    kind: GeometryKind = field(doc="What it gives: SHAPE, POINT, POSE or OPENING.")
    source: ItemSource = field(doc="Where its numbers come from: CAD parts, cited sources, or both for a moving "
                                   "structure with an authored setting; for a SHAPE with configurations, those of "
                                   "all its settings (each setting also has its own).")
    pieces: tuple[PlanPiece, ...] = field(
        doc="A SHAPE's convex pieces. Empty for other kinds, and for a SHAPE given by configurations.", default=())
    configurations: tuple[Configuration, ...] = field(
        doc="A moving structure's settings, each with its own pieces, sorted by name. Empty otherwise.", default=())
    at: tuple[float, ...] = field(doc="A POINT's or POSE's position [x, y, z], in metres. Empty for other kinds.",
                                  default=())
    heading: float | Blank = field(
        doc="A POSE's heading: the direction its face looks, in degrees from +x toward +y, in (-180, 180]. "
            "Blank.NOT_APPLICABLE (the default) for other kinds.", default=NA)
    pitch: float | Blank = field(
        doc="A POSE's pitch: how far its face looks above level, in degrees (down is negative). "
            "Blank.NOT_APPLICABLE (the default) for other kinds.", default=NA)
    outline: tuple[tuple[float, ...], ...] = field(
        doc="An OPENING's outline: its corners [x, y, z] in metres in turning order, at least 3, all in one plane "
            "(the opening's plane); an upper corner of an unbounded plane has z null in the files and the answers "
            "(infinite here). Empty for other kinds.", default=())
    through: tuple[float, ...] = field(
        doc="An OPENING's pass-through direction [x, y, z]: the way pieces or robots pass through it, a unit vector "
            "out of its plane. Empty for other kinds.", default=())
    note: str = field(doc="Words for people about the item (why it is split so, what the CAD shows); never read by a "
                          "calculation. Empty (the default) when none.", default="")


@record
class NoItem(Checked):
    """A field structure or zone that the geometry gives no item, and why (its parts carry its shape, the drawings
    place none)."""
    of: str = field(doc="Id of the season's Thing or Zone row.")
    reason: str = field(doc="Why it has no item, in words.")


@record
class SkippedItem(Checked):
    """An item of the CAD map whose every part was read as empty, or one setting of it, so it must be authored."""
    of: str = field(doc="Id of the season's Thing or Zone row the map item was for.")
    alliance: Alliance | Blank = field(doc="Its alliance, as GeometryItem.alliance.")
    copy: int = field(doc="The copy number the season's field notes give, the same numbering for both alliances; "
                          "where the manual numbers copies, that numbering.")
    configuration: str = field(doc="The setting whose parts were all empty; empty text for the whole item.")
    reason: str = field(doc="Why it was skipped, as the extraction says.")


@record
class Landmark(Checked):
    """One place of the asymmetric reference the orientation check compares the geometry with: an official table of
    target positions, or another landmark the drawings state, so that geometry turned half way round (the alliances
    swapped) fails."""
    of: str = field(doc="Id of the Thing or Zone row whose item it places.")
    alliance: Alliance | Blank = field(doc="Its alliance, as GeometryItem.alliance.")
    copy: int = field(doc="The copy number the season's field notes give, the same numbering for both alliances; "
                          "where the manual numbers copies, that numbering.")
    at: tuple[float, ...] = field(doc="Its stated position [x, y] or [x, y, z] in metres, in the field frame.")
    heading: float | Blank = field(
        doc="Its stated heading in degrees from +x toward +y, in (-180, 180], compared with a POSE item's; "
            "Blank.NOT_APPLICABLE (the default) when the source states none.", default=NA)
    cited: tuple[str, ...] = field(doc="Ids of the season's Source rows that state it, at least one.")


@record
class NominalDifference(Checked):
    """A stated size the drawings or CAD draw otherwise, beyond tolerance. Both values are kept, each in its own
    home: the Dimension row keeps the manual's nominal value, the geometry the drawn one. Information only."""
    dimension: str = field(doc="Id of the season's Dimension row.")
    nominal: float = field(doc="The manual's nominal value, in metres.")
    drawn: float = field(doc="The value the geometry holds, in metres.")
    drawn_from: str = field(doc="The drawing sheet or CAD part the drawn value comes from.")
    reason: str = field(doc="Why the drawn value stands: the manual calls its dimensions nominal and defers to the "
                            "official drawings (the same words every time).")


@record
class ItemKey(Checked):
    """Which item: its row, alliance and copy, as GeometryItem keys it."""
    of: str = field(doc="Id of the season's Thing or Zone row.")
    alliance: Alliance | Blank = field(doc="Its alliance, as GeometryItem.alliance.")
    copy: int = field(doc="Its copy, as GeometryItem.copy.")


@record
class SizeComparison(Checked):
    """How one stated size is compared with the geometry, where the drawings say more than the defaults: the items
    and pieces it is a size of, the field axis a width or depth runs along, or the drawings' own tolerance."""
    dimension: str = field(doc="Id of the season's Dimension row.")
    items: tuple[ItemKey, ...] = field(
        doc="The items it is a size of, each compared on its own (the drawings give it for one copy, or for a part "
            "of the row that has its own row). Empty (the default): every item of the Dimension's row, or, when it "
            "has none, the union of its parts' items.", default=())
    pieces: tuple[int, ...] = field(
        doc="Which pieces of each item it is a size of, counted from 0 in the record's order (the drawings give a "
            "ramp's width, not the base under it). Empty (the default): all of them.", default=())
    along: str = field(doc="For a WIDTH or DEPTH: the field axis it runs along, 'x' or 'y' (a thing turned across the "
                           "field). Empty (the default): y for a width, x for a depth.", default="")
    tolerance: float | Blank = field(
        doc="The drawings' stated tolerance, in metres. Blank.NOT_APPLICABLE (the default): 25.4 mm, an assumption "
            "with no source.", default=NA)
    skip: str = field(
        doc="Why the check leaves this Dimension out, in words (it is measured from something the record does not "
            "hold); it is then listed as skipped with this reason, and nothing else of the comparison is given. "
            "Empty (the default): it is compared.", default="")
    cited: tuple[str, ...] = field(doc="Ids of the season's Source rows that state what it is a size of, the axis or "
                                       "the tolerance; for a skip, those that show why (may be empty).", default=())


@record
class NumberedCopy(Checked):
    """Which physical copy carries which official number: the item with this key is the copy the cited sources
    number `copy`."""
    of: str = field(doc="Id of the Thing or Zone row.")
    alliance: Alliance | Blank = field(doc="Its alliance, as GeometryItem.alliance.")
    copy: int = field(doc="The copy number the season's field notes give, the same numbering for both alliances; "
                          "where the manual numbers copies, that numbering.")
    cited: tuple[str, ...] = field(doc="Ids of the season's Source rows that number it, at least one.")


@record
class CadFile(Checked):
    """The official CAD file a season's extracted items were read from."""
    url: str = field(doc="Where its publisher offers it.")
    file: str = field(doc="Its name (inside the archive it comes in, if any).")
    sha256: str = field(doc="The SHA-256 of the file the extraction read.")


@record
class FieldGeometry(Checked):
    """A season's field geometry: extracted.json and authored.json read together, every coordinate in the field
    frame. Checked against its season by `geometry` (geometry_checks.py); answered as the answers' field.geometry."""
    year: int = field(doc="The year of the season it is for (the answers' identity.year).")
    manuals: tuple[str, ...] = field(doc="The sha256 of each manual of the season it is for, sorted (the answers' "
                                         "identity.manuals).")
    boundary: tuple[tuple[float, ...], ...] = field(
        doc="The field's boundary seen from above: corners [x, y] in metres, in turning order.")
    items: tuple[GeometryItem, ...] = field(doc="Every item of both files, sorted by key.")
    reasons: tuple[NoItem, ...] = field(doc="Structures and zones with no item, and why.", default=())
    landmarks: tuple[Landmark, ...] = field(doc="The asymmetric reference of the orientation check.", default=())
    nominal_differences: tuple[NominalDifference, ...] = field(
        doc="Stated sizes drawn otherwise, beyond tolerance, with both values.", default=())
    comparisons: tuple[SizeComparison, ...] = field(
        doc="Stated sizes compared along another axis, or within the drawings' tolerance.", default=())
    numbered: tuple[NumberedCopy, ...] = field(doc="Which copy carries which official number.", default=())
    to_author: tuple[SkippedItem, ...] = field(
        doc="Map items the extraction read as empty, each to be authored.", default=())
    skipped_parts: tuple[str, ...] = field(
        doc="Every CAD part the extraction read as empty, as 'name: reason'.", default=())
    cad: CadFile | Blank = field(doc="The official CAD file the extraction read; Blank.NOT_STATED (the default) when "
                                     "the extraction names none.", default=Blank.NOT_STATED)

    def item(self, of: str, alliance: Alliance | Blank, copy: int) -> GeometryItem | None:
        """The item with this key, or None."""
        return next((i for i in self.items if (i.of, i.alliance, i.copy) == (of, alliance, copy)), None)

    def items_of(self, of: str) -> list[GeometryItem]:
        """Every item of one row (each alliance's, each copy)."""
        return [i for i in self.items if i.of == of]


GEOMETRY_TYPES: tuple[type, ...] = (FieldGeometry, CadFile, GeometryItem, PlanPiece, Configuration, ItemSource,
                                    NoItem, SkippedItem, Landmark, NominalDifference, SizeComparison, ItemKey,
                                    NumberedCopy)
"""The field geometry's own types (GeometryKind is a word list, with the others)."""
