"""The guide a new season author reads first: it names every command and what `check` will ask for."""

import unittest

from game_model.cli import parser
from game_model.guide import GUIDE


class Guide(unittest.TestCase):
    def test_guide_names_every_command(self):
        """Catches a command the guide never mentions (answers, snapshot): an author or a project agent would not
        find it. Control: a word that is no command is not required."""
        known = set(next(a for a in parser()._actions if a.dest == "cmd").choices)
        missing = sorted(c for c in known if f"  {c} " not in GUIDE and f"`{c}" not in GUIDE)
        self.assertEqual(missing, [])
        self.assertNotIn("frobnicate", known)  # control

    def test_guide_says_what_check_asks_for(self):
        """Catches a guide silent on the needed facts (WP1 note 5): part roles, terms, NotStated, the needed facts
        and the one form per fact, the kernel's season data (--season) and the snapshot's format check. Control:
        words of the machinery that is gone are not found, so the search can fail."""
        for words in ("PartRole", "term", "NotStated", "explain Need", "one-form", "--season", "snapshot",
                      "MODEL_VERSION", "credit_event", "regenerate"):
            self.assertIn(words, GUIDE, words)
        self.assertNotIn("stays in the award's quote", GUIDE)  # the crediting event is now a field
        self.assertNotIn("--recut", GUIDE)  # control: the release machinery is gone


if __name__ == "__main__":
    unittest.main()
