"""The audit: re-reads the PDF and checks manual.md, conversion.json and the figures against it.

Checks (each listed in the report with every failure):
  preflight  exact library versions
  pages      page markers 1..N once each in order, N = PDF page count; printed footer numbers
  glyphs     every printed character of every page accounted for exactly once (body text of the page's
             section of manual.md, table cells, figure labels, removed headers/footers)
  tables     closed grids, table areas, drawn rules, continuations, manual.md = conversion.json, the page
             markers inside tables continued over pages (before the first row of each page), and the
             agent verification in audit/tables.md
  figures    files present, valid and as rendered (sha256 in conversion.json), referenced once, real
             descriptions bound in figures.json to the image they describe
Agent steps that are still open (figure descriptions, table verifications) are "pending": the audit
fails while any is pending.
"""
import json
import os
import re
from collections import Counter

from . import descriptions, furniture, preflight, tablecheck
from .descriptions import clean, is_real_description
from .glyphs import countable
from .mdparse import parse
from .source import Source

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


class Report:
    def __init__(self):
        self.checks = {}
        self.pending = []

    def add(self, name, failures):
        self.checks.setdefault(name, []).extend(failures)

    @property
    def failures(self):
        return [(name, f) for name, fs in self.checks.items() for f in fs]

    def ok(self, mechanical_only=False):
        return not self.failures and (mechanical_only or not self.pending)

    def as_dict(self):
        return {"passed": self.ok(), "mechanical_checks_passed": self.ok(mechanical_only=True),
                "checks": {k: {"ok": not v, "failures": v} for k, v in self.checks.items()},
                "pending_agent_steps": self.pending}


def load(out_dir):
    with open(os.path.join(out_dir, "manual.md"), encoding="utf-8") as fh:
        md = fh.read()
    with open(os.path.join(out_dir, "conversion.json"), encoding="utf-8") as fh:
        record = json.load(fh)
    return md, record


def check_pages(doc, record, page_count):
    fails = []
    want = list(range(1, page_count + 1))
    if doc.markers != want:
        seen = Counter(doc.markers)
        dup = sorted(p for p, n in seen.items() if n > 1)
        missing = sorted(set(want) - set(seen))
        order = any(b <= a for a, b in zip(doc.markers, doc.markers[1:]))
        fails.append(f"page markers are not exactly 1..{page_count} in order (missing {missing[:10]}, "
                     f"repeated {dup[:10]}, out of order: {order})")
    if record["source"]["page_count"] != page_count:
        fails.append(f"conversion.json says {record['source']['page_count']} pages, the PDF has {page_count}")
    pages = [dict(p) for p in record["pages"]]
    _, numbering = furniture.check_numbers(pages, page_count)
    fails += numbering
    return fails


def page_counts(source):
    out = {}
    for page in source.pages:
        c = Counter()
        for g in page.glyphs:
            c.update(countable(g.text))
        out[page.number] = c
    return out


def accounted(doc, record):
    """{page: Counter} of characters that manual.md and conversion.json account for."""
    acc = {}

    def add(page, text):
        acc.setdefault(int(page), Counter()).update(countable(text))

    for page, lines in doc.body.items():
        for line in lines:
            add(page, line)
    for t in record["tables"]:
        for row in t["grid"]:
            for c in row:
                for p, chars in c["glyphs"].items():
                    add(p, chars)
        for h in t["repeated_header_rows"]:
            for p, chars in h["glyphs"].items():
                add(p, chars)
    for f in record["figures"]:
        add(f["page"], f["label_glyphs"])
    for p in record["pages"]:
        for line in p["header_lines"] + p["footer_lines"]:
            add(p["page"], line)
    return acc


def check_glyphs(source, doc, record):
    fails = []
    have = page_counts(source)
    acc = accounted(doc, record)
    for page in source.pages:
        want, got = have[page.number], acc.get(page.number, Counter())
        missing, extra = want - got, got - want
        if missing or extra:
            fails.append(f"page {page.number}: {sum(missing.values())} printed characters not accounted for "
                         f"{_sample(missing)}; {sum(extra.values())} characters in the output that the page "
                         f"does not print {_sample(extra)}")
    return fails


def _sample(counter):
    s = "".join(sorted(counter.elements()))
    return repr(s[:60] + ("…" if len(s) > 60 else ""))


def check_tables(source, doc, record, out_dir, pdf_path, render=True):
    fails = []
    tables = record["tables"]
    if len(doc.tables) != len(tables):
        return [f"manual.md has {len(doc.tables)} tables, conversion.json {len(tables)}"], []
    html_by_id = {t["id"]: h for t, (_, h) in zip(tables, doc.tables)}
    for t, (start, _), inside in zip(tables, doc.tables, doc.table_markers):
        fails += tablecheck.check_grid(t)
        fails += tablecheck.check_area(t, source, record["figures"])
        fails += tablecheck.check_rules(t, source)
        fails += tablecheck.check_markdown(t, html_by_id[t["id"]])
        fails += tablecheck.check_page_markers(t, start, inside)
    fails += tablecheck.check_joined(tables, _md_order(doc, tables))
    if render:
        files = tablecheck.render_regions(tables, pdf_path, out_dir)
        tablecheck.write_checklist(out_dir, tables, html_by_id, files)
    status_fails, pending = tablecheck.checklist_status(out_dir, tables, html_by_id)
    return fails + status_fails, pending


def _md_order(doc, tables):
    """Tables in manual.md order, each marked when nothing but page markers separates it from the next."""
    text = doc.raw
    spans = [m.span() for m in re.finditer(r"(?ms)^<table>.*?^</table>$", text)]
    out = []
    for k, t in enumerate(tables):
        nxt = spans[k + 1][0] if k + 1 < len(spans) else None
        between = text[spans[k][1]:nxt] if nxt is not None else "x"
        rest = re.sub(r"<!-- page \d+ -->", "", between).strip()
        out.append({"id": t["id"], "pages": t["pages"], "cols": t["cols"], "adjacent_next": rest == ""})
    return out


