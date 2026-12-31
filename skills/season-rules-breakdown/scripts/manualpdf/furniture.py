"""Page furniture: running headers and footers, printed page numbers, decorative images.

Header and footer text is the text Word marks as an Artifact (not part of the document's tag tree) in
the top HEADER_BAND or bottom FOOTER_BAND of the page. Decorative images are images marked as Artifacts
(logos and page decorations). Both are removed from the Markdown and listed in conversion.json.
"""
import re

HEADER_BAND = 0.12
FOOTER_BAND = 0.10
_OF = re.compile(r"(\d+)\s+of\s+(\d+)\s*$")
_LAST = re.compile(r"(?:^|\s)(\d+|[ivxlcdm]+)\s*$", re.IGNORECASE)
_ROMAN = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100, "d": 500, "m": 1000}


def roman_value(s):
    total, prev = 0, 0
    for ch in reversed(s.lower()):
        v = _ROMAN[ch]
        total = total - v if v < prev else total + v
        prev = max(prev, v)
    return total


def in_band(page, top, bottom):
    cy = (top + bottom) / 2
    if cy < page.height * HEADER_BAND:
        return "header"
    if cy > page.height * (1 - FOOTER_BAND):
        return "footer"
    return None


def line_texts(glyphs):
    """Groups glyphs into printed lines (same baseline) and returns [(top, text)] top to bottom."""
    lines = []
    for g in sorted(glyphs, key=lambda g: (round(g.bottom), g.x0)):
        if lines and abs(lines[-1][0] - g.bottom) <= 2:
            lines[-1][1].append(g)
        else:
            lines.append([g.bottom, [g]])
    out = []
    for bottom, gs in lines:
        gs.sort(key=lambda g: g.x0)
        text = re.sub(r"\s+", " ", "".join(g.text for g in gs)).strip()
        out.append((round(min(g.top for g in gs), 2), text, gs))
    return out


def printed_number(footer_lines):
    """(label, value) of the page number printed in the footer, or (None, None)."""
    for _, text, _ in reversed(footer_lines):
        m = _OF.search(text)
        if m:
            return f"{m.group(1)} of {m.group(2)}", int(m.group(1))
    for _, text, _ in reversed(footer_lines):
        m = _LAST.search(text)
        if m:
            tok = m.group(1)
            if tok.isdigit():
                return tok, int(tok)
            return tok, roman_value(tok)
    return None, None


def collect(source, owned_mcs):
    """Marks header/footer glyphs (glyph.owner = 'furniture') and returns the page map entries and the
    list of removed decorative images. `owned_mcs` is the set of (page, mcid) the tag tree refers to."""
    pages, removed = [], []
    for page in source.pages:
        bands = {"header": [], "footer": []}
        for g in page.glyphs:
            if g.mcid is not None and (page.number, g.mcid) in owned_mcs:
                continue
            band = in_band(page, g.top, g.bottom)
            if band and g.tag == "Artifact":
                bands[band].append(g)
                g.owner = "furniture"
        header = line_texts(bands["header"])
        footer = line_texts(bands["footer"])
        label, value = printed_number(footer)
        pages.append({
            "page": page.number,
            "header_lines": [t for _, t, _ in header if t],
            "footer_lines": [t for _, t, _ in footer if t],
            "printed_number": label,
            "printed_value": value,
        })
        for s in page.shapes:
            if s.kind == "image" and s.tag == "Artifact":
                removed.append({"page": page.number, "kind": "image", "name": s.name,
                                "bbox": [round(s.x0, 2), round(s.top, 2), round(s.x1, 2), round(s.bottom, 2)],
                                "reason": "decorative (marked as an artifact, not part of the document structure)"})
    return pages, removed


def check_numbers(pages, page_count):
    """Compares each printed page number with the PDF page index. Returns (notes, failures).

    Explained cases: a page that prints no number (cover, blank) and a run of pages that is numbered
    with one constant offset from the PDF index (front matter numbered separately). Anything else fails."""
    notes, failures = [], []
    offsets, valid_offsets = {}, set()
    for p in pages:
        if p["printed_value"] is None:
            p["number_check"] = "no page number printed"
            continue
        off = p["page"] - p["printed_value"]
        offsets.setdefault(off, []).append(p["page"])
        p["number_check"] = "matches" if off == 0 else f"printed {p['printed_number']} (offset {off})"
    for off, members in sorted(offsets.items()):
        if off == 0:
            valid_offsets.add(0)
            continue
        lo, hi = min(members), max(members)
        consistent = len(members) >= 2 and all(
            pages[n - 1]["printed_value"] in (None, n - off) for n in range(lo, hi + 1))
        if consistent:
            valid_offsets.add(off)
            notes.append(f"pages {lo}-{hi} are numbered with a constant offset of {off} from the PDF index")
        else:
            for n in members:
                failures.append(f"page {n}: footer prints page number {pages[n - 1]['printed_number']}, "
                                f"which does not match PDF page {n} and is not part of a consistently offset run")
    stale_totals = {}
    for p in pages:
        if p["printed_value"] is not None and "of" in (p["printed_number"] or ""):
            total = int(p["printed_number"].split("of")[1])
            off = p["page"] - p["printed_value"]
            if total == page_count or (off > 0 and off in valid_offsets and total == page_count - off):
                continue
            if total < page_count and off in valid_offsets:
                stale_totals.setdefault(total, []).append(p["page"])
            else:
                failures.append(f"page {p['page']}: footer says {p['printed_number']} but the PDF has {page_count} pages")
    max_printed = max((p["printed_value"] for p in pages if p["printed_value"] is not None), default=0)
    last_off = (pages[-1]["page"] - pages[-1]["printed_value"]) if (
        pages and pages[-1]["printed_value"] is not None) else None
    last_matches = last_off is not None and last_off in valid_offsets and pages[-1]["page"] == page_count
    for total, members in sorted(stale_totals.items()):
        if max_printed > total and last_matches and not failures:
            notes.append(f"pages {min(members)}-{max(members)}: footer total {total} is stale "
                         f"(printed page numbers reach {max_printed}, PDF has {page_count} pages)")
        else:
            for n in members:
                failures.append(f"page {n}: footer says {pages[n - 1]['printed_number']} but the PDF has {page_count} pages")
    return notes, failures
