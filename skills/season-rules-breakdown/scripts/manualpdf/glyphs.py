"""What character a printed glyph is. One function, used by the converter and by the audit alike.

The text of a glyph comes from the font's ToUnicode map, with two documented corrections for defects
that Microsoft Word writes into its PDF exports:

1. Symbol fonts (Wingdings, Symbol) map their glyphs into the Unicode private use area. The glyphs the
   manuals use are mapped to the character they print (SYMBOL_GLYPHS). Any other private-use glyph stops
   the conversion: there is no guessing.
2. Math fonts (Cambria Math) map some glyphs to the same code point written twice; such a glyph prints
   one character, so it is read as one.

A glyph without any Unicode mapping ("(cid:N)") stops the conversion. A glyph mapped to U+FFFD (the font
itself declares no character) is only accepted inside an equation, which is converted as a figure: its
glyphs are listed as labels exactly as encoded and the figure description says what it shows.
"""
import re

SYMBOL_GLYPHS = {
    ("wingdings", 0xF06C): "●",  # black circle
    ("wingdings", 0xF06E): "■",  # black square
    ("wingdings", 0xF071): "❑",  # lower right shadowed white square
    ("wingdings", 0xF076): "❖",  # black diamond minus white x
    ("wingdings", 0xF0A7): "▪",  # black small square (bullet)
    ("wingdings", 0xF0D8): "➢",  # three-d top-lighted rightwards arrowhead
    ("wingdings", 0xF0FC): "✔",  # heavy check mark
    ("symbol", 0xF02D): "−",     # minus sign
    ("symbol", 0xF0B7): "•",     # bullet
}

REPLACEMENT = "�"
_CID = re.compile(r"\(cid:\d+\)")


def font_family(fontname):
    """'BCDEEE+Roboto-Regular' -> 'roboto-regular' (subset prefix removed, lower case)."""
    name = fontname.split("+", 1)[1] if "+" in (fontname or "") else (fontname or "")
    return name.lower()


def is_math_font(fontname):
    return "math" in font_family(fontname)


def is_bold_font(fontname):
    fam = font_family(fontname)
    return "bold" in fam or "black" in fam or "heavy" in fam


def is_private_use(ch):
    return 0xE000 <= ord(ch) <= 0xF8FF


def glyph_text(raw, fontname):
    """The characters a glyph prints. Returns (text, problem); problem is None or a short reason."""
    if _CID.search(raw):
        return raw, "glyph has no Unicode mapping in its font"
    fam = font_family(fontname)
    if any(is_private_use(ch) for ch in raw):
        out = []
        for ch in raw:
            if not is_private_use(ch):
                out.append(ch)
                continue
            key = next(((f, ord(ch)) for f in ("wingdings", "symbol") if f in fam), None)
            if key not in SYMBOL_GLYPHS:
                return raw, f"private-use glyph U+{ord(ch):04X} in font {fam} has no known character"
            out.append(SYMBOL_GLYPHS[key])
        return "".join(out), None
    if is_math_font(fontname) and len(raw) == 2 and raw[0] == raw[1]:
        return raw[0], None
    if REPLACEMENT in raw:
        return raw, "the font maps this glyph to U+FFFD (no character)"
    return raw, None


def countable(text):
    """The characters that glyph coverage counts: everything except whitespace."""
    return [ch for ch in text if not ch.isspace()]