def _image_ok(f, out_dir, fails):
    """True when the figure's PNG exists, is a PNG, and is the image the conversion rendered."""
    path = os.path.join(out_dir, f["file"])
    if not os.path.isfile(path) or os.path.getsize(path) == 0:
        fails.append(f"{f['id']}: {f['file']} is missing or empty")
        return False
    with open(path, "rb") as fh:
        if fh.read(8) != PNG_SIGNATURE:
            fails.append(f"{f['id']}: {f['file']} is not a PNG file")
            return False
    if "png_sha256" not in f:
        fails.append(f"{f['id']}: conversion.json records no png_sha256 (written by an earlier converter); "
                     f"convert again")
        return False
    if descriptions.png_sha256(path) != f["png_sha256"]:
        fails.append(f"{f['id']}: {f['file']} is not the image the conversion rendered (sha256 differs from "
                     f"conversion.json); convert again")
        return False
    return True


def _description(f, desc, notes, fails, pending):
    """Checks one figure's description in manual.md against figures.json and the image."""
    where = f"{f['id']} (page {f['page']}, {f['file']})"
    ok, why = is_real_description(desc, f["labels"])
    entry = notes.get(f["id"])
    if not ok:
        if "PENDING" not in why:
            fails.append(f"{where}: {why}")
        elif isinstance(entry, dict) and entry["image_sha256"] != f["png_sha256"] and clean(entry.get("description")):
            pending.append(f"{where}: description is PENDING; figures.json describes an earlier image "
                           f"(look at the new image: --describe)")
        else:
            pending.append(f"{where}: {why}")
        return
    if not isinstance(entry, dict):
        fails.append(f"{where}: the description in manual.md is not bound to its image in figures.json "
                     f"(run --describe, look at the image, --embed)")
    elif entry["image_sha256"] != f["png_sha256"]:
        fails.append(f"{where}: the description was written for a different image (figures.json "
                     f"image_sha256 {entry['image_sha256'][:12]}..., the PNG is {f['png_sha256'][:12]}...); "
                     f"look at the image again (--describe) and --embed")
    elif clean(entry.get("description")) != clean(desc):
        fails.append(f"{where}: the description in manual.md differs from figures.json (manual.md is never "
                     f"edited by hand: write figures.json and --embed)")


def check_figures(doc, record, out_dir):
    fails, pending = [], []
    try:
        notes = descriptions.read(out_dir)
    except descriptions.DescriptionsError as e:
        fails.append(str(e))
        notes = {}
    refs = Counter(f["file"] for f in doc.figures)
    by_file = {f["file"]: f for f in doc.figures}
    for f in record["figures"]:
        image_ok = _image_ok(f, out_dir, fails)
        if refs[f["file"]] != 1:
            fails.append(f"{f['id']}: {f['file']} is referenced {refs[f['file']]} times in manual.md (must be once)")
            continue
        if image_ok:
            _description(f, by_file[f["file"]]["description"], notes, fails, pending)
    for f in doc.figures:
        if not any(r["file"] == f["file"] for r in record["figures"]):
            fails.append(f"manual.md references {f['file']}, which conversion.json does not list")
    listed = {os.path.basename(r["file"]) for r in record["figures"]}
    folder = os.path.join(out_dir, "figures")
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else ():
        if name not in listed:
            fails.append(f"figures/{name} is not a figure of this conversion (convert again: it removes it)")
    return fails, pending


def run(out_dir, pdf_path, render=True):
    """Runs every check. Returns the Report (also written to audit/report.json and conversion.json)."""
    report = Report()
    report.add("preflight", preflight.problems())
    md, record = load(out_dir)
    doc = parse(md)
    doc.raw = md
    report.add("format", doc.problems)
    source = Source(pdf_path)
    try:
        if source.sha256 != record["source"]["sha256"]:
            report.add("source", [f"{os.path.basename(pdf_path)} is not the PDF this output was converted from "
                                  "(sha256 differs)"])
        report.add("pages", check_pages(doc, record, source.page_count))
        report.add("glyphs", check_glyphs(source, doc, record))
        fails, pending = check_tables(source, doc, record, out_dir, pdf_path, render)
        report.add("tables", fails)
        report.pending += pending
        fails, pending = check_figures(doc, record, out_dir)
        report.add("figures", fails)
        report.pending += pending
    finally:
        source.close()
    write_report(out_dir, report, record)
    return report


def write_report(out_dir, report, record):
    os.makedirs(os.path.join(out_dir, "audit"), exist_ok=True)
    data = report.as_dict()
    with open(os.path.join(out_dir, "audit", "report.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    record["audit"] = data
    with open(os.path.join(out_dir, "conversion.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(record, fh, ensure_ascii=False, indent=1)
        fh.write("\n")


def summary(report, mechanical_only=False):
    lines = []
    for name, fs in report.checks.items():
        lines.append(f"  {name}: {'ok' if not fs else f'{len(fs)} failure(s)'}")
        lines += [f"    - {f}" for f in fs[:50]]
        if len(fs) > 50:
            lines.append(f"    ... and {len(fs) - 50} more (see audit/report.json)")
    if report.pending:
        lines.append(f"  pending agent steps: {len(report.pending)}")
        lines += [f"    - {p}" for p in report.pending[:20]]
        if len(report.pending) > 20:
            lines.append(f"    ... and {len(report.pending) - 20} more (see audit/report.json)")
    return "\n".join(lines)
