"""Command lines of manual_convert.py and manual_audit.py (imported after the preflight)."""
import os
import sys
import time

from .errors import ConversionError

USAGE = ("usage: python manual_convert.py MANUAL.pdf OUT_DIR\n"
         "       python manual_convert.py --describe OUT_DIR\n"
         "       python manual_convert.py --embed OUT_DIR")
AUDIT_USAGE = "usage: python manual_audit.py OUT_DIR MANUAL.pdf"


def convert_main(argv):
    if len(argv) == 2 and argv[0] == "--describe":
        from . import describe
        return describe.describe_main(argv[1])
    if len(argv) == 2 and argv[0] == "--embed":
        from . import describe
        return describe.embed_main(argv[1])
    if len(argv) != 2 or argv[0].startswith("--"):
        print(USAGE, file=sys.stderr)
        return 2
    pdf_path, out_dir = argv
    if not os.path.isfile(pdf_path):
        print(f"error: no such file: {pdf_path}", file=sys.stderr)
        return 2
    return run_conversion(pdf_path, out_dir)


def run_conversion(pdf_path, out_dir):
    """Converts, then runs the audit. Any failure of a mechanical check (anything but the agent steps
    that are still open) fails the conversion and leaves no manual.md."""
    from . import audit, convert, descriptions
    os.makedirs(out_dir, exist_ok=True)
    md_path = os.path.join(out_dir, "manual.md")
    if os.path.exists(md_path):
        os.remove(md_path)
    try:
        notes = descriptions.read(out_dir)
    except descriptions.DescriptionsError as e:
        print(f"conversion failed: {e}\nFix or remove figures.json (it holds the figure descriptions); "
              f"no manual.md was written.", file=sys.stderr)
        return 1
    t0 = time.time()
    try:
        md, record, figures, source = convert.build(pdf_path)
    except ConversionError as e:
        print(f"conversion failed: {e}\nno manual.md was written.", file=sys.stderr)
        return 1
    try:
        convert.write_outputs(out_dir, md, record, figures, source, notes)
    finally:
        source.close()
    report = audit.run(out_dir, pdf_path)
    if not report.ok(mechanical_only=True):
        os.remove(md_path)
        print("conversion failed: the audit found errors; no manual.md was written.\n" + audit.summary(report),
              file=sys.stderr)
        return 1
    print(f"converted {record['source']['page_count']} pages, {len(record['tables'])} tables, "
          f"{len(record['figures'])} figures in {time.time() - t0:.1f} s -> {out_dir}")
    print("audit: every mechanical check passed.")
    if report.pending:
        print(f"open agent steps ({len(report.pending)}): describe figures (--describe, figures.json, --embed) and "
              f"verify tables (audit/tables.md); manual.md is not ready for use until "
              f"manual_audit.py passes.")
    return 0


def audit_main(argv):
    if len(argv) != 2:
        print(AUDIT_USAGE, file=sys.stderr)
        return 2
    out_dir, pdf_path = argv
    from . import audit
    for path in (os.path.join(out_dir, "manual.md"), os.path.join(out_dir, "conversion.json"), pdf_path):
        if not os.path.isfile(path):
            print(f"audit failed: {path} does not exist", file=sys.stderr)
            return 1
    report = audit.run(out_dir, pdf_path)
    if report.ok():
        print("audit passed: manual.md is ready for use.\n" + audit.summary(report))
        return 0
    print("audit failed:\n" + audit.summary(report), file=sys.stderr)
    return 1
