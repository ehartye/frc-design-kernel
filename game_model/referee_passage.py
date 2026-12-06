"""Track the current physical attempt in each assembly and which score rules have counted it."""

from dataclasses import dataclass, field

from .referee_answers import FALSE, V, unknown
from .referee_index import Index
from .referee_types import CrossingDirection
from .referee_world import Event, World, key_text
from .scoring import PiecePassage, unwrap


@dataclass(slots=True)
class Entry:
    event: Event
    open: bool
    counted: set[tuple[str, str]] = field(default_factory=set)


class Passages:
    """The most recent entry crossing for each piece and assembly copy."""

    def __init__(self, index: Index) -> None:
        self.wholes = index.wholes
        self.entries: dict[str, set[str]] = {}
        self.detectors: dict[str, set[str]] = {}
        for achievement in index.events:
            passage = achievement.test.passage
            if isinstance(passage, PiecePassage):
                assembly = passage.within.id
                self.entries.setdefault(unwrap(passage.entry).id, set()).add(assembly)
                self.detectors.setdefault(unwrap(passage.detector).id, set()).add(assembly)
        self.recent: dict[str, dict[tuple[str, object, int], Entry]] = {}

    def _has_stage(self, of: str, place: str, assembly: str, opposite: dict[str, set[str]]) -> bool:
        """Recognize this stage unless a more specific place has the other role in the same assembly."""
        ancestry = self.wholes[of]
        return place in ancestry and not any(
            other != place and place in self.wholes[other] and assembly in opposite[other]
            for other in ancestry & opposite.keys()
        )

    def observe(self, event: Event, world: World) -> None:
        """Track entry crossings. A report linked to an earlier entry is a detector report."""
        if event.piece is None or event.entry is not None:
            return
        places = self.wholes[event.of] & self.entries.keys()
        if not places:
            return
        entries = self.recent.setdefault(event.piece, {})
        assemblies = {assembly for place in places for assembly in self.entries[place]
                      if self._has_stage(event.of, place, assembly, self.detectors)}
        for assembly in assemblies:
            key = (assembly, event.alliance, event.copy)
            if world.copy_exists(*key) is not True:
                continue
            previous = entries.get(key)
            if previous is None or event.at > previous.event.at:
                entries[key] = Entry(event, event.direction is CrossingDirection.FORWARD)
            elif event.direction is not CrossingDirection.FORWARD or event.of != previous.event.of:
                previous.open = False

    def earlier(self, passage: PiecePassage, event: Event, world: World) -> Entry | V:
        """The linked earlier observation, or why this detector report cannot complete that passage."""
        assembly_id = passage.within.id
        if (event.direction is CrossingDirection.REVERSE or
                not self._has_stage(event.of, unwrap(passage.detector).id, assembly_id, self.entries)):
            return FALSE
        assembly = (assembly_id, event.alliance, event.copy)
        exists = world.copy_exists(*assembly)
        if exists is False:
            return FALSE
        if exists is None:
            return unknown("whether the entry and detector share an existing assembly copy")
        if event.piece is None or event.entry is None or event.direction is None:
            return unknown("the piece, its earlier entry or its direction at the detector crossing")
        of, _, _ = event.entry.key.split(" ")
        if (not self._has_stage(of, unwrap(passage.entry).id, assembly_id, self.detectors) or event.entry.at >= event.at
                or event.entry.key != key_text(of, event.alliance, event.copy)):
            return FALSE
        earlier = self.recent.get(event.piece, {}).get(assembly)
        if earlier is None:
            return unknown("an observed entry crossing of this piece at the reported place and time")
        witnessed = earlier.event
        start, finish = witnessed.piece_facts, event.piece_facts
        if (witnessed.at != event.entry.at or key_text(witnessed.of, witnessed.alliance, witnessed.copy) != event.entry.key
                or (start.kind, start.alliance) != (finish.kind, finish.alliance)
                or start.holder is not None or finish.holder is not None):
            return FALSE
        if earlier.event.direction is None:
            return unknown("the direction of the earlier entry crossing")
        return earlier if earlier.open else FALSE

    def settle(self, world: World) -> None:
        """After the tick's events, close attempts whose pieces were removed or held by a robot."""
        for piece in world.changed & self.recent.keys():
            facts = world.pieces.get(piece)
            for entry in self.recent[piece].values():
                old = entry.event.piece_facts
                if facts is None or facts.holder is not None or (facts.kind, facts.alliance) != (old.kind, old.alliance):
                    entry.open = False
