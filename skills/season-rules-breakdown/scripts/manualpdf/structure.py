"""The PDF's tag tree (logical structure), read directly with pdfminer.

Unlike pdfplumber's own reader, this keeps empty elements (Word writes a vertically merged table cell
as an empty TD/TH without marked content) and gives every marked-content reference the page it is on,
so a paragraph or a table cell that continues on the next page keeps both halves.

Two defects of Word's tag trees are repaired, and every repair is listed in conversion.json:
elements that only the ParentTree reaches are attached under their parent, and marked content that no
element references joins the element drawn immediately before it.
"""
from pdfminer.data_structures import NumberTree
from pdfminer.pdftypes import PDFObjRef, resolve1
from pdfminer.psparser import PSLiteral

from .errors import ConversionError

INLINE = {"Span", "Link", "Reference", "Lbl", "Note", "Quote", "Code", "BibEntry", "Annot", "Ruby", "Warichu",
          "Em", "Strong", "Sub", "Sup"}
CONTAINERS = {"Document", "Part", "Sect", "Art", "Div", "NonStruct", "Private", "BlockQuote", "Index", "TOC",
              "L", "LI", "LBody", "THead", "TBody", "TFoot"}
SHELL_TAGS = {"StructTreeRoot", "Document", "Part", "Sect", "Art", "Div"}


def is_page_shell_only(root):
    """True when the tag tree contains only container/page-shell elements and no semantic block tags."""
    return all(node.type in SHELL_TAGS for node in root.walk())


class MC:
    """A marked-content reference: the content with this MCID on this page."""
    __slots__ = ("page", "mcid")

    def __init__(self, page, mcid):
        self.page, self.mcid = page, mcid

    def __repr__(self):
        return f"MC(p{self.page}:{self.mcid})"


class Node:
    __slots__ = ("type", "raw_type", "kids", "page", "alt", "actual", "attrs", "seq", "parent", "ref")

    def __init__(self, type_, raw_type, page):
        self.type, self.raw_type, self.page = type_, raw_type, page
        self.kids = []
        self.alt = self.actual = None
        self.attrs = {}
        self.seq = 0
        self.parent = None
        self.ref = None

    def nodes(self):
        """Child elements (not marked content)."""
        return [k for k in self.kids if isinstance(k, Node)]

    def walk(self):
        yield self
        for k in self.kids:
            if isinstance(k, Node):
                yield from k.walk()

    def mcs(self):
        """Every marked-content reference in this subtree, in document order."""
        for k in self.kids:
            if isinstance(k, MC):
                yield k
            else:
                yield from k.mcs()

    def __repr__(self):
        return f"Node({self.type} p{self.page} kids={len(self.kids)})"


def _name(x):
    x = resolve1(x)
    if isinstance(x, PSLiteral):
        return x.name if isinstance(x.name, str) else x.name.decode("latin-1")
    if isinstance(x, bytes):
        return x.decode("latin-1")
    return str(x)


def _text(x):
    x = resolve1(x)
    if isinstance(x, bytes):
        if x.startswith(b"\xfe\xff"):
            return x[2:].decode("utf-16-be", "replace")
        return x.decode("latin-1")
    return None if x is None else str(x)


