"""Renders page regions to PNG with pypdfium2 (figures for manual.md, table regions for the audit)."""
import os

import pypdfium2

MARGIN = 2.0


class Renderer:
    """Renders one page at a time and crops regions from it; keeps the last page's bitmap."""

    def __init__(self, pdf_path):
        self.doc = pypdfium2.PdfDocument(pdf_path)
        self.cached = (None, None, None)

    def page_image(self, number, dpi):
        if self.cached[:2] != (number, dpi):
            page = self.doc[number - 1]
            bitmap = page.render(scale=dpi / 72.0)
            self.cached = (number, dpi, bitmap.to_pil().convert("RGB"))
            page.close()
        return self.cached[2]

    def region(self, number, bbox, dpi):
        """The region bbox = [x0, top, x1, bottom] in PDF points (top-left origin), with a small margin."""
        img = self.page_image(number, dpi)
        scale = dpi / 72.0
        x0, top, x1, bottom = bbox
        box = (max(0, int((x0 - MARGIN) * scale)), max(0, int((top - MARGIN) * scale)),
               min(img.width, int((x1 + MARGIN) * scale + 0.999)), min(img.height, int((bottom + MARGIN) * scale + 0.999)))
        return img.crop(box)

    def save_region(self, number, bbox, dpi, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.region(number, bbox, dpi).save(path, format="PNG", optimize=False, dpi=(dpi, dpi))

    def close(self):
        self.doc.close()
