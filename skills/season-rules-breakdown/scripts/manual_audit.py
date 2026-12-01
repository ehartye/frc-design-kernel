"""Audit a converted FIRST game manual against its PDF.

usage: python manual_audit.py OUT_DIR MANUAL.pdf

Exit 0 only when every check passes and every agent step (figure descriptions, table verifications) is
done; exit 1 otherwise, with every failure listed. See ../references/manual-conversion.md.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from manualpdf import preflight  # noqa: E402


def main(argv):
    preflight.require()
    from manualpdf import cli
    return cli.audit_main(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
