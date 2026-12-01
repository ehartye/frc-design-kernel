"""Exact amounts with units.

Every amount is stored as an exact fraction in one base unit per kind.
You may write it in any unit the kind knows, for example Length(52, "in").
The unit you wrote is kept for display only. Math always uses the base unit.
Kinds never mix: adding a Length to a Mass raises TypeError.
"""

from decimal import Decimal, localcontext
from fractions import Fraction
from typing import ClassVar, Self

Number = int | Fraction


def _exact(x: object, kind: str) -> Fraction:
    """Turn an int or Fraction into a Fraction. Refuse text, floats and bools."""
    if type(x) is bool or not isinstance(x, (int, Fraction)):
        raise TypeError(f"{kind} takes an int or Fraction, not {type(x).__name__} {x!r}")
    return Fraction(x)


def show_number(x: Fraction) -> str:
    """Write an exact number plainly: 52, 1.3208, or 13/3 (~4.333)."""
    if x.denominator == 1:
        return str(x.numerator)
    d = x.denominator
    for p in (2, 5):
        while d % p == 0:
            d //= p
    if d == 1:
        with localcontext() as ctx:
            ctx.prec = 60
            text = format(Decimal(x.numerator) / Decimal(x.denominator), "f")
        return text.rstrip("0").rstrip(".")
    return f"{x.numerator}/{x.denominator} (~{float(x):.4g})"


class Quantity:
    """An exact amount of one kind of quantity, kept in the kind's base unit."""

    kind: ClassVar[str] = "quantity"
    meaning: ClassVar[str] = "An exact amount."
    base: ClassVar[str] = ""
    units: ClassVar[dict[str, Fraction]] = {}
    whole: ClassVar[bool] = False
    __slots__ = ("si", "shown")

    def __init__(self, amount: Number, unit: str | None = None) -> None:
        unit = self.base if unit is None else unit
        if not isinstance(unit, str) or unit not in self.units:
            known = ", ".join(self.units)
            raise ValueError(f"{type(self).__name__} does not know unit {unit!r}. Known units: {known}")
        si = _exact(amount, type(self).__name__) * self.units[unit]
        if self.whole and si.denominator != 1:
            raise ValueError(f"{type(self).__name__} must be a whole number, not {si}")
        object.__setattr__(self, "si", si)
        object.__setattr__(self, "shown", unit)

    def __setattr__(self, name: str, value: object) -> None:
        raise AttributeError(f"{type(self).__name__} is frozen")

    @classmethod
    def from_si(cls, si: Number, shown: str | None = None) -> Self:
        """Make an amount from its base-unit value, shown in `shown` (default the base unit)."""
        q = cls(_exact(si, cls.__name__))
        if shown is not None:
            if shown not in cls.units:
                raise ValueError(f"{cls.__name__} does not know unit {shown!r}")
            object.__setattr__(q, "shown", shown)
        return q

    def value_in(self, unit: str) -> Fraction:
        """The exact amount in another unit of the same kind."""
        if unit not in self.units:
            raise ValueError(f"{type(self).__name__} does not know unit {unit!r}")
        return self.si / self.units[unit]

    def __float__(self) -> float:
        return float(self.si)

    def _same(self, other: object) -> bool:
        return type(other) is type(self)

    def _pick_unit(self, other: "Quantity") -> str:
        a, b = self.units[self.shown], other.units[other.shown]
        return self.shown if a <= b else other.shown

    def __add__(self, other: object):
        if not self._same(other):
            return NotImplemented
        return type(self).from_si(self.si + other.si, self._pick_unit(other))

    def __sub__(self, other: object):
        if not self._same(other):
            return NotImplemented
        return type(self).from_si(self.si - other.si, self._pick_unit(other))

    def __mul__(self, k: object):
        if type(k) is bool or not isinstance(k, (int, Fraction)):
            return NotImplemented
        return type(self).from_si(self.si * k, self.shown)

    __rmul__ = __mul__

    def __truediv__(self, other: object):
        if self._same(other):
            return self.si / other.si
        if type(other) is not bool and isinstance(other, (int, Fraction)):
            return type(self).from_si(self.si / other, self.shown)
        return NotImplemented

    def __neg__(self):
        return type(self).from_si(-self.si, self.shown)

    def __abs__(self):
        return type(self).from_si(abs(self.si), self.shown)

    def _cmp(self, other: object) -> Fraction:
        if not self._same(other):
            raise TypeError(f"cannot compare {type(self).__name__} with {type(other).__name__}")
        return self.si - other.si

    def __lt__(self, o): return self._cmp(o) < 0
    def __le__(self, o): return self._cmp(o) <= 0
    def __gt__(self, o): return self._cmp(o) > 0
    def __ge__(self, o): return self._cmp(o) >= 0

    def __eq__(self, other: object) -> bool:
        return self._same(other) and self.si == other.si

    def __hash__(self) -> int:
        return hash((type(self).__name__, self.si))

    def __repr__(self) -> str:
        own = f"{show_number(self.value_in(self.shown))} {self.shown}"
        if self.shown == self.base:
            return own
        return f"{own} (= {show_number(self.si)} {self.base})"


