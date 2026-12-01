"""A four-page test manual for paragraph boundaries at page breaks (Word writes a paragraph that crosses a
page as two P elements). Lines are wrapped like Word: greedily at the right margin, with the space printed
at the end of every wrapped line.

Page 1 -> 2  CONTINUED: P element A ends on a full line without sentence punctuation; P element B goes on.
Page 2 -> 3  CONTROL (room): the last line of C ends with a printed space, but D's first word would have
             fitted on it, so D is a new paragraph although everything else looks continued.
Page 3 -> 4  CONTROL (sentence end): E ends a sentence on a full last line; F is kept apart (the PDF
             cannot decide).
Page 4       ONE ELEMENT, TWO ITEMS: an LI element whose text holds the list items "A." and "B.".
"""
from pdfmaker import Page, build, element, width

LEFT, RIGHT, SIZE, PITCH = 72.0, 540.0, 11.0, 14.0
WORDS_A = ("Teams must bring every MECHANISM to inspection and present the complete configuration they intend "
           "to use during qualification MATCHES so that inspectors can confirm compliance before play and "
           "verify that nothing exceeds the documented weight limit during the event without exception "
           "unless the change listed below applies to the replacement of identical parts or other "
           "interchangeable components").split()
WORDS_C = ("The second paragraph describes the scoring table in a few plain words so that it wraps onto more "
           "than one printed line and then the line is short").split()
WORDS_D = "and this paragraph begins at the top of the next page in lower case letters for the control.".split()
WORDS_E = ("A third paragraph also wraps over more than one line and then ends its final sentence at the "
           "right margin of the page exactly like a paragraph that continues would end the line.").split()
WORDS_F = "Interconnecting paragraph text starts here at the same indent as a continued line would.".split()


def wrap(words, limit=RIGHT - LEFT):
    """Greedy wrap like Word: each wrapped line keeps its trailing space."""
    lines, cur = [], ""
    for w in words:
        trial = f"{cur} {w}" if cur else w
        if width(trial) <= limit:
            cur = trial
        else:
            lines.append(cur + " ")
            cur = w
    lines.append(cur)
    return lines


def furniture(page, number):
    page.artifact_text(72, 40, "Break Test Manual")
    page.artifact_text(72, 770, f"Section 2 Breaks    {number} of 4")


def text_block(page, lines, base, tag="P"):
    return page.tagged_runs([(LEFT, base + k * PITCH, ln, "Helvetica", SIZE) for k, ln in enumerate(lines)], tag)


def pages():
    pgs = [Page() for _ in range(4)]
    for n, p in enumerate(pgs, start=1):
        furniture(p, n)
    a, c, e = wrap(WORDS_A), wrap(WORDS_C), wrap(WORDS_E)
    c[-1] += " "                                  # printed as if wrapped: only the extent says otherwise
    e[-1] += " "                                  # likewise: only the sentence end says otherwise
    cut_a = len(a) - 2
    m = {"h": pgs[0].tagged_text(72, 100, "2 Breaks", tag="H1", font="Helvetica-Bold", size=16)}
    m["a1"] = text_block(pgs[0], a[:cut_a], 740 - (cut_a - 1) * PITCH)
    m["a2"] = text_block(pgs[1], a[cut_a:], 100)
    m["c"] = text_block(pgs[1], c, 740 - (len(c) - 1) * PITCH)
    m["d"] = text_block(pgs[2], wrap(WORDS_D), 100)
    m["e"] = text_block(pgs[2], e, 740 - (len(e) - 1) * PITCH)
    m["f"] = text_block(pgs[3], wrap(WORDS_F), 100)
    m["li"] = pgs[3].tagged_runs([(LEFT, 160, "A. the first item of the list", "Helvetica", SIZE),
                                  (LEFT, 174, "B. the second item of the list", "Helvetica", SIZE)], "LBody")
    return pgs, m, {"a": a, "cut_a": cut_a, "c": c, "e": e}


def tree(marks):
    def make(b, refs, root):
        p1, p2, p3, p4 = refs
        doc = b.add(b"")
        lst = b.add(b"")
        li = b.add(element("LI", [marks["li"]], p4, lst))
        b.set(lst, element("L", [[li]], p4, doc))
        kids = [b.add(element("H1", [marks["h"]], p1, doc)), b.add(element("P", [marks["a1"]], p1, doc)),
                b.add(element("P", [marks["a2"]], p2, doc)), b.add(element("P", [marks["c"]], p2, doc)),
                b.add(element("P", [marks["d"]], p3, doc)), b.add(element("P", [marks["e"]], p3, doc)),
                b.add(element("P", [marks["f"]], p4, doc)), lst]
        b.set(doc, element("Document", [[k] for k in kids], p1, root))
        return [doc]
    return make


def breaks_pdf():
    """(PDF bytes, the wrapped lines used)."""
    pgs, marks, lines = pages()
    return build(pgs, tree(marks)), lines
