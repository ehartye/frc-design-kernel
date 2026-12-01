"""Which kind of quantity each measure takes, and which measures are taken from a reference."""

from .quantities import (Angle, Capacitance, Charge, Count, Current, DataRate, Density, Duration, Energy, Flow,
                         Frequency, IdNumber, Length, Mass, Money, Power, Pressure, Quantity, Resistance, Version,
                         Voltage, WireGauge)
from .vocab import Measure

MEASURE_QUANTITY: dict[Measure, type[Quantity]] = {
    **{m: Length for m in (Measure.WIDTH, Measure.DEPTH, Measure.HEIGHT, Measure.LENGTH, Measure.DIAMETER, Measure.TRAVEL,
                           Measure.THICKNESS, Measure.TOP_ABOVE, Measure.BOTTOM_ABOVE, Measure.DISTANCE,
                           Measure.HORIZONTAL_DISTANCE, Measure.CENTER_DISTANCE, Measure.SPACING, Measure.GAP, Measure.PERIMETER,
                           Measure.EXTENSION)},
    Measure.MASS: Mass, Measure.DENSITY: Density, Measure.ANGLE: Angle, Measure.ANGULAR_SPACING: Angle,
    Measure.PRESSURE: Pressure, Measure.CURRENT: Current, Measure.VOLTAGE: Voltage, Measure.RESISTANCE: Resistance,
    Measure.CAPACITANCE: Capacitance, Measure.POWER: Power, Measure.OUTPUT_POWER: Power, Measure.ENERGY: Energy, Measure.CHARGE: Charge,
    Measure.FLOW: Flow, Measure.DATA_RATE: DataRate, Measure.FREQUENCY: Frequency, Measure.WIRE_GAUGE: WireGauge,
    Measure.COST: Money, Measure.COUNT: Count, Measure.HOLDS: Count, Measure.OCCURRENCES: Count,
    Measure.DURATION: Duration, Measure.GRACE: Duration, Measure.TIME_BETWEEN: Duration, Measure.VERSION: Version,
    Measure.ID_NUMBER: IdNumber,
}

def groups_made(size: int, counted: int | None = None, copies: tuple[int, ...] = ()) -> int:
    """How many groups of `size` items can be made, each item in one group only: from a number of items (SETS),
    or, from the numbers of the copies along a line that are in the state, from runs of neighbours (RUNS: each
    unbroken run of n neighbouring copies makes n // size)."""
    if counted is not None:
        return counted // size
    total, run, last = 0, 0, None
    for n in sorted(set(copies)):
        run = run + 1 if last is not None and n == last + 1 else 1
        last = n
        if run == size:
            total, run = total + 1, 0
            last = n
    return total


NEEDS_REFERENCE = frozenset({Measure.TOP_ABOVE, Measure.BOTTOM_ABOVE, Measure.DISTANCE, Measure.HORIZONTAL_DISTANCE,
                             Measure.CENTER_DISTANCE, Measure.EXTENSION})
