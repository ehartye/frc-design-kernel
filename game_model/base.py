"""The building blocks every season row uses: record classes, sources and ranges."""

import re
from dataclasses import dataclass, field
from datetime import date
from typing import dataclass_transform

from .quantities import Quantity
from .typecheck import FieldError, check_fields
from .vocab import Blank, Exactness
from .vocab_docs import Coverage, DocKind, SourceKind

ID_PATTERN = re.compile(r"^[a-z][a-z0-9_.\-]{0,79}$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
MADE: list[list] = []
"""While a season file runs (season.load_season_file), the rows it makes, so rows it does not keep can be noted."""


@dataclass_transform(kw_only_default=True, frozen_default=True, field_specifiers=(field,))
def record(cls):
    """Make `cls` a frozen, keyword-only record whose fields are checked when written."""
    return dataclass(frozen=True, slots=True, kw_only=True)(cls)


@record
class Checked:
    """Base of every record and value. Checks field types when it is made."""

    def __post_init__(self) -> None:
        check_fields(self)


@record
class Record(Checked):
    """A row in a season. It has a stable id and the official word for it."""
    id: str = field(doc="Stable identity of this row: unique in the season, never reused, never parsed. "
                        "Lowercase letters, digits, dot, dash or underscore, for example 'zone.start-area'.")
    label: str = field(doc="The official word or a short name for this row: one line, at most 100 characters; "
                           "the full words go in the quote of the Source it cites. For people and tracing only: no "
                           "calculation reads it. A label names a row; it never narrows what a rule applies to or "
                           "when it holds. If a qualifier would be only in a label ('still in its starting place', "
                           "'opposing', 'or later', 'who started in that area'), it belongs in a field: a state, a "
                           "side, a bound, a condition (`patterns label`).")

    def __post_init__(self) -> None:
        check_fields(self)
        if not ID_PATTERN.match(self.id):
            raise FieldError(f"{type(self).__name__} id {self.id!r}: use 1-80 lowercase letters, digits, "
                             f"dot, dash or underscore, starting with a letter")
        if not self.label.strip() or "\n" in self.label or len(self.label) > 100:
            raise FieldError(f"{type(self).__name__} {self.id!r} label: one line of 1-100 characters (this one has "
                             f"{len(self.label)}); shorten it to the official word or a short name and keep the "
                             f"full words in the cited Source's quote")
        term = getattr(self, "term", None)
        if isinstance(term, str) and (not term.strip() or "\n" in term or len(term) > 100):
            raise FieldError(f"{type(self).__name__} {self.id!r} term: the name the manual prints, one line of 1-100 "
                             f"characters, or a Blank (Blank.NOT_STATED when the manual names none)")
        if MADE:
            MADE[-1].append(self)


@record
class Document(Record):
    """An official document that facts come from: a manual, an update, an answer or a drawing."""
    kind: DocKind = field(doc="What sort of document it is. This sets its authority (see `explain Treatment`).")
    version: str = field(doc="The version or revision mark printed on the document, copied as written "
                             "(for example the range of section revision marks).")
    issued: date | Blank = field(doc="The issue date printed on the document, or Blank.NOT_STATED when it prints "
                                     "none. Never guess it from another date.")
    location: str | Blank = field(
        doc="Where the document is published, as one address with no spaces: the URL its publisher gives, or a "
            "path relative to the season's folder for a copy that has none. Blank.NOT_STATED when no address can be "
            "given; Blank.NOT_ENTERED (the default) until someone enters it.", default=Blank.NOT_ENTERED)
    sha256: str | Blank = field(
        doc="The SHA-256 digest of the exact file read (the published file, as downloaded), 64 lowercase hex "
            "digits, so a reader can tell that file from another edition. Blank.NOT_STATED when no file was read; "
            "Blank.NOT_ENTERED (the default) until someone enters it.", default=Blank.NOT_ENTERED)

    def __post_init__(self) -> None:
        Record.__post_init__(self)
        if isinstance(self.sha256, str) and not SHA256.match(self.sha256):
            raise FieldError(f"Document {self.id!r} sha256: 64 lowercase hex digits (the file's SHA-256), or a Blank")
        if isinstance(self.location, str) and (not self.location or any(c.isspace() for c in self.location)):
            raise FieldError(f"Document {self.id!r} location: one address (a URL or relative path) with no spaces, "
                             f"or a Blank")


@record
class Source(Record):
    """One citable place in a document: a numbered rule, a section, a table, a figure or a glossary entry.
    The label holds its headline or title. Every fact row points at one or more sources."""
    key: str = field(doc="The number or name the document prints for it, such as a rule number, "
                         "'6.4.1', 'Table 6-1' or the glossary word. Used to find it again; never parsed.")
    kind: SourceKind = field(doc="What sort of place in the document this is.")
    document: Document = field(doc="The document it is in.")
    page: int | Blank = field(doc="Page number printed in the document, or a Blank.")
    quote: str = field(doc="The official words, copied exactly. For people and tracing only: "
                           "no calculation reads it. Every number a program needs must also be in a row.")
    coverage: Coverage = field(doc="Whether the model holds this source's facts, or why not.")

    def __post_init__(self) -> None:
        Record.__post_init__(self)
        if not self.quote.strip():
            raise FieldError(f"Source {self.id!r}: quote must not be empty")


@record
class Fact(Record):
    """A row that states an official fact. It names the sources that state it."""
    sources: tuple[Source, ...] = field(doc="Where the official documents state this fact. At least one.")

    def __post_init__(self) -> None:
        Record.__post_init__(self)
        if not self.sources:
            raise FieldError(f"{type(self).__name__} {self.id!r}: name at least one source")


@record
class Named(Fact):
    """A fact row the manual may print a name for (its term), which identifies it across authors."""
    term: str | Blank = field(
        doc="The name the manual prints for it, as printed, one line. Only a defined term counts: one the glossary "
            "defines, or a capitalised name a section introduces or defines ('FRAME PERIMETER'). A name printed only "
            "inside a numbered rule, a capitalised run of defined words that no line introduces, and a mixed-case "
            "name (a product, a heading) are not terms. An award's term is its scoring table's row label. An "
            "achievement takes its defined term; failing that, when it is the only achievement its row's awards "
            "pay, that row's label; otherwise Blank.NOT_STATED. Two rows of one type never share a term (an award's "
            "term with its credit periods): it is how two authors' rows of one season are matched, where a rule "
            "number cannot tell them apart. Blank.NOT_STATED when the manual prints no name for it; "
            "Blank.NOT_ENTERED (the default) until someone enters it. For people and matching only: no calculation "
            "reads it.", default=Blank.NOT_ENTERED)


@record
class Band(Checked):
    """A stated amount with its spread: the nominal value and the least and most an item may be.
    All parts are the same kind of quantity. A missing part is a Blank, never zero."""
    nominal: Quantity | Blank = field(doc="The stated or design value, in the quantity's own unit.")
    least: Quantity | Blank = field(doc="The smallest value allowed or expected, or a Blank when the source gives none.")
    most: Quantity | Blank = field(doc="The largest value allowed or expected, or a Blank when the source gives none.")
    exactness: Exactness = field(doc="How exact the stated values are.")

    def __post_init__(self) -> None:
        check_fields(self)
        parts = [p for p in (self.least, self.nominal, self.most) if isinstance(p, Quantity)]
        if len({type(p) for p in parts}) > 1:
            raise FieldError(f"Band mixes kinds: {', '.join(type(p).__name__ for p in parts)}")
        if any(a > b for a, b in zip(parts, parts[1:])):
            raise FieldError(f"Band out of order: least {self.least!r}, nominal {self.nominal!r}, most {self.most!r}")

    def quantity_type(self) -> type | None:
        """The kind of quantity in this band, or None when every part is blank."""
        for p in (self.nominal, self.least, self.most):
            if isinstance(p, Quantity):
                return type(p)
        return None
