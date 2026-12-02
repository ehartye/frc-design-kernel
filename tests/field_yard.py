"""An invented yard drawn in a CAD file's own frame, and the field items it should give.

The yard is drawn in a frame unlike the field frame: Y up, millimetres, its origin off the middle, and +X pointing to
the field's -x. Its two bins are one sub-assembly placed twice, so two parts share a name, and the two copies are not
placed by a half turn of each other, so a transform that swaps the ends cannot pass. One part is only a face, which the
CAD kernel reads as holding no solid. The hut has a ring-shaped groove in its top, a face the convex split cannot cut,
so its piece is rough while its outline stays its plain box. The ball has no flat face. Every number the extraction
should find is worked out here from the drawing.
"""
import math

from OCP.IFSelect import IFSelect_RetDone
from OCP.Interface import Interface_Static
from OCP.STEPCAFControl import STEPCAFControl_Writer
from OCP.STEPControl import STEPControl_AsIs
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDataStd import TDataStd_Name
from OCP.TDocStd import TDocStd_Document
from OCP.TopLoc import TopLoc_Location
from OCP.XCAFDoc import XCAFDoc_DocumentTool

from frc_design_kernel.kernel import booleans, props, shapes
from frc_design_kernel.kernel.quiet import quiet
from frc_design_kernel.kernel.transform import moved, settled, to_kernel
from frc_design_kernel.motion import matrix

# The field's x, y, z are the CAD file's -X, +Z, +Y, then shifted by OFFSET_MM: field = (4000 - X, Z + 1500, Y - 10).
AXES = ["-X", "+Z", "+Y"]
OFFSET_MM = [4000, 1500, -10]
FIELD_FROM_CAD = (-1.0, 0.0, 0.0, 4000.0, 0.0, 0.0, 1.0, 1500.0, 0.0, 1.0, 0.0, -10.0)
CAD_FROM_FIELD = matrix.inverse(FIELD_FROM_CAD)
HALF_TURN = matrix.rotation((0, 0, 0), (0, 0, 1), 180)     # a half turn about the vertical through the field's centre


def half_turned(field_from_cad=FIELD_FROM_CAD):
    """(axes, offsetMm) of the map transform that does field_from_cad and then a half turn about the field's centre: the
    two ends swapped by a rigid transform, which the map accepts. It is the control for every comparison of items."""
    turned = matrix.compose(HALF_TURN, field_from_cad)
    axes = []
    for row in range(3):
        column = max(range(3), key=lambda k: abs(turned[4 * row + k]))
        axes.append(("+" if turned[4 * row + column] > 0 else "-") + "XYZ"[column])
    return axes, [round(turned[4 * row + 3], 6) + 0.0 for row in range(3)]


SWAPPED_AXES, SWAPPED_OFFSET_MM = half_turned()

BIN_AT = {"blue": ((2500, 700, 0), 0), "red": ((-2500, -900, 0), 180)}    # where each bin copy stands, and its turn
SIGN_CENTRE, SIGN_HEADING, SIGN_PITCH = (-1500, 1000, 800), 30.0, 20.0
BALL_CENTRE, BALL_RADIUS = (1800, -1300, 900), 100


def bin_body():
    """A post with an arm reaching out over open space at its top: one concave solid, drawn upright at its own origin."""
    fused = booleans.union([shapes.box((-100, -100, 0), (100, 100, 1000)), shapes.box((-100, -100, 1000), (600, 100, 1100))])
    found = props.solids(fused)
    assert len(found) == 1, "the bin body must be one solid"
    return found[0]


def hut():
    """A box with a ring-shaped groove sunk in its top: the groove's face is part of a torus, which the convex split
    cannot cut, so the hut stays one rough piece. The groove lies inside the top face, so the outline is the box's."""
    return booleans.difference(shapes.box((-2000, -1500, 0), (-1600, -1200, 300)), [shapes.torus((-1800, -1350, 300), (0, 0, 1), 80, 30)])


