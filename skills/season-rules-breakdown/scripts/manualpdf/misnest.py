"""Repairs one known defect of Word's tag trees: content nested under the wrong parent.

Word sometimes continues a list inside the last list item it wrote, even when the new list is pages
later and somewhere else entirely (for example a bulleted list inside a boxed note ends up inside the
last cell of the table on the page before). Such an element is detected by geometry: it starts on a
later page than the content before it in its parent, and other content (not page furniture, not part of
the same table or parent) is printed above it on that page. It is detached and placed by its position
on the page instead. Each repair is listed in conversion.json.
"""
from .structure import MC, Node

BLOCK_KIDS = {"P", "L", "LI", "Table", "Figure", "H", "H1", "H2", "H3", "H4", "H5", "H6", "Caption", "Sect", "Div"}
# Plain containers: the order and grouping of their children carries no meaning beyond reading order,
# which comes from the content stream anyway.
CONTAINERS = {"StructTreeRoot", "Document", "Part", "Sect", "Art", "Div", "NonStruct", "Private", "TOC"}


def _span(node, glyphs_by_mc, images_by_mc):
    """(first, last) printed object (glyph or image) of the node's content in reading order."""
    first = last = None
    for mc in node.mcs():
        objs = [g for g in glyphs_by_mc.get((mc.page, mc.mcid), ()) if not g.text.isspace() and g.owner is None]
        objs += images_by_mc.get((mc.page, mc.mcid), [])
        for o in sorted(objs, key=lambda o: o.i):
            if first is None:
                first = o
            last = o
    return first, last


def _scope(node):
    p = node.parent
    while p is not None:
        if p.type == "Table":
            return p
        p = p.parent
    return node.parent


def _inside(node, scope):
    while node is not None:
        if node is scope:
            return True
        node = node.parent
    return False


def detach(root, glyphs_by_mc, shapes_by_mc, index, pages):
    """Removes misnested subtrees from the tree; returns them as [(node, first printed object)].

    A child is misnested when it starts on an earlier page than the content before it in its parent
    (reading order never goes back a page), or on a later page below content that belongs elsewhere."""
    images_by_mc = {k: [s for s in v if s.kind in ("image", "curve")] for k, v in shapes_by_mc.items()}
    tops = {}
    for page in pages:
        tops[page.number] = [g for g in page.glyphs if not g.text.isspace() and g.owner is None and g.mcid is not None]
    found = []
    for node in list(root.walk()):
        if node.type in CONTAINERS:
            continue
        prev_last = None
        for kid in list(node.kids):
            if isinstance(kid, MC):
                gs = [g for g in glyphs_by_mc.get((kid.page, kid.mcid), ()) if not g.text.isspace() and g.owner is None]
                if gs:
                    prev_last = gs[-1]
                continue
            first, last = _span(kid, glyphs_by_mc, images_by_mc)
            if first is None:
                continue
            if prev_last is not None and kid.type in BLOCK_KIDS and (
                    first.page < prev_last.page or
                    (first.page > prev_last.page and _foreign_between(prev_last, first, kid, index, tops))):
                node.kids.remove(kid)
                found.append((kid, first))
                continue
            prev_last = last
    return found


def _foreign_between(prev_last, first, kid, index, tops):
    scope = _scope(kid)
    for g in tops.get(first.page, ()):
        if g.bottom > first.top + 0.5:
            continue
        owner = index.get((g.page, g.mcid))
        if owner is None or _inside(owner, kid) or _inside(owner, scope):
            continue
        return True
    for p in range(prev_last.page + 1, first.page):
        for g in tops.get(p, ()):
            owner = index.get((g.page, g.mcid))
            if owner is None or _inside(owner, kid) or _inside(owner, scope):
                continue
            return True
    scope_gs = [g for g in tops.get(prev_last.page, ())
                if (o := index.get((g.page, g.mcid))) is not None
                and not _inside(o, kid) and _inside(o, scope)]
    cut = max((g.bottom for g in scope_gs), default=prev_last.bottom)
    for g in tops.get(prev_last.page, ()):
        if g.top < cut - 0.5:
            continue
        owner = index.get((g.page, g.mcid))
        if owner is None or _inside(owner, kid) or _inside(owner, scope):
            continue
        return True
    return False


def as_root(node):
    """Wraps a detached subtree so the block walker can process it like a document."""
    holder = Node("Document", "Document", node.page)
    holder.kids.append(node)
    return holder
