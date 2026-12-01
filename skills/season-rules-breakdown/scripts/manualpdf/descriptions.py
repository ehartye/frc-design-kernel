"""OUT_DIR/figures.json: figure descriptions, each bound to the image it describes.

    {"p35-1": {"image_sha256": "<sha256 of figures/p35-1.png>", "description": "..."}, ...}

`--describe` writes the entry (with the sha256 of the PNG the agent is asked to look at) and the agent
fills in `description`. A description is used (embedded into manual.md, by conversion and by --embed)
only while the PNG's sha256 is the one it is bound to; a changed image makes it pending again, and the
old text is kept as `previous_description` for the agent who looks at the new image.
"""
import hashlib
import json
import os
import re

from .markdown import DESCRIPTION_PREFIX, PENDING
from .mdparse import FIGURE

FIGURES_JSON = "figures.json"
_SHA = re.compile(r"^[0-9a-f]{64}$")
_KEYS = {"image_sha256", "description", "previous_description"}
PLACEHOLDERS = {"", "pending", "todo", "tbd", "n/a", "na", "none", "image", "figure", "description", "...", "-"}


class DescriptionsError(Exception):
    """figures.json cannot be read as specified."""


def png_sha256(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def clean(text):
    return re.sub(r"\s+", " ", text or "").strip()


def is_real_description(desc, labels):
    if desc is None:
        return False, "no description line"
    d = desc.strip()
    if d.upper().startswith(PENDING):
        return False, "description is still PENDING"
    if d.lower().strip(" .") in PLACEHOLDERS:
        return False, "description is a placeholder, not a description"
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", d) if len(s.strip()) > 3]
    if len(sentences) >= 2:
        return True, ""
    norm = re.sub(r"\s+", " ", d).lower()
    if labels and all(re.sub(r"\s+", " ", lab).lower() in norm for lab in labels):
        return True, ""
    return False, "description needs at least two sentences, or must name every label of the figure"


def read(out_dir):
    """{figure id: entry} from figures.json ({} when there is none). An entry is a dict as specified, or
    a plain string (a description written without a binding: never used). Raises DescriptionsError."""
    path = os.path.join(out_dir, FIGURES_JSON)
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError) as e:
        raise DescriptionsError(f"{path} is not valid JSON: {e}") from e
    if not isinstance(data, dict):
        raise DescriptionsError(f"{path} must be a JSON object mapping figure id to an entry")
    for fid, entry in data.items():
        if isinstance(entry, str):
            continue
        if not isinstance(entry, dict) or not set(entry) <= _KEYS or \
                not isinstance(entry.get("image_sha256"), str) or not _SHA.match(entry["image_sha256"]) or \
                not all(isinstance(entry.get(k, ""), str) for k in ("description", "previous_description")):
            raise DescriptionsError(f"{path}: entry {fid!r} must be {{\"image_sha256\": <64 hex>, "
                                    f"\"description\": <text>}} (written by --describe)")
    return data


def write(out_dir, data):
    with open(os.path.join(out_dir, FIGURES_JSON), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1, sort_keys=True)
        fh.write("\n")


def status(entry, sha, labels):
    """(description to use or None, why not). Used only when bound to this image and real."""
    if entry is None:
        return None, "no entry in figures.json yet (run --describe)"
    if isinstance(entry, str):
        return None, "the entry in figures.json is not bound to an image (run --describe, look at the image)"
    if entry["image_sha256"] != sha:
        return None, "the image changed since it was described (run --describe, look at the new image)"
    text = clean(entry.get("description"))
    if not text:
        return None, "no description in figures.json yet"
    ok, why = is_real_description(text, labels)
    return (text, "") if ok else (None, why)


def embed(md, figures, data):
    """manual.md text with every usable description embedded (others left as they are), the number
    embedded, and [(figure id, why not)] for the rest. `figures`: conversion.json figure records."""
    by_file = {f["file"]: f for f in figures}
    lines = md.split("\n")
    out, problems, embedded = [], [], 0
    i = 0
    while i < len(lines):
        out.append(lines[i])
        m = FIGURE.match(lines[i])
        if not m or m.group(2) not in by_file:
            i += 1
            continue
        fig = by_file[m.group(2)]
        j = i + 1
        while j < len(lines) and lines[j] == "":
            j += 1
        if j >= len(lines) or not lines[j].startswith(DESCRIPTION_PREFIX.rstrip()):
            problems.append((fig["id"], "manual.md has no description line after the image"))
            i += 1
            continue
        k = j + 1
        while k < len(lines) and lines[k].startswith(">"):
            k += 1
        text, why = status(data.get(fig["id"]), fig["png_sha256"], fig["labels"])
        if text is None:
            out += lines[i + 1:k]
            problems.append((fig["id"], why))
        else:
            out += lines[i + 1:j] + [DESCRIPTION_PREFIX + text]
            embedded += 1
        i = k
    return "\n".join(out), embedded, problems
