"""Time-ordered tracking of typed Store capacity and stock during a refereed match."""

from .quantities import Count
from .referee_index import Index
from .stores import Store
from .vocab import Actor


class StoreBook:
    """Running item count per (Store, holder), gating fills at capacity and uses lacking stock."""

    def __init__(self, ix: Index) -> None:
        self.fills: dict[str, list[Store]] = {}
        self.uses: dict[str, list[tuple[Store, int]]] = {}
        self.stock: dict[tuple[str, str], int] = {}
        for store in ix.season.of_type(Store):
            for ach in store.fills:
                self.fills.setdefault(ach.id, []).append(store)
            for use in store.used_by:
                self.uses.setdefault(use.achievement.id, []).append((store, int(use.count.si)))

    @staticmethod
    def _holder(store: Store, alliance: str, robot: str | None) -> str | None:
        return alliance if store.holder is Actor.ALLIANCE else robot

    @staticmethod
    def _has_room(store: Store, count: int) -> bool:
        return not isinstance(store.most, Count) or count < int(store.most.si)

    def can_credit(self, ach_id: str, alliance: str, robot: str | None) -> bool:
        """Whether every store used has enough stock and at least one store filled has room."""
        for store, need in self.uses.get(ach_id, ()):
            holder = self._holder(store, alliance, robot)
            if holder is None or self.stock.get((store.id, holder), 0) < need:
                return False
        fill_stores = self.fills.get(ach_id)
        if fill_stores:
            return any(
                (holder := self._holder(store, alliance, robot)) is not None
                and self._has_room(store, self.stock.get((store.id, holder), 0))
                for store in fill_stores
            )
        return True

    def record_credit(self, ach_id: str, alliance: str, robot: str | None) -> None:
        """Apply an accepted credit's store uses and fills."""
        for store, need in self.uses.get(ach_id, ()):
            holder = self._holder(store, alliance, robot)
            if holder is not None:
                key = (store.id, holder)
                self.stock[key] = max(0, self.stock.get(key, 0) - need)
        for store in self.fills.get(ach_id, ()):
            holder = self._holder(store, alliance, robot)
            if holder is not None:
                key = (store.id, holder)
                cur = self.stock.get(key, 0)
                if self._has_room(store, cur):
                    self.stock[key] = cur + 1
