"""Pure-stdlib Wavefront OBJ and binary glTF 2.0 (`.glb`) mesh writers for hydrated field assets."""

from __future__ import annotations

import json
from pathlib import Path
import struct
from typing import Any

GLB_MAGIC = 0x46546C67
GLB_VERSION = 2
CHUNK_JSON = 0x4E4F534A
CHUNK_BIN = 0x004E4942
COMPONENT_FLOAT = 5126
COMPONENT_UINT32 = 5125
TARGET_ARRAY = 34962
TARGET_ELEMENT = 34963


def _pad4(data: bytes, pad_byte: bytes) -> bytes:
    rem = len(data) % 4
    return data if rem == 0 else data + pad_byte * (4 - rem)


def _node_primitives(node: dict[str, Any]) -> list[dict[str, Any]]:
    prims = node.get("primitives")
    if isinstance(prims, list):
        return [p for p in prims if p.get("vertices_m") and p.get("triangles")]
    verts = node.get("vertices_m")
    tris = node.get("triangles")
    if verts and tris:
        return [{"vertices_m": verts, "triangles": tris, "color": node.get("color")}]
    return []


def write_obj(nodes: list[dict[str, Any]], out_path: Path, *, redistributable: bool = True) -> Path:
    """Write named mesh nodes (vertices in SI metres, 0-based triangle indices) to a Wavefront `.obj` file."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# Hydrated field visual mesh (game_model field frame, Z up, metres)"]
    if not redistributable:
        lines.append("# redistributable: false")
    offset = 1
    for node in nodes:
        prims = _node_primitives(node)
        if not prims:
            continue
        lines.append(f"o {node['name']}")
        for prim in prims:
            verts = prim["vertices_m"]
            tris = prim["triangles"]
            for x, y, z in verts:
                lines.append(f"v {x:.6f} {y:.6f} {z:.6f}")
            for a, b, c in tris:
                lines.append(f"f {a + offset} {b + offset} {c + offset}")
            offset += len(verts)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return out_path


def _pack_primitive(
    prim: dict[str, Any],
    bin_chunks: list[bytes],
    bin_offset: int,
    buffer_views: list[dict[str, Any]],
    accessors: list[dict[str, Any]],
    materials: list[dict[str, Any]],
    material_map: dict[tuple[float, float, float], int],
) -> tuple[dict[str, Any], int]:
    verts = prim["vertices_m"]
    tris = prim["triangles"]
    pos_raw = struct.pack(f"<{len(verts) * 3}f", *(c for v in verts for c in v))
    pos_view_idx = len(buffer_views)
    buffer_views.append({
        "buffer": 0,
        "byteOffset": bin_offset,
        "byteLength": len(pos_raw),
        "target": TARGET_ARRAY,
    })
    bin_chunks.append(pos_raw)
    bin_offset += len(pos_raw)

    mins = [min(v[k] for v in verts) for k in range(3)]
    maxs = [max(v[k] for v in verts) for k in range(3)]
    pos_acc_idx = len(accessors)
    accessors.append({
        "bufferView": pos_view_idx,
        "componentType": COMPONENT_FLOAT,
        "count": len(verts),
        "type": "VEC3",
        "min": mins,
        "max": maxs,
    })

    idx_flat = [i for tri in tris for i in tri]
    idx_raw = struct.pack(f"<{len(idx_flat)}I", *idx_flat)
    idx_view_idx = len(buffer_views)
    buffer_views.append({
        "buffer": 0,
        "byteOffset": bin_offset,
        "byteLength": len(idx_raw),
        "target": TARGET_ELEMENT,
    })
    bin_chunks.append(idx_raw)
    bin_offset += len(idx_raw)

    idx_acc_idx = len(accessors)
    accessors.append({
        "bufferView": idx_view_idx,
        "componentType": COMPONENT_UINT32,
        "count": len(idx_flat),
        "type": "SCALAR",
        "min": [min(idx_flat)],
        "max": [max(idx_flat)],
    })

    entry: dict[str, Any] = {"attributes": {"POSITION": pos_acc_idx}, "indices": idx_acc_idx}
    color = prim.get("color")
    if isinstance(color, (list, tuple)) and len(color) >= 3:
        key = (round(float(color[0]), 4), round(float(color[1]), 4), round(float(color[2]), 4))
        mat_idx = material_map.get(key)
        if mat_idx is None:
            mat_idx = len(materials)
            material_map[key] = mat_idx
            materials.append({
                "pbrMetallicRoughness": {
                    "baseColorFactor": [key[0], key[1], key[2], 1.0],
                    "metallicFactor": 0.08,
                    "roughnessFactor": 0.85,
                }
            })
        entry["material"] = mat_idx
    return entry, bin_offset


def write_glb(nodes: list[dict[str, Any]], out_path: Path, *, extras: dict[str, Any] | None = None) -> Path:
    """Write named mesh nodes (vertices in SI metres, 0-based triangle indices) to a binary glTF 2.0 `.glb`."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    bin_chunks: list[bytes] = []
    bin_offset = 0
    buffer_views: list[dict[str, Any]] = []
    accessors: list[dict[str, Any]] = []
    meshes: list[dict[str, Any]] = []
    gltf_nodes: list[dict[str, Any]] = []
    materials: list[dict[str, Any]] = []
    material_map: dict[tuple[float, float, float], int] = {}

    for node in nodes:
        prims = _node_primitives(node)
        if not prims:
            continue
        gltf_prims: list[dict[str, Any]] = []
        for prim in prims:
            prim_entry, bin_offset = _pack_primitive(
                prim, bin_chunks, bin_offset, buffer_views, accessors, materials, material_map,
            )
            gltf_prims.append(prim_entry)
        mesh_idx = len(meshes)
        meshes.append({"name": node["name"], "primitives": gltf_prims})
        gltf_nodes.append({"name": node["name"], "mesh": mesh_idx})

    bin_body = _pad4(b"".join(bin_chunks), b"\x00")
    asset_extras: dict[str, Any] = {"axes": "game_model field frame (Z up, metres)"}
    if extras:
        asset_extras.update(extras)
    doc: dict[str, Any] = {
        "asset": {
            "version": "2.0",
            "generator": "frc-design-kernel",
            "extras": asset_extras,
        },
        "scene": 0,
        "scenes": [{"name": "field", "nodes": list(range(len(gltf_nodes)))}],
        "nodes": gltf_nodes,
        "meshes": meshes,
        "buffers": [{"byteLength": len(bin_body)}],
        "bufferViews": buffer_views,
        "accessors": accessors,
    }
    if materials:
        doc["materials"] = materials
    json_body = _pad4(json.dumps(doc, separators=(",", ":")).encode("utf-8"), b" ")
    total_len = 12 + 8 + len(json_body) + 8 + len(bin_body)
    header = struct.pack("<III", GLB_MAGIC, GLB_VERSION, total_len)
    json_chunk = struct.pack("<II", len(json_body), CHUNK_JSON) + json_body
    bin_chunk = struct.pack("<II", len(bin_body), CHUNK_BIN) + bin_body
    out_path.write_bytes(header + json_chunk + bin_chunk)
    return out_path


def read_glb_asset_extras(glb_path: Path) -> dict[str, Any] | None:
    """Read only the glTF 2.0 JSON header chunk and return `asset.extras`, or `None` if missing or invalid."""
    path = Path(glb_path)
    try:
        file_size = path.stat().st_size
        with path.open("rb") as stream:
            head = stream.read(20)
            if len(head) < 20:
                return None
            magic, version, total_len, json_len, chunk_type = struct.unpack("<IIIII", head)
            if magic != GLB_MAGIC or version != GLB_VERSION or chunk_type != CHUNK_JSON:
                return None
            if json_len <= 0 or 20 + json_len > total_len or file_size < total_len:
                return None
            json_raw = stream.read(json_len)
            if len(json_raw) != json_len:
                return None
    except OSError:
        return None
    try:
        doc = json.loads(json_raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(doc, dict):
        return None
    asset = doc.get("asset")
    if not isinstance(asset, dict):
        return None
    extras = asset.get("extras")
    return extras if isinstance(extras, dict) else None
