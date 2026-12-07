"""Measure a robot's 3D physical envelope (stowed/max height, frame/bumper footprint, max reach).

Every figure is computed directly from the built OCP solids in millimetres. Fixtures are excluded.
"""
from . import scene as scenes


def _union_boxes(boxes):
    if not boxes:
        return [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
    return [
        min(b[0] for b in boxes),
        min(b[1] for b in boxes),
        min(b[2] for b in boxes),
        max(b[3] for b in boxes),
        max(b[4] for b in boxes),
        max(b[5] for b in boxes),
    ]


def _robot_names(assembly, absent):
    present = set(scenes.present(assembly, absent))
    return [name for name, solid in assembly.solids.items() if not solid.fixture and name in present]


def _role_of(assembly, solid_name):
    group = assembly.solids[solid_name].group
    return assembly.data["groups"].get(group, {}).get("role", "")


def measure_envelope(assembly, pose=None, absent=()):
    """Measure stowed/max heights, frame/bumper extents and max reach across all poses (mm)."""
    robot_names = _robot_names(assembly, absent)
    poses = assembly.data.get("poses", {})
    stowed_pose = pose if pose is not None else ("stowed" if "stowed" in poses else None)
    stowed_scene = scenes.for_pose(assembly, stowed_pose, absent)

    stowed_boxes = [stowed_scene.boxes[name] for name in robot_names]
    stowed_bounds = _union_boxes(stowed_boxes)

    frame_boxes = [stowed_scene.boxes[name] for name in robot_names if _role_of(assembly, name) in ("frame", "structure")]
    if not frame_boxes:
        frame_boxes = [stowed_scene.boxes[name] for name in robot_names if _role_of(assembly, name) != "bumper"]
    frame_bounds = _union_boxes(frame_boxes or stowed_boxes)

    bumper_boxes = [stowed_scene.boxes[name] for name in robot_names if _role_of(assembly, name) in ("frame", "structure", "bumper")]
    bumper_bounds = _union_boxes(bumper_boxes or stowed_boxes)

    pose_list = [None] if not poses else list(poses.keys())
    if stowed_pose not in pose_list:
        pose_list = [stowed_pose, *pose_list]

    max_bounds = list(stowed_bounds)
    max_reach = 0.0
    non_bumper = [name for name in robot_names if _role_of(assembly, name) != "bumper"]
    for pname in pose_list:
        sc = stowed_scene if pname == stowed_pose else scenes.for_pose(assembly, pname, absent)
        for name in robot_names:
            b = sc.boxes[name]
            max_bounds = _union_boxes([max_bounds, b])
        for name in non_bumper:
            b = sc.boxes[name]
            ext = max(
                0.0,
                b[3] - frame_bounds[3],
                frame_bounds[0] - b[0],
                b[4] - frame_bounds[4],
                frame_bounds[1] - b[1],
            )
            if ext > max_reach:
                max_reach = ext

    return {
        "pose": stowed_pose,
        "posesChecked": [p if p is not None else "drawn" for p in pose_list],
        "stowedHeightMm": round(stowed_bounds[5], 3),
        "maxHeightMm": round(max_bounds[5], 3),
        "frameLengthMm": round(frame_bounds[3] - frame_bounds[0], 3),
        "frameWidthMm": round(frame_bounds[4] - frame_bounds[1], 3),
        "bumperLengthMm": round(bumper_bounds[3] - bumper_bounds[0], 3),
        "bumperWidthMm": round(bumper_bounds[4] - bumper_bounds[1], 3),
        "maxReachMm": round(max_reach, 3),
        "stowedBoundsMm": [round(v, 3) for v in stowed_bounds],
        "maxBoundsMm": [round(v, 3) for v in max_bounds],
    }