def sign_turn():
    """The sign's turn: tipped back so its face looks SIGN_PITCH up, then turned SIGN_HEADING about the vertical."""
    return matrix.compose(matrix.rotation((0, 0, 0), (0, 0, 1), SIGN_HEADING), matrix.rotation((0, 0, 0), (0, 1, 0), -SIGN_PITCH))


def loose_parts():
    """{name: (solid or face, its transform from field to its place)} for the parts placed straight in the yard."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
    face = BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(0, 0, 1200), gp_Dir(0, 0, 1)), -50, 50, -50, 50).Face()
    sign = matrix.compose(matrix.translation(SIGN_CENTRE), sign_turn())
    return {
        "Rail": shapes.box((-3000, -2000, 0), (3000, -1950, 500)),
        "Seat": shapes.box((-500, 1500, 0), (500, 1900, 450)),
        "Back": shapes.box((-500, 1900, 0), (500, 2000, 900)),
        "Spot": shapes.box((1000, -300, 0), (1100, -200, 2)),
        "Gate down": shapes.box((-200, -1200, 0), (200, -1000, 300)),
        "Gate up": shapes.box((-200, -1200, 700), (200, -1000, 1000)),
        "Crate": shapes.box((0, 0, 0), (200, 200, 200)),
        "Sign": settled(moved(shapes.box((-5, -150, -100), (5, 150, 100)), sign)),
        "Lamp": face,
        "Hut": hut(),
        "Ball": shapes.sphere(BALL_CENTRE, BALL_RADIUS),
    }


def write_yard(path, unit="MM"):
    """Write the yard to a STEP file in the given unit: a root assembly "Yard" holding the loose parts and two placed
    copies of the sub-assembly "Bin", whose one part is "Bin body"."""
    quiet()
    document = TDocStd_Document(TCollection_ExtendedString("BinXCAF"))
    table = XCAFDoc_DocumentTool.ShapeTool_s(document.Main())
    name = lambda label, text: TDataStd_Name.Set_s(label, TCollection_ExtendedString(text))
    root = table.NewShape()
    name(root, "Yard")
    to_cad = TopLoc_Location(to_kernel(CAD_FROM_FIELD))
    for part, shape in loose_parts().items():
        label = table.AddShape(shape, False)
        name(label, part)
        table.AddComponent(root, label, to_cad)
    holder = table.NewShape()
    name(holder, "Bin")
    body = table.AddShape(bin_body(), False)
    name(body, "Bin body")
    table.AddComponent(holder, body, TopLoc_Location())
    for alliance in ("blue", "red"):
        (at, turn) = BIN_AT[alliance]
        place = matrix.compose(matrix.translation(at), matrix.rotation((0, 0, 0), (0, 0, 1), turn))
        table.AddComponent(root, holder, TopLoc_Location(to_kernel(matrix.compose(CAD_FROM_FIELD, place))))
    table.UpdateAssemblies()
    Interface_Static.SetCVal_s("write.step.unit", unit)
    try:
        writer = STEPCAFControl_Writer()
        if not writer.Transfer(document, STEPControl_AsIs) or writer.Write(str(path)) != IFSelect_RetDone:
            raise OSError(f"could not write the yard to {path}")
    finally:
        Interface_Static.SetCVal_s("write.step.unit", "MM")


def yard_map(sha256, axes=AXES, offset_mm=OFFSET_MM):
    """The map for the yard: every kind of item, each way of making pieces, and an item whose only part is empty (the
    last, so tests can find it by place)."""
    return {
        "schema": "frc-design-kernel/field-cad-map@1",
        "cad": {"url": "https://example.invalid/yard-step.zip", "file": "yard.step", "sha256": sha256, "variant": "invented",
                "units": "mm", "axes": "Y up; +X toward the field's -x end", "apVersion": None, "limits": ["an invented yard"]},
        "transform": {"axes": list(axes), "offsetMm": list(offset_mm)},
        "items": [
            {"of": "RAIL", "alliance": "none", "copy": 1, "shape": {"parts": ["*/Rail"]}},
            {"of": "BIN", "alliance": "blue", "copy": 1, "shape": {"parts": ["*/Bin body"], "within": {"x": [0, 10]}, "cutAt": [1.0]},
             "note": "cut under the arm, so the space below it stays open"},
            {"of": "BIN", "alliance": "red", "copy": 1,
             "shape": {"parts": ["*/Bin body"], "within": {"x": [-10, 0]}, "cutAt": [1.0], "split": "convex"}},
            {"of": "BENCH", "alliance": "none", "copy": 1, "shape": {"pieces": [{"parts": ["*/Seat"]}, {"parts": ["*/Back"]}]}},
            {"of": "GATE", "alliance": "none", "copy": 1,
             "shape": {"configurations": {"lowered": {"parts": ["*/Gate down"]}, "raised": {"parts": ["*/Gate up"]}}}},
            {"of": "SPOT", "alliance": "red", "copy": 1, "point": {"parts": ["*/Spot"], "at": "top"}},
            {"of": "SIGN", "alliance": "red", "copy": 2, "pose": {"parts": ["*/Sign"], "facing": [1, 0, 0]}},
            {"of": "HUT", "alliance": "none", "copy": 1, "shape": {"parts": ["*/Hut"], "split": "convex"}},
            {"of": "BALL", "alliance": "blue", "copy": 1, "point": {"parts": ["*/Ball"]}},
            {"of": "BALL", "alliance": "blue", "copy": 2, "point": {"parts": ["*/Ball"], "at": "bottom"}},
            {"of": "LAMP", "alliance": "blue", "copy": 1, "shape": {"parts": ["*/Lamp"]}},
        ],
    }


def rect(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def sign_face_centre():
    """Where the sign's front face is centred, in metres: the plate's centre plus half its 10 mm thickness along its facing."""
    h, p = math.radians(SIGN_HEADING), math.radians(SIGN_PITCH)
    facing = (math.cos(p) * math.cos(h), math.cos(p) * math.sin(h), math.sin(p))
    return [(c + 5 * f) / 1000 for c, f in zip(SIGN_CENTRE, facing)]


# What the extraction should find, in metres and degrees, keyed by (of, alliance, copy).
EXPECTED = {
    ("RAIL", "none", 1): {"kind": "shape", "pieces": [{"plan": rect(-3, -2, 3, -1.95), "band": [0, 0.5]}]},
    ("BIN", "blue", 1): {"kind": "shape", "pieces": [{"plan": rect(2.4, 0.6, 2.6, 0.8), "band": [0, 1.0]},
                                                     {"plan": rect(2.4, 0.6, 3.1, 0.8), "band": [1.0, 1.1]}]},
    ("BIN", "red", 1): {"kind": "shape", "pieces": [{"plan": rect(-2.6, -1.0, -2.4, -0.8), "band": [0, 1.0]},
                                                    {"plan": rect(-3.1, -1.0, -2.4, -0.8), "band": [1.0, 1.1]}]},
    ("BENCH", "none", 1): {"kind": "shape", "pieces": [{"plan": rect(-0.5, 1.5, 0.5, 1.9), "band": [0, 0.45]},
                                                       {"plan": rect(-0.5, 1.9, 0.5, 2.0), "band": [0, 0.9]}]},
    ("GATE", "none", 1): {"kind": "shape", "configurations": {
        "lowered": [{"plan": rect(-0.2, -1.2, 0.2, -1.0), "band": [0, 0.3]}],
        "raised": [{"plan": rect(-0.2, -1.2, 0.2, -1.0), "band": [0.7, 1.0]}]}},
    ("HUT", "none", 1): {"kind": "shape", "pieces": [{"plan": rect(-2.0, -1.5, -1.6, -1.2), "band": [0, 0.3], "rough": True}]},
    ("SPOT", "red", 1): {"kind": "point", "at": [1.05, -0.25, 0.002]},
    ("BALL", "blue", 1): {"kind": "point", "at": [1.8, -1.3, 0.9]},          # at: centre, the default
    ("BALL", "blue", 2): {"kind": "point", "at": [1.8, -1.3, 0.8]},          # at: bottom
    ("SIGN", "red", 2): {"kind": "pose", "at": sign_face_centre(), "heading": SIGN_HEADING, "pitch": SIGN_PITCH},
}
