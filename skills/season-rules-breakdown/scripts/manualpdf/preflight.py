"""Exact library versions. The converter and the audit refuse to run on anything else.

pdfplumber (with pdfminer.six) reads characters, fonts, colours, rectangles, images and the tag tree;
pypdfium2 renders pages and regions; Pillow writes the PNG files. All four are permissively licensed
(MIT, MIT, Apache-2.0/BSD-3, MIT-CMU).
"""
import sys
from importlib import metadata

REQUIRED = {
    "pdfplumber": "0.11.11",
    "pdfminer.six": "20260107",
    "pypdfium2": "5.15.2",
    "pillow": "13.0.0",
}
PYTHON = (3, 14)


def install_command():
    pins = " ".join(f"{name}=={version}" for name, version in REQUIRED.items())
    return f"python -m pip install {pins}"


def problems():
    """Every mismatch between the installed libraries and REQUIRED, as readable lines."""
    found = []
    if sys.version_info[:2] != PYTHON:
        found.append(f"Python {'.'.join(map(str, PYTHON))} is required, this is {sys.version.split()[0]}")
    for name, want in REQUIRED.items():
        try:
            have = metadata.version(name)
        except metadata.PackageNotFoundError:
            found.append(f"{name} is not installed (need {want})")
            continue
        if have != want:
            found.append(f"{name} is {have}, need exactly {want}")
    return found


def versions():
    return {name: metadata.version(name) for name in REQUIRED}


def require():
    """Stops the process with the exact install command unless every library is present at its pinned version."""
    found = problems()
    if found:
        lines = ["preflight failed: the manual converter needs exact library versions."]
        lines += [f"  - {p}" for p in found]
        lines.append(f"install them with:\n  {install_command()}")
        print("\n".join(lines), file=sys.stderr)
        sys.exit(2)
