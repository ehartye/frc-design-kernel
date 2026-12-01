"""What `score` checks on single log lines, and its count ceilings: the copy a line is in (a ceiling in each copy
of a target), lines credited to a period no award pays, and keeping the most valuable occurrences under a ceiling."""

from .ceilings import Cap
from .matchlog import Happened, LogError
from .scoring import Achievement, Award
from .vocab import Alliance, Blank, CapScope
from .quantities import Count


class LineCeilings:
    """Methods of the scorer (score._Scorer) for single lines and count ceilings. They read the scorer's season
    (`s`), log, and what it has read so far."""

    def _copy(self, a: Alliance, ach: Achievement, h: Happened, period: str | None, robot: int | None) -> None:
        """Happened.copy: given, within the copies, exactly for an achievement a ceiling in each copy covers."""
        cap = self.per_copy.get(ach.id)
        if cap is None or isinstance(h.copy, Blank):
            if cap is not None or not isinstance(h.copy, Blank):
                raise LogError(f"{ach.id}: " + (f"{cap.id} holds in each copy of {cap.each_copy_of.id}; give the copy "
                                                f"each line is in (Happened.copy)" if cap else
                                                "`copy` is only for an achievement a ceiling in each copy covers "
                                                "(Cap.each_copy_of)"))
            return
        most = cap.each_copy_of.copies
        if h.copy < 1 or (isinstance(most, Count) and h.copy > most.si):
            raise LogError(f"{ach.id}: copy {h.copy} of {cap.each_copy_of.id}, which has copies 1 to {most!r} per owner")
        self.copied.setdefault((a, ach.id), []).append((period, robot, h.count, h.copy))

    def _unpaid(self, a: Alliance, ach: Achievement, period: str | None) -> None:
        """A note for a line credited to a period that none of its achievement's awards pays at this match level."""
        awards = [aw for aw in self.s.of_type(Award) if aw.achievement is ach and aw.during]
        if period is None or not awards or any(self.log.level in aw.levels and period in {p.id for p in aw.during}
                                               for aw in awards):
            return
        paying = sorted({p.id for aw in awards if self.log.level in aw.levels for p in aw.during})
        self.store_notes[a].append(f"{ach.id} under {period}: no award pays it in that period at this match level "
                                   f"(its awards pay in {', '.join(paying) or 'none at this level'}), so it earns 0")

    def _apply_count_cap(self, a: Alliance, cap: Cap) -> None:
        units, each_copy = [], not isinstance(cap.each_copy_of, Blank)
        for aw in sorted(cap.over, key=lambda x: -x.value.si):
            if each_copy:
                found = [(aw.id, r, c) for r, c in self._copy_units(a, aw)]
                if found:
                    self._touch(aw)  # a gap or open dispute on an award it pays still withholds it
                units += found
                continue
            got = self.capped.get((a, aw.id))
            got = self.instances(a, aw) if got is None else got
            units += [(aw.id, r, None) for r, n in got for _ in range(n)]
        if units:
            self._touch(cap)
        limit, kept, used = cap.most.si, {}, {}
        for aw_id, r, c in units:
            scope = (r if cap.per is CapScope.EACH_ROBOT else None, c)
            used[scope] = used.get(scope, 0) + 1
            if used[scope] <= limit:
                kept.setdefault(aw_id, []).append((r, c))
        for aw in cap.over:
            got = kept.get(aw.id, [])
            self.capped[(a, aw.id)] = [(r, sum(1 for x, _ in got if x == r)) for r in dict.fromkeys(x for x, _ in got)]
            if each_copy:
                self.copy_kept[(a, aw.id)] = got
        for (r, c), n in used.items():
            if each_copy and n > limit:
                self.store_notes[a].append(f"{cap.id}: copy {c} of {cap.each_copy_of.id} holds {n}"
                                           + (f" for robot {r}" if r else "") + f"; {int(limit)} paid (Cap.each_copy_of)")

    def _copy_units(self, a: Alliance, award: Award) -> list[tuple[int | None, int]]:
        """(robot, copy) for each occurrence an award pays, by the log's copies; after an earlier ceiling in each
        copy, what it kept."""
        if (a, award.id) in self.copy_kept:
            return self.copy_kept[(a, award.id)]
        if self.log.level not in award.levels:
            return []
        wanted = {p.id for p in award.during}
        return [(r, c) for per, r, n, c in self.copied.get((a, award.achievement.id), []) if per in wanted
                for _ in range(n)]