_INCH = Fraction(127, 5000)
_FOOT = _INCH * 12
_POUND_FORCE_NEWTONS = Fraction("4.4482216152605")


class Length(Quantity):
    kind = "length"
    meaning = "A distance or size. Base unit metre (m)."
    base = "m"
    units = {"m": Fraction(1), "cm": Fraction(1, 100), "mm": Fraction(1, 1000), "in": _INCH, "ft": _FOOT}


class Mass(Quantity):
    kind = "mass"
    meaning = "How heavy something is. Base unit kilogram (kg). The manuals say 'weight' for this."
    base = "kg"
    units = {"kg": Fraction(1), "g": Fraction(1, 1000), "lb": Fraction(45359237, 10**8),
             "oz": Fraction(45359237, 16 * 10**8)}


class Duration(Quantity):
    kind = "duration"
    meaning = "A length of time. Base unit second (s)."
    base = "s"
    units = {"s": Fraction(1), "min": Fraction(60), "h": Fraction(3600)}


class Instant(Quantity):
    kind = "instant"
    meaning = ("A moment on the match clock: seconds after the match starts, counting any pause. "
               "Moments do not add. A moment minus a moment is a Duration.")
    base = "s"
    units = {"s": Fraction(1), "min": Fraction(60)}

    def __add__(self, other: object):
        if type(other) is Duration:
            return Instant.from_si(self.si + other.si)
        return NotImplemented

    __radd__ = __add__

    def __sub__(self, other: object):
        if type(other) is Instant:
            return Duration.from_si(self.si - other.si)
        if type(other) is Duration:
            return Instant.from_si(self.si - other.si)
        return NotImplemented

    def __mul__(self, k: object):
        return NotImplemented

    __rmul__ = __mul__

    def __truediv__(self, other: object):
        return NotImplemented


class Angle(Quantity):
    kind = "angle"
    meaning = "An angle. Base unit degree (deg)."
    base = "deg"
    units = {"deg": Fraction(1)}


class Density(Quantity):
    kind = "density"
    meaning = ("Mass per volume of a material, such as a foam. Base unit kilogram per cubic metre (kg/m3); "
               "1 lb/ft3 is about 16.02 kg/m3.")
    base = "kg/m3"
    units = {"kg/m3": Fraction(1), "g/cm3": Fraction(1000), "lb/ft3": Fraction(45359237, 10**8) / _FOOT**3}


class Pressure(Quantity):
    kind = "pressure"
    meaning = "Gas pressure above the air around it (gauge pressure). Base unit pascal (Pa)."
    base = "Pa"
    units = {"Pa": Fraction(1), "kPa": Fraction(1000), "psi": _POUND_FORCE_NEWTONS / (_INCH * _INCH)}


class Current(Quantity):
    kind = "electric current"
    meaning = "Electric current. Base unit ampere (A)."
    base = "A"
    units = {"A": Fraction(1), "mA": Fraction(1, 1000)}


