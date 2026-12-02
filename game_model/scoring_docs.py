"""Long meanings of Award fields, kept apart so scoring.py stays small. The words are the fields' meanings."""

DURING_DOC = (
    "Periods (phases, or windows the sources give values for) an occurrence must be credited to for this "
    "value. The sources say how occurrences are credited (when they happened, when a sensor saw them, or the "
    "period a state was reached in); the match log lists each under its credit period. A pause or grace "
    "time is not a credit period unless the sources give it its own value: a grace is CountedUntil.until "
    "or CheckedAt.reached_by. When the sources list a value under one period only, every occurrence is "
    "credited to it. Empty for thresholds and results, which belong to the whole match.")
"""Award.during."""

EACH_BEYOND_DOC = (
    "For a state defined by a count (its Observed.conditions hold exactly one Measured COUNT): the value is "
    "earned once for each counted item beyond this many, in each occurrence ('2 points for every robot past "
    "the first on a bar', the state 'more than 1 robot on one bar': Count(1), so 2 robots earn it once and 3 "
    "twice). "
    "A match log then says how many were counted (Happened.counted). Blank.NOT_APPLICABLE (the default): "
    "once per occurrence.")
"""Award.each_beyond."""

CREDIT_EVENT_DOC = (
    "What credits an occurrence to one of `during` (`explain CreditEvent`), as the sources state it: the sensor "
    "registering a piece (SENSED), the piece entering the target (ENTERED), a state first reached and still holding "
    "at its check (REACHED), or a state found at its check (CHECKED). The match log lists each occurrence under the "
    "period this puts it in. Blank.NOT_APPLICABLE for thresholds and results (no `during`); Blank.NOT_STATED when "
    "the sources do not say; Blank.NOT_ENTERED (the default) until someone enters it.")
"""Award.credit_event."""
