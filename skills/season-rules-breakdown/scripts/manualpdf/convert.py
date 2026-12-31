"""The conversion: PDF -> blocks -> manual.md, figures/*.png, conversion.json."""
import json
import os
import re

from . import CONVERTER_VERSION, blocks as blockmod, continuation, figures as figmod, furniture, layouttables
from . import descriptions, markdown, misnest, pagelayout
from . import preflight, tables
from .errors import ConversionError
from .glyphs import countable
from .render import Renderer
from .source import Source
from .structure import is_page_shell_only, mc_index, read_structure
from .textflow import mark_strikes, plain_text, struck_runs

_FIG_CAPTION = re.compile(r"^Figure\s+\d")
_TABLE_CAPTION = re.compile(r"^Table\s+\d")
_RULE = re.compile(r"^([A-Z]{1,3}\d{2,3}[a-z]?)\s")


def _by_mc(source):
    glyphs, shapes = {}, {}
    for page in source.pages:
        for g in page.glyphs:
            if g.mcid is not None:
                glyphs.setdefault((page.number, g.mcid), []).append(g)
        for s in page.shapes:
            if s.mcid is not None:
                shapes.setdefault((page.number, s.mcid), []).append(s)
    return glyphs, shapes


def _captions(blocks):
    for i, b in enumerate(blocks):
        if b.kind == "figure":
            for j in (i - 1, i + 1):
                if 0 <= j < len(blocks) and blocks[j].kind in ("para", "item"):
                    t = plain_text(blocks[j].glyphs)
                    if _FIG_CAPTION.match(t):
                        b.figure.caption = t
                        break
        elif b.kind == "table" and i > 0 and blocks[i - 1].kind in ("para", "item"):
            t = plain_text(blocks[i - 1].glyphs)
            if _TABLE_CAPTION.match(t):
                b.caption = t


def _figure_block(fig):
    b = blockmod.Block("figure", None, 0)
    b.figure = fig
    b.place(fig.page, fig.bbox[1])
    return b


def stream_key(block, ctx):
    """(page, position in the page's content stream) of the block's first printed object."""
    if block.kind == "figure":
        objs = list(block.figure.objects) + list(block.figure.labels)
    elif block.kind == "table":
        objs = [g for t in block.tables for mc in t.mcs() for g in ctx.glyphs_by_mc.get((mc.page, mc.mcid), ())]
    else:
        objs = block.glyphs
    if not objs:
        raise ConversionError(block.page, block.kind, "block without printed content")
    return min((o.page, o.i) for o in objs)


def _check_glyphs(source):
    """Every printed glyph must have landed somewhere, and only equation labels may lack a character."""
    lost = {}
    for page in source.pages:
        for g in page.glyphs:
            if g.problem and not (isinstance(g.owner, figmod.Figure) and g.owner.kind == "equation"):
                raise ConversionError(page.number, f"glyph {g.raw!r} at ({g.x0:.1f}, {g.top:.1f})", g.problem)
            if g.owner is None and not g.text.isspace():
                lost.setdefault(page.number, []).append(g)
    if lost:
        page, gs = sorted(lost.items())[0]
        text = "".join(g.text for g in gs)[:80]
        more = f" (and {sum(len(v) for v in lost.values()) - len(gs)} more on pages {sorted(lost)[1:6]})" if len(lost) > 1 else ""
        raise ConversionError(page, "unplaced characters", f"{len(gs)} printed characters belong to no text, table, "
                              f"figure or header/footer: {text!r} at ({gs[0].x0:.1f}, {gs[0].top:.1f}){more}")


