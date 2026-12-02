"""One thing wrong in a season, as the cross-row checks report it."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Problem:
    """One thing wrong in a season."""
    check: str
    row: str
    message: str

    def __str__(self) -> str:
        return f"[{self.check}] {self.row}: {self.message}"