class Voltage(Quantity):
    kind = "voltage"
    meaning = "Electric voltage. Base unit volt (V)."
    base = "V"
    units = {"V": Fraction(1)}


class Resistance(Quantity):
    kind = "electrical resistance"
    meaning = "Electrical resistance. Base unit ohm (ohm); 1 kohm = 1000 ohm."
    base = "ohm"
    units = {"ohm": Fraction(1), "kohm": Fraction(1000), "Mohm": Fraction(10**6)}


class Capacitance(Quantity):
    kind = "capacitance"
    meaning = "Electrical capacitance. Base unit farad (F); 1 uF (microfarad) = 1/1,000,000 F."
    base = "F"
    units = {"F": Fraction(1), "uF": Fraction(1, 10**6), "nF": Fraction(1, 10**9), "pF": Fraction(1, 10**12)}


class Power(Quantity):
    kind = "power"
    meaning = "Rate of using energy. Base unit watt (W)."
    base = "W"
    units = {"W": Fraction(1)}


class Energy(Quantity):
    kind = "energy"
    meaning = "Stored energy. Base unit joule (J). 1 watt-hour (Wh) = 3600 J."
    base = "J"
    units = {"J": Fraction(1), "Wh": Fraction(3600)}


class Charge(Quantity):
    kind = "electric charge"
    meaning = "Battery capacity as charge. Base unit coulomb (C). 1 amp-hour (Ah) = 3600 C."
    base = "C"
    units = {"C": Fraction(1), "Ah": Fraction(3600), "mAh": Fraction(18, 5)}


class Flow(Quantity):
    kind = "volume flow"
    meaning = ("Volume of air moved per second. Base unit cubic metre per second (m3/s). 'scfm' (standard cubic "
               "feet per minute) is converted like cfm, as the manuals' own metric figures do.")
    base = "m3/s"
    units = {"m3/s": Fraction(1), "cm3/s": Fraction(1, 10**6), "cfm": _FOOT**3 / 60, "scfm": _FOOT**3 / 60}


class DataRate(Quantity):
    kind = "data rate"
    meaning = "How much data moves per second. Base unit bit per second (bit/s); 1 Mbit/s = 1,000,000 bit/s."
    base = "bit/s"
    units = {"bit/s": Fraction(1), "kbit/s": Fraction(1000), "Mbit/s": Fraction(10**6)}


class Frequency(Quantity):
    kind = "frequency"
    meaning = ("How often something repeats ('blinks at most 4 times a second'). Base unit hertz (Hz), once per "
               "second; 'per min' is 1/60 Hz.")
    base = "Hz"
    units = {"Hz": Fraction(1), "per s": Fraction(1), "per min": Fraction(1, 60), "kHz": Fraction(1000)}


class WireGauge(Quantity):
    kind = "wire gauge"
    meaning = ("Wire size as an American Wire Gauge number (AWG). A SMALLER number is a THICKER wire, so "
               "'6 AWG or larger' is a Limit with most 6 AWG. Gauges compare, and subtract to a margin in gauge "
               "steps, but do not add or scale.")
    base = "AWG"
    units = {"AWG": Fraction(1)}
    whole = True

    def __add__(self, other: object):
        return NotImplemented

    __mul__ = __rmul__ = __truediv__ = __add__


