"""FIRST Robotics Competition game manual PDF to Markdown converter and audit.

Entry points are the two scripts next to this package: manual_convert.py and manual_audit.py.
Every module that touches a PDF library is imported only after preflight.require() has checked the
exact library versions (see preflight.py).
"""

CONVERTER_VERSION = "1.0.0"