class _Reader:
    def __init__(self, source):
        self.source = source
        root = resolve1(source.pdf.doc.catalog.get("StructTreeRoot"))
        if not isinstance(root, dict) or "K" not in root:
            raise ConversionError(None, "structure tree", "the PDF has no tag tree (StructTreeRoot). FIRST manuals "
                                  "are exported from Word with tags; export the PDF with document structure tags.")
        self.root = root
        self.rolemap = {k: _name(v) for k, v in (resolve1(root.get("RoleMap")) or {}).items()}
        self.active = set()
        self.count = 0
        self.nodes = {}
        self.recovering = False

    def page_of(self, obj, inherited):
        pg = obj.get("Pg") if isinstance(obj, dict) else None
        if isinstance(pg, PDFObjRef):
            return self.source.page_of_id.get(pg.objid, inherited)
        return inherited

    def element(self, ref, page):
        key = ref.objid if isinstance(ref, PDFObjRef) else id(ref)
        if key in self.active:
            raise ConversionError(page, "structure tree", "the tag tree contains a cycle")
        self.active.add(key)
        obj = resolve1(ref)
        raw = _name(obj.get("S")) if "S" in obj else ""
        page = self.page_of(obj, page)
        node = Node(self.rolemap.get(raw, raw), raw, page)
        node.ref = key if isinstance(ref, PDFObjRef) else None
        if node.ref is not None:
            self.nodes[node.ref] = node
        self.count += 1
        node.seq = self.count
        node.alt = _text(obj.get("Alt")) if "Alt" in obj else None
        node.actual = _text(obj.get("ActualText")) if "ActualText" in obj else None
        attrs = resolve1(obj.get("A")) if "A" in obj else None
        if isinstance(attrs, dict):
            node.attrs = {k: _name(v) if isinstance(resolve1(v), PSLiteral) else resolve1(v) for k, v in attrs.items()}
        for kid in self.kids_of(obj):
            self.add_kid(node, kid, page)
        self.active.discard(key)
        return node

    @staticmethod
    def kids_of(obj):
        k = obj.get("K")
        if k is None:
            return []
        r = resolve1(k)
        if isinstance(r, list):
            return r
        return [k]

    def add_kid(self, node, kid, page):
        r = resolve1(kid)
        if isinstance(r, int):
            node.kids.append(MC(page, r))
            return
        if not isinstance(r, dict):
            return
        t = _name(r.get("Type")) if "Type" in r else ""
        if t == "MCR":
            if "Stm" in r:
                raise ConversionError(page, "structure tree", "marked content inside a form XObject is not supported")
            node.kids.append(MC(self.page_of(r, page), r["MCID"]))
        elif t == "OBJR":
            return
        else:
            if self.recovering and isinstance(kid, PDFObjRef) and kid.objid in self.nodes:
                return
            child = self.element(kid, page)
            child.parent = node
            node.kids.append(child)

    def read(self):
        top = Node("StructTreeRoot", "StructTreeRoot", None)
        for kid in self.kids_of(self.root):
            r = resolve1(kid)
            if isinstance(r, dict):
                child = self.element(kid, None)
                child.parent = top
                top.kids.append(child)
        return top

    def recover(self, top):
        """Attaches elements that the ParentTree names as owners of marked content but that cannot be
        reached from the root (Word sometimes leaves a list item's child unlinked). Each is attached under
        its own /P parent, or the nearest reachable ancestor."""
        repairs = []
        if "ParentTree" not in self.root:
            return repairs
        arrays = dict(NumberTree(self.root["ParentTree"]).values)
        known = {(m.page, m.mcid) for n in top.walk() for m in n.kids if isinstance(m, MC)}
        self.recovering = True
        for number, p in enumerate(self.source.pdf.pages, start=1):
            key = p.page_obj.attrs.get("StructParents")
            arr = resolve1(arrays.get(key)) if key is not None else None
            if not isinstance(arr, list):
                continue
            for mcid, ref in enumerate(arr):
                if (number, mcid) in known or not isinstance(ref, PDFObjRef) or ref.objid in self.nodes:
                    continue
                chain, obj = [ref], resolve1(ref)
                parent = top
                while isinstance(obj, dict) and isinstance(obj.get("P"), PDFObjRef):
                    pref = obj["P"]
                    if pref.objid in self.nodes:
                        parent = self.nodes[pref.objid]
                        break
                    pobj = resolve1(pref)
                    if _name(pobj.get("Type", "")) == "StructTreeRoot" or "S" not in pobj:
                        break
                    chain.append(pref)
                    obj = pobj
                node = self.element(chain[-1], parent.page)
                node.parent = parent
                parent.kids.append(node)
                known |= {(m.page, m.mcid) for m in node.mcs()}
                repairs.append({"page": number, "element": node.type, "repair": "element reachable only through the "
                                "tag tree's ParentTree; attached under its parent " + parent.type})
        self.recovering = False
        return repairs


def read_structure(source):
    """The tag tree's root node and the repairs made to it. Raises ConversionError when the PDF is not
    tagged."""
    reader = _Reader(source)
    top = reader.read()
    if is_page_shell_only(top):
        return top, []
    repairs = reader.recover(top)
    repairs += attach_orphans(source, top)
    return top, repairs


def attach_orphans(source, top):
    """Marked content that no element references (a line of a paragraph that Word left out of the tag
    tree) belongs to the element whose content the page draws immediately before it."""
    known = mc_index(top)
    repairs, last = [], None
    for page in source.pages:
        for g in page.glyphs:
            if g.mcid is None:
                continue
            key = (page.number, g.mcid)
            node = known.get(key)
            if node is not None:
                last = node
                continue
            if last is None:
                raise ConversionError(page.number, "structure tree", f"marked content {g.mcid} is not part of the tag "
                                      "tree and no content precedes it")
            last.kids.append(MC(page.number, g.mcid))
            known[key] = last
            repairs.append({"page": page.number, "element": last.type, "repair": f"marked content {g.mcid} is not in "
                            "the tag tree; joined to the element drawn immediately before it"})
    return repairs


def mc_index(root):
    """{(page, mcid): node} for the element that directly holds each marked-content reference."""
    index = {}
    for node in root.walk():
        for k in node.kids:
            if isinstance(k, MC):
                index[(k.page, k.mcid)] = node
    return index
