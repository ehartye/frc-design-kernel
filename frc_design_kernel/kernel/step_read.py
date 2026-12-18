"""Read a STEP file into named solids, each at its installed place."""
from collections import Counter

from OCP.IFSelect import IFSelect_RetDone
from OCP.Quantity import Quantity_Color
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDataStd import TDataStd_Name
from OCP.TDF import TDF_Label
from OCP.TDocStd import TDocStd_Document
from OCP.TopLoc import TopLoc_Location
from OCP.XCAFDoc import XCAFDoc_ColorCurv, XCAFDoc_ColorGen, XCAFDoc_ColorSurf, XCAFDoc_ColorTool, XCAFDoc_DocumentTool

from .between import faces
from .props import solids
from .quiet import quiet

COLOR_KINDS = (XCAFDoc_ColorSurf, XCAFDoc_ColorGen, XCAFDoc_ColorCurv)

try:
    from OCP.TDF import TDF_LabelSequence
except ImportError:    # newer kernels moved the label list
    from OCP.collections import Sequence_TDF_Label as TDF_LabelSequence


def repaired(name):
    """Undo the usual damage to a name with accented letters or symbols (UTF-8 text read one byte at a time)."""
    try:
        return name.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return name


def label_name(label):
    attribute = TDataStd_Name()
    return repaired(attribute.Get().ToExtString()) if label.FindAttribute(TDataStd_Name.GetID_s(), attribute) else ""


def leaves(path):
    """[(names, occurrence, shape)] for every part in the STEP file at path, in the file's order.

    names are the part's own name last, after the names of the assemblies that hold it, outermost first ("" where the
    file gives none). occurrence is the part's place in the file's assembly tree, such as "1.3.2". shape is the part at
    its installed place: a null shape when the file gives the part nothing, otherwise whatever it holds, solids or not.
    """
    quiet()
    document = TDocStd_Document(TCollection_ExtendedString("BinXCAF"))
    table = XCAFDoc_DocumentTool.ShapeTool_s(document.Main())
    reader = STEPCAFControl_Reader()
    if reader.ReadFile(str(path)) != IFSelect_RetDone or not reader.Transfer(document):
        raise ValueError(f"could not read the STEP file {path}")
    found = []

    def visit(label, location, indices, names):
        children = TDF_LabelSequence()
        table.GetComponents_s(label, children)
        if children.Length():
            for i in range(1, children.Length() + 1):
                child, definition = children.Value(i), TDF_Label()
                if not table.GetReferredShape_s(child, definition):
                    raise ValueError(f"the STEP file {path} has an occurrence with no definition")
                visit(definition, location.Multiplied(table.GetLocation_s(child)), indices + [i], names + [label_name(definition)])
            return
        shape = table.GetShape_s(label)
        found.append((tuple(names), ".".join(map(str, indices)), shape if shape.IsNull() else shape.Moved(location)))

    roots = TDF_LabelSequence()
    table.GetFreeShapes(roots)
    for i in range(1, roots.Length() + 1):
        visit(roots.Value(i), TopLoc_Location(), [i], [label_name(roots.Value(i))])
    return found


def _to_srgb(color):
    srgb = Quantity_Color.Convert_LinearRGB_To_sRGB_s
    return (round(float(srgb(color.Red())), 4), round(float(srgb(color.Green())), 4), round(float(srgb(color.Blue())), 4))


def _label_srgb(label):
    color = Quantity_Color()
    for kind in COLOR_KINDS:
        if XCAFDoc_ColorTool.GetColor_s(label, kind, color):
            return _to_srgb(color)
    return None


def resolve_solid_srgb(color_tool, moved_solid, raw_solid, inherited_srgb=None):
    """Resolve an XCAF solid's sRGB color (0..1) from instance, inherited label, solid, or face styles."""
    color = Quantity_Color()
    for kind in COLOR_KINDS:
        if color_tool.GetInstanceColor(moved_solid, kind, color):
            return _to_srgb(color)
    if inherited_srgb is not None:
        return inherited_srgb
    for kind in COLOR_KINDS:
        if color_tool.GetColor(raw_solid, kind, color):
            return _to_srgb(color)
    for idx, face in enumerate(faces(raw_solid)):
        if idx >= 12:
            break
        for kind in COLOR_KINDS:
            if color_tool.GetColor(face, kind, color):
                return _to_srgb(color)
    return None


def leaves_with_colors(path):
    """[(names, occurrence, shape, solid_colors)] for every part in the STEP file at path, in the file's order."""
    quiet()
    document = TDocStd_Document(TCollection_ExtendedString("BinXCAF"))
    table = XCAFDoc_DocumentTool.ShapeTool_s(document.Main())
    color_tool = XCAFDoc_DocumentTool.ColorTool_s(document.Main())
    reader = STEPCAFControl_Reader()
    reader.SetColorMode(True)
    if reader.ReadFile(str(path)) != IFSelect_RetDone or not reader.Transfer(document):
        raise ValueError(f"could not read the STEP file {path}")
    found = []

    def visit(label, location, indices, names, inherited_color):
        own_color = _label_srgb(label) or inherited_color
        children = TDF_LabelSequence()
        table.GetComponents_s(label, children)
        if children.Length():
            for i in range(1, children.Length() + 1):
                child, definition = children.Value(i), TDF_Label()
                if not table.GetReferredShape_s(child, definition):
                    raise ValueError(f"the STEP file {path} has an occurrence with no definition")
                child_color = _label_srgb(child) or own_color
                visit(definition, location.Multiplied(table.GetLocation_s(child)), indices + [i], names + [label_name(definition)], child_color)
            return
        raw_shape = table.GetShape_s(label)
        moved_shape = raw_shape if raw_shape.IsNull() else raw_shape.Moved(location)
        solid_colors = []
        if not raw_shape.IsNull():
            for raw_s, moved_s in zip(solids(raw_shape), solids(moved_shape)):
                solid_colors.append(resolve_solid_srgb(color_tool, moved_s, raw_s, own_color))
        found.append((tuple(names), ".".join(map(str, indices)), moved_shape, solid_colors))

    roots = TDF_LabelSequence()
    table.GetFreeShapes(roots)
    for i in range(1, roots.Length() + 1):
        root = roots.Value(i)
        visit(root, TopLoc_Location(), [i], [label_name(root)], None)
    return found


def read_solids(path):
    """{name: solid} for every solid in the STEP file at path.

    A solid takes the name of the part that holds it. When a name is missing or used more than once, each such solid
    is named "name [occurrence]" by its position in the file's assembly tree, so every name is unique.
    """
    bodies = [(names[-1], f"{occurrence}.{n}", solid) for names, occurrence, shape in leaves(path) if not shape.IsNull()
              for n, solid in enumerate(solids(shape), 1)]
    counts = Counter(name for name, _, _ in bodies)
    return {name if name and counts[name] == 1 else f"{name or 'Solid'} [{occurrence}]": solid for name, occurrence, solid in bodies}
