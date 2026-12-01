"""Writes small tagged PDFs for the tests, byte by byte, shaped like a Word-exported FIRST manual:
marked content with MCIDs, artifacts for page furniture and table rules, a tag tree with headings,
paragraphs, a table (split over two pages, header repeated) and a figure. Standard-14 Helvetica, plus a
non-embedded font named CambriaMath (every glyph 500 units wide) standing in for Word's math font."""
from pdfminer.fontmetrics import FONT_METRICS

H = 792.0
FONTS = {"Helvetica": b"/F1", "Helvetica-Bold": b"/F2", "CambriaMath": b"/F3"}
MATH_WIDTH = 500


def width(text, font="Helvetica", size=11.0):
    if font == "CambriaMath":
        return len(text) * MATH_WIDTH * size / 1000.0
    metrics = FONT_METRICS[font][1]
    return sum(metrics.get(ch, 556) for ch in text) * size / 1000.0


def pdf_str(text):
    raw = text.encode("cp1252")
    return b"(" + raw.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)") + b")"


class Page:
    """One page's content stream; coordinates are given from the top of the page."""

    def __init__(self):
        self.ops = []
        self.mcid = 0

    def _text(self, x, base, text, font, size, grey=0.0):
        self.ops.append(b"BT %.3f g %s %.2f Tf %.2f %.2f Td " % (grey, FONTS[font], size, x, H - base)
                        + pdf_str(text) + b" Tj ET")

    def tagged_text(self, x, base, text, tag="P", font="Helvetica", size=11.0, grey=0.0):
        """Text (grey level: 0 black, 1 white) in one marked-content sequence; returns its MCID."""
        m = self.mcid
        self.mcid += 1
        self.ops.append(b"/%s <</MCID %d>> BDC" % (tag.encode(), m))
        self._text(x, base, text, font, size, grey)
        self.ops.append(b"EMC")
        return m

    def tagged_runs(self, runs, tag="P"):
        """Several (x, base, text, font, size) runs in one marked-content sequence; returns its MCID."""
        m = self.mcid
        self.mcid += 1
        self.ops.append(b"/%s <</MCID %d>> BDC" % (tag.encode(), m))
        for x, base, text, font, size in runs:
            self._text(x, base, text, font, size)
        self.ops.append(b"EMC")
        return m

    def artifact_text(self, x, base, text, size=9.0):
        self.ops.append(b"/Artifact BMC")
        self._text(x, base, text, "Helvetica", size)
        self.ops.append(b"EMC")

    def rect(self, x0, top, x1, bottom, grey=0.0, artifact=True):
        body = b"%.3f g %.2f %.2f %.2f %.2f re f" % (grey, x0, H - bottom, x1 - x0, bottom - top)
        self.ops.append(b"/Artifact BMC " + body + b" EMC" if artifact else body)

    def tagged_mixed(self, items, tag="P"):
        """Runs (x, base, text, font, size) and filled rules ("rule", x0, top, x1, bottom), in this order,
        in one marked-content sequence; returns its MCID."""
        m = self.mcid
        self.mcid += 1
        self.ops.append(b"/%s <</MCID %d>> BDC" % (tag.encode(), m))
        for it in items:
            if it[0] == "rule":
                _, x0, top, x1, bottom = it
                self.ops.append(b"0 g %.2f %.2f %.2f %.2f re f" % (x0, H - bottom, x1 - x0, bottom - top))
            else:
                self._text(*it)
        self.ops.append(b"EMC")
        return m

    def tagged_drawing(self, polylines, labels):
        """Vector drawing (stroked polylines) plus text labels in one marked-content sequence."""
        m = self.mcid
        self.mcid += 1
        self.ops.append(b"/Figure <</MCID %d>> BDC 1 w 0 G" % m)
        for points in polylines:
            (x0, y0), rest = points[0], points[1:]
            path = b"%.2f %.2f m " % (x0, H - y0) + b" ".join(b"%.2f %.2f l" % (x, H - y) for x, y in rest)
            self.ops.append(path + b" S")
        for x, base, text in labels:
            self._text(x, base, text, "Helvetica", 9.0)
        self.ops.append(b"EMC")
        return m

    def stream(self):
        return b"\n".join(self.ops)


class Builder:
    """Collects objects and writes a PDF with a correct cross-reference table."""

    def __init__(self):
        self.objects = []

    def add(self, body):
        self.objects.append(body)
        return len(self.objects)

    def set(self, num, body):
        self.objects[num - 1] = body

    def write(self, root):
        out = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
        offsets = []
        for i, body in enumerate(self.objects, start=1):
            offsets.append(len(out))
            out += b"%d 0 obj\n" % i + body + b"\nendobj\n"
        xref = len(out)
        out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(self.objects) + 1)
        for off in offsets:
            out += b"%010d 00000 n \n" % off
        out += b"trailer\n<< /Size %d /Root %d 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(self.objects) + 1, root, xref)
        return bytes(out)


def element(kind, kids, page_ref, parent=None, extra=b""):
    """A structure element dictionary; kids are MCIDs (int) or object numbers wrapped in a list."""
    parts = []
    for k in kids:
        parts.append(b"%d" % k if isinstance(k, int) else b"%d 0 R" % k[0])
    p = b" /P %d 0 R" % parent if parent else b""
    return b"<< /Type /StructElem /S /%s /Pg %d 0 R%s /K [%s]%s >>" % (kind.encode(), page_ref, p, b" ".join(parts), extra)


def build(pages, tree, tagged=True):
    """pages: [Page]; tree: function(builder, page_refs) -> list of top-level element object numbers."""
    b = Builder()
    catalog = b.add(b"")
    pages_obj = b.add(b"")
    f1 = b.add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    f2 = b.add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")
    desc = b.add(b"<< /Type /FontDescriptor /FontName /CambriaMath /Flags 32 /FontBBox [0 -250 1000 750] "
                 b"/ItalicAngle 0 /Ascent 750 /Descent -250 /CapHeight 700 /StemV 80 >>")
    f3 = b.add(b"<< /Type /Font /Subtype /Type1 /BaseFont /CambriaMath /Encoding /WinAnsiEncoding "
               b"/FirstChar 32 /LastChar 126 /Widths [%s] /FontDescriptor %d 0 R >>"
               % (b" ".join([b"%d" % MATH_WIDTH] * 95), desc))
    page_refs = []
    for pg in pages:
        data = pg.stream()
        content = b.add(b"<< /Length %d >>\nstream\n" % len(data) + data + b"\nendstream")
        page_refs.append(b.add(b"<< /Type /Page /Parent %d 0 R /MediaBox [0 0 612 792] /Contents %d 0 R "
                               b"/Resources << /Font << /F1 %d 0 R /F2 %d 0 R /F3 %d 0 R >> >> >>"
                               % (pages_obj, content, f1, f2, f3)))
    kids = b" ".join(b"%d 0 R" % r for r in page_refs)
    b.set(pages_obj, b"<< /Type /Pages /Kids [%s] /Count %d >>" % (kids, len(page_refs)))
    if tagged:
        root_elem = b.add(b"")
        top = tree(b, page_refs, root_elem)
        b.set(root_elem, b"<< /Type /StructTreeRoot /K [%s] >>" % b" ".join(b"%d 0 R" % t for t in top))
        b.set(catalog, b"<< /Type /Catalog /Pages %d 0 R /StructTreeRoot %d 0 R /MarkInfo << /Marked true >> >>"
              % (pages_obj, root_elem))
    else:
        b.set(catalog, b"<< /Type /Catalog /Pages %d 0 R >>" % pages_obj)
    return b.write(catalog)
