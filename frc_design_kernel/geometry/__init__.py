"""Pure-geometry 2D polygon, zone, obstacle, and closed-loop circuit pathfinding utilities.

Standard library only — no CAD kernel, physics engine, match phases, or concept@1 spec required.
"""

from .path2d import (
    Obstacle2D,
    ObstacleMap2D,
    find_circuit_2d,
    find_path_2d,
    obstacle_map_from_field,
    obstacle_map_from_polygons,
)
from .polygons import (
    AABB2D,
    Point2D,
    Poly2D,
    distance_to_polygon,
    distance_to_segment,
    overlapping_rule_zone_ids,
    point_in_polygon,
    polygon_aabb,
    polyline_length_3d,
)

__all__ = [
    "AABB2D",
    "Obstacle2D",
    "ObstacleMap2D",
    "Point2D",
    "Poly2D",
    "distance_to_polygon",
    "distance_to_segment",
    "find_circuit_2d",
    "find_path_2d",
    "obstacle_map_from_field",
    "obstacle_map_from_polygons",
    "overlapping_rule_zone_ids",
    "point_in_polygon",
    "polygon_aabb",
    "polyline_length_3d",
]