class Version(Quantity):
    kind = "version"
    meaning = ("A software or firmware version, or a hardware revision: the numbers its maker prints, in order "
               "(letters and separators dropped), compared number by number. "
               "Write them in order: 'v7.2' is Version(7, 2) and 'build 4_v3.1' is Version(4, 3, 1); 7.2 equals "
               "7.2.0. At most 4 numbers, each after the first below 1000. Versions compare but do not add, "
               "subtract or scale. Base unit 'version': si packs the numbers as first + second/1000 + "
               "third/1000^2 + fourth/1000^3, so plain numbers order versions the same way.")
    base = "version"
    units = {"version": Fraction(1)}
    STEP = 1000

    def __init__(self, *parts: int) -> None:
        if any(type(p) is not int for p in parts):
            raise TypeError(f"Version takes whole numbers in order, such as Version(4, 2), not {parts!r}")
        if not 1 <= len(parts) <= 4 or any(p < 0 for p in parts) or any(p >= self.STEP for p in parts[1:]):
            raise ValueError(f"Version takes 1-4 whole numbers (each after the first below {self.STEP}), "
                             f"not {parts!r}")
        si = sum(Fraction(p, self.STEP ** i) for i, p in enumerate(parts))
        object.__setattr__(self, "si", si)
        object.__setattr__(self, "shown", self.base)

    @classmethod
    def from_si(cls, si: Number, shown: str | None = None) -> "Version":
        """A version from its packed base-unit value."""
        x, parts = _exact(si, cls.__name__), []
        for _ in range(4):
            parts.append(x.numerator // x.denominator)
            x = (x - parts[-1]) * cls.STEP
        if x:
            raise ValueError(f"Version: {si} is not a packed version number")
        return cls(*parts)

    @property
    def parts(self) -> tuple[int, ...]:
        """The version's numbers, in order, without trailing zeros."""
        x, out = self.si, []
        for _ in range(4):
            out.append(x.numerator // x.denominator)
            x = (x - out[-1]) * self.STEP
        while len(out) > 1 and out[-1] == 0:
            out.pop()
        return tuple(out)

    def __add__(self, other: object):
        return NotImplemented

    __radd__ = __sub__ = __rsub__ = __mul__ = __rmul__ = __truediv__ = __add__

    def __neg__(self):
        raise TypeError("versions do not negate")

    __abs__ = __neg__

    def __repr__(self) -> str:
        return "version " + ".".join(str(p) for p in self.parts)


class IdNumber(Quantity):
    kind = "id number"
    meaning = ("An official number that names something, such as a network port or a channel: IdNumber(1100). "
               "ID numbers compare (so a range of allowed numbers is a bound) but do not add, subtract or scale. "
               "Base unit 'no.'.")
    base = "no."
    units = {"no.": Fraction(1)}
    whole = True

    def __add__(self, other: object):
        return NotImplemented

    __radd__ = __sub__ = __rsub__ = __mul__ = __rmul__ = __truediv__ = __add__

    def __neg__(self):
        raise TypeError("ID numbers do not negate")

    __abs__ = __neg__


class Money(Quantity):
    kind = "money"
    meaning = "A price. Base unit US dollar (USD)."
    base = "USD"
    units = {"USD": Fraction(1)}


class Count(Quantity):
    kind = "count"
    meaning = "How many things. A whole number of items."
    base = "items"
    units = {"items": Fraction(1)}
    whole = True


class Points(Quantity):
    kind = "match points"
    meaning = "Match points: they add to an alliance's match score. Never mixed with ranking points."
    base = "match points"
    units = {"match points": Fraction(1)}
    whole = True


class RankingPoints(Quantity):
    kind = "ranking points"
    meaning = ("Ranking credit: it adds to the measure used to rank teams in qualification matches. "
               "Never mixed with match points.")
    base = "ranking points"
    units = {"ranking points": Fraction(1)}
    whole = True


class OtherCredit(Quantity):
    kind = "other credit"
    meaning = ("A credit of a third kind that the sources name and keep apart from match points and ranking points, "
               "earned by each team of an alliance (an assist credit that the event's ranking sorts by). Never "
               "mixed with match points or ranking points. A season has at most one such kind; its Awards' labels "
               "and sources name it.")
    base = "credits"
    units = {"credits": Fraction(1)}
    whole = True


QUANTITY_TYPES: tuple[type[Quantity], ...] = (
    Length, Mass, Duration, Instant, Angle, Density, Pressure, Current, Voltage, Resistance, Capacitance, Power,
    Energy, Charge, Flow, DataRate, Frequency, WireGauge, Version, IdNumber, Money, Count, Points, RankingPoints,
    OtherCredit,
)