def prepare(pdf_path, source=None, pre_read=None):
    """Reads the PDF and produces the ordered blocks (tables not yet resolved).

    Blocks come from the tag tree (which groups content into headings, paragraphs, list items, tables
    and figures) and are put in the order in which the page draws them: Word draws each page in reading
    order, while its tag tree sometimes lists an element late or under the wrong parent."""
    if source is None:
        source = Source(pdf_path)
    root, structure_repairs = pre_read if pre_read is not None else read_structure(source)
    index = mc_index(root)
    struck = []
    for page in source.pages:
        struck += mark_strikes(page)
    pages, removed = furniture.collect(source, set(index))
    figures = figmod.detect(source, root, index)
    glyphs_by_mc, shapes_by_mc = _by_mc(source)
    ctx = blockmod.Context(glyphs_by_mc, shapes_by_mc, figmod.figure_mc_map(figures), source.pages)
    detached = misnest.detach(root, glyphs_by_mc, shapes_by_mc, index, source.pages)
    blocks = blockmod.build(root, ctx)
    floating, repairs = [], list(structure_repairs)
    areas = _table_areas(blocks, ctx)
    for node, first in detached:
        repairs.append({"page": first.page, "element": node.type,
                        "repair": "the tag tree nests this element under content on another page; it is placed "
                                  "by its position on its own page"})
        extra = blockmod.build_detached(node, ctx)
        for b in extra:
            if b.kind == "figure" and _inside_any(b.figure, areas):
                floating.append(b.figure)
            else:
                blocks.append(b)
    blocks = order_blocks(blocks, ctx)
    blocks = tables.join_continuations(blocks, source)
    blocks = layouttables.replace(blocks)
    _captions(blocks)
    return source, ctx, blocks, figures, floating, repairs, pages, removed, struck


def _table_areas(blocks, ctx):
    """{page: [bbox]} of the text of every table, per page."""
    areas = {}
    for b in blocks:
        if b.kind != "table":
            continue
        per = {}
        for t in b.tables:
            for mc in t.mcs():
                for g in ctx.glyphs_by_mc.get((mc.page, mc.mcid), ()):
                    r = per.get(g.page, [g.x0, g.top, g.x1, g.bottom])
                    per[g.page] = [min(r[0], g.x0), min(r[1], g.top), max(r[2], g.x1), max(r[3], g.bottom)]
        for page, box in per.items():
            areas.setdefault(page, []).append(box)
    return areas


def _inside_any(fig, areas):
    cx, cy = (fig.bbox[0] + fig.bbox[2]) / 2, (fig.bbox[1] + fig.bbox[3]) / 2
    return any(b[0] <= cx <= b[2] and b[1] <= cy <= b[3] for b in areas.get(fig.page, ()))


def order_blocks(blocks, ctx):
    """Text and tables in the order the page draws them; figures (Word draws floating pictures out of
    order) by their position: before the first block of their page that starts below them."""
    text = sorted((b for b in blocks if b.kind != "figure"), key=lambda b: stream_key(b, ctx))
    figs = sorted((b for b in blocks if b.kind == "figure"),
                  key=lambda b: (b.figure.page, b.figure.bbox[1], b.figure.bbox[0]))
    for f in figs:
        text = blockmod.insert_by_position(text, [f])
    return text


def build(pdf_path):
    """Everything except writing files: returns (markdown text, record dict, figures, source)."""
    source = Source(pdf_path)
    try:
        root, structure_repairs = read_structure(source)
        if is_page_shell_only(root):
            return pagelayout.build(source)
    except Exception:
        source.close()
        raise
    source, ctx, blocks, figures, floating, repairs, pages, removed, struck = prepare(
        pdf_path, source=source, pre_read=(root, structure_repairs))
    table_records = []
    for b in blocks:
        if b.kind == "table":
            if b.tables:
                b.record = tables.resolve(b, ctx, source, len(table_records) + 1, markdown.figure_alt, floating)
                b.place(b.record["pages"][0], 0, b.record["pages"][-1])
            else:
                b.record = layouttables.make_record(b, len(table_records) + 1)
            table_records.append(b.record)
    for fig in figures:
        if id(fig) not in ctx.emitted or (fig in floating and id(fig) not in ctx.adopted):
            ctx.emitted.add(id(fig))
            blocks = blockmod.insert_by_position(blocks, [_figure_block(fig)])
    blocks, paragraph_breaks = continuation.mark(blocks, ctx)
    _captions(blocks)
    _check_glyphs(source)
    md = markdown.write(blocks, source.page_count, {f.id: f for f in figures})
    record = _record(source, pages, removed, figures, table_records, blocks, struck)
    record["paragraph_breaks"] = paragraph_breaks
    record["structure_repairs"] = repairs
    return md, record, figures, source


