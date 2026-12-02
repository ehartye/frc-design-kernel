"""Closed word lists that answers select by: the part a Thing plays, the event that credits a scoring, and the
level of an event."""

from .vocab import Word


class PartRole(Word):
    """The part a Thing plays on the robot, the same in every season, so a question can name the part without
    knowing a season's row ids or words ('the bumpers', not 'thing.bumper-set'). Thing.roles lists them; a
    query selects a Limit by the role its subject plays, its measure and its stage."""
    ROBOT = ("The robot as a whole. The Thing of kind ROBOT plays it without listing it, and so does a part of it "
             "that is the whole less some parts (Thing.leaves_out: 'the robot, excluding its bumpers'); no row "
             "lists it.")
    PERIMETER = ("The outline of the robot's frame, seen from above, that its other sizes are measured from: the "
                 "perimeter the rules define and bound (a frame perimeter or robot perimeter).")
    BUMPERS = "The bumpers: the padded assembly around the robot's perimeter that the rules size, place and weigh."
    BATTERY = ("The robot's main battery, or the battery assembly the rules name with it (its leads and its half of "
               "the connector), when a rule weighs or leaves it out.")
    BATTERY_CONNECTOR = ("The half of the main battery connector fitted to the battery's leads, when the rules name "
                         "it apart from the battery (a mass limit leaves it out with the battery).")
    LOCATION_TAG = "A tag or tracking device the event gives each robot to carry, which a mass limit may leave out."
    OPERATOR_CONSOLE = ("The equipment the drive team controls the robot from, when a rule weighs or leaves it out "
                        "with the robot.")


class CreditEvent(Word):
    """What credits an occurrence to a period (Award.credit_event): the moment the sources count it at. The match
    log lists each occurrence under the period this puts it in; `score` and the referee read it."""
    SENSED = ("When the field's sensor registers it: a piece passing through an opening and its sensor array is "
              "credited to the period its passage through the sensor falls in, wherever the robot released it.")
    ENTERED = ("When the piece enters the target, as officials see it ('scored if it enters from above'), with no "
               "sensor named.")
    REACHED = ("A state credited to the period in which it was first reached and paid if it still holds at its "
               "check ('scored in the opening' keeps the opening's value; points are lost if it is undone, and "
               "restored if it is reached again); a state counted at any moment of its period is never undone.")
    CHECKED = ("A state credited to the period whose check finds it: assessed at a moment after the period ends "
               "('at the end of the match, or once every robot has come to rest'), whenever it was reached.")


class EventLevel(Word):
    """The level of an event in the competition program, the same words in every season, so the answers name a
    kind of event (EventKind.level) without the author's label or a name the manual prints in mixed case. Settled
    from the manuals read so far, which give values per level: the events a team plays first, the championship of
    a district, and the championship every route leads to."""
    REGIONAL_OR_DISTRICT_EVENT = ("A first-level event a team enters during the season: a regional event or a "
                                  "district event, which the manuals print together ('Regional & District level "
                                  "events'), and the rest of the events when the sources set the two championships "
                                  "apart ('events other than the championships').")
    DISTRICT_CHAMPIONSHIP = ("The championship that ends a district's season, which district teams reach by points "
                             "earned at their district events.")
    FIRST_CHAMPIONSHIP = ("The program's own championship at the end of the season, which teams qualify for from "
                          "every other level.")
