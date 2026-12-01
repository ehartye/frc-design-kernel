"""--describe and --embed: figure descriptions written by an agent who looked at each image.

--describe lists the figures that still need a description and writes an entry for each into
OUT_DIR/figures.json, bound to the sha256 of the PNG to look at (see descriptions.py); a description
bound to an earlier image, or written without a binding, is moved to `previous_description`. --embed
writes every description that is bound to the current image into manual.md.
"""
import os
import sys

from . import descriptions
from .audit import load
from .mdparse import parse


def _current(out_dir, record):
    """{figure id: sha256 of its PNG now}; a missing PNG stops the step."""
    out = {}
    for f in record["figures"]:
        path = os.path.join(out_dir, f["file"])
        if not os.path.isfile(path):
            raise SystemExit(f"error: {path} does not exist; convert again")
        out[f["id"]] = descriptions.png_sha256(path)
    return out


def _read(out_dir):
    try:
        return descriptions.read(out_dir)
    except descriptions.DescriptionsError as e:
        raise SystemExit(f"error: {e}") from e


def describe_main(out_dir):
    md, record = load(out_dir)
    shas = _current(out_dir, record)
    in_md = {f["file"]: f["description"] for f in parse(md).figures}
    data = _read(out_dir)
    todo = []
    for f in record["figures"]:
        sha, entry = shas[f["id"]], data.get(f["id"])
        text, why = descriptions.status(entry, sha, f["labels"])
        if text is not None and descriptions.clean(in_md.get(f["file"])) == text:
            continue
        if isinstance(entry, str) or (isinstance(entry, dict) and entry["image_sha256"] != sha):
            old = entry if isinstance(entry, str) else entry.get("description", "")
            entry = {"image_sha256": sha, "description": ""}
            if descriptions.clean(old):
                entry["previous_description"] = descriptions.clean(old)
        elif entry is None:
            entry = {"image_sha256": sha, "description": ""}
        data[f["id"]] = entry
        todo.append((f, why if text is None else "described in figures.json; run --embed"))
    descriptions.write(out_dir, data)
    if not todo:
        print(f"all {len(record['figures'])} figures have a description in manual.md")
        return 0
    print(f"{len(todo)} of {len(record['figures'])} figures need a description. Look at each image and write "
          f"its description into {os.path.join(out_dir, descriptions.FIGURES_JSON)} under the figure id "
          f"(\"description\"; leave \"image_sha256\" as it is), then run --embed.")
    for f, why in todo:
        print(f"- {f['id']}  {f['file']}  page {f['page']}  {f['kind']}  caption: {f['caption'] or '-'}  ({why})")
        if f["labels"]:
            labels = "; ".join(f["labels"])[:300] if f["kind"] != "equation" else \
                "(equation; its glyphs are listed in conversion.json)"
            print(f"    labels: {labels}")
        prev = data[f["id"]].get("previous_description")
        if prev:
            print(f"    previous description (for an earlier image; check it against this one): {prev[:100]}")
    return 0


def embed_main(out_dir):
    md, record = load(out_dir)
    shas = _current(out_dir, record)
    figures = [dict(f, png_sha256=shas[f["id"]]) for f in record["figures"]]
    md, embedded, problems = descriptions.embed(md, figures, _read(out_dir))
    with open(os.path.join(out_dir, "manual.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(md)
    print(f"embedded {embedded} description(s) into manual.md")
    if problems:
        files = {f["id"]: f["file"] for f in record["figures"]}
        print(f"{len(problems)} figure(s) still without a valid description:", file=sys.stderr)
        for fid, why in problems:
            print(f"  - {fid} ({files[fid]}): {why}", file=sys.stderr)
        return 1
    return 0