def _record(source, pages, removed, figures, table_records, blocks, struck):
    notes, failures = furniture.check_numbers(pages, source.page_count)
    if failures:
        raise ConversionError(None, "page numbers", "; ".join(failures))
    rules = []
    for b in blocks:
        if b.kind in ("para", "item"):
            t = plain_text(b.glyphs)
            m = _RULE.match(t)
            if m:
                head = []
                for g in b.glyphs[len(m.group(1)):]:
                    if g.text.isspace() and not head:
                        continue
                    if not g.font or "bold" not in g.font.lower():
                        break
                    head.append(g.text)
                rules.append({"key": m.group(1), "headline": "".join(head).strip(), "page": b.page})
    return {
        "source": {"file": os.path.basename(source.path), "sha256": source.sha256, "page_count": source.page_count},
        "converter": {"version": CONVERTER_VERSION, "libraries": preflight.versions()},
        "page_numbering": notes,
        "pages": pages,
        "tables": [{k: v for k, v in t.items() if k != "html"} for t in table_records],
        "figures": [{"id": f.id, "file": f.file, "page": f.page, "kind": f.kind,
                     "bbox": [round(v, 2) for v in f.bbox], "caption": f.caption,
                     "labels": figmod.label_lines(f),
                     "label_glyphs": "".join(ch for g in f.labels for ch in countable(g.text)),
                     "alt_text_in_pdf": f.alt} for f in figures],
        "removed": removed,
        "rules": rules,
        "struck_out": [{"page": g.page, "text": t} for g, t in _struck(struck)],
        "coloured_text": coloured_text(blocks),
    }


def _in_link(node):
    while node is not None and hasattr(node, "type"):
        if node.type in ("Link", "Reference"):
            return True
        node = node.parent
    return False


def coloured_text(blocks):
    """Runs of body text printed in another colour than the rest of their paragraph (revision marks),
    leaving out links and the bold rule key and headline a paragraph starts with."""
    out = []
    for b in blocks:
        if b.kind not in ("para", "item"):
            continue
        ink = [g for g in b.glyphs if not g.text.isspace()]
        counts = {}
        for g in ink:
            counts[g.color] = counts.get(g.color, 0) + 1
        main = max(counts, key=counts.get)
        run, colour, leading = [], None, True
        for g in b.glyphs + [None]:
            if g is not None and g.text.isspace():
                if run:
                    run.append(g)
                continue
            odd = g is not None and g.color != main and not _in_link(g.owner) and \
                not (leading and "bold" in g.font.lower())
            if g is not None and g.color == main:
                leading = False
            if run and (not odd or g.color != colour):
                text = re.sub(r"\s+", " ", "".join(x.text for x in run)).strip()
                out.append({"page": run[0].page, "colour": list(colour or ()), "text": text})
                run = []
            if odd:
                run.append(g)
                colour = g.color
    return out


def _struck(glyphs):
    by_page = {}
    for g in glyphs:
        by_page.setdefault(g.page, []).append(g)
    out = []
    for page, gs in sorted(by_page.items()):
        gs.sort(key=lambda g: g.i)
        for t in struck_runs(gs):
            out.append((gs[0], t))
    return out


def write_outputs(out_dir, md, record, figures, source, notes):
    """Renders the figures (recording each PNG's sha256), embeds every description of `notes`
    (figures.json) that is bound to its unchanged image, and writes conversion.json and manual.md."""
    folder = os.path.join(out_dir, "figures")
    os.makedirs(folder, exist_ok=True)
    keep = {os.path.basename(f.file) for f in figures}
    for name in os.listdir(folder):
        if name not in keep and re.match(r"^p\d+-\d+\.png$", name):
            os.remove(os.path.join(folder, name))       # an image of a figure this conversion does not have
    renderer = Renderer(source.path)
    try:
        for f in sorted(figures, key=lambda f: (f.page, f.id)):
            renderer.save_region(f.page, f.bbox, figmod.DPI, os.path.join(out_dir, f.file))
    finally:
        renderer.close()
    for f in record["figures"]:
        f["png_sha256"] = descriptions.png_sha256(os.path.join(out_dir, f["file"]))
    md, _, _ = descriptions.embed(md, record["figures"], notes)
    with open(os.path.join(out_dir, "conversion.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(record, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    with open(os.path.join(out_dir, "manual.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(md)
