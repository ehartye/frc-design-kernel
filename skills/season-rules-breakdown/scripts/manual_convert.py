"""Convert a FIRST Robotics Competition game manual PDF to Markdown, with figures and a strict audit.

usage:
  python manual_convert.py MANUAL.pdf OUT_DIR    convert (writes manual.md, figures/, conversion.json, audit/)
  python manual_convert.py --describe OUT_DIR    list the figures that still need a description
  python manual_convert.py --embed OUT_DIR       write the descriptions from OUT_DIR/figures.json into manual.md
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from manualpdf import preflight  # noqa: E402


def main(argv):
    preflight.require()
    from manualpdf import cli
    return cli.convert_main(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
