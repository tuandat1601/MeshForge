"""Pure-Python Intermediate Representation (IR) for MeshForge.

Zero-bpy by design: can be imported, validated, and unit-tested with plain Python.
Coordinate convention (synced with AnimForge & Blender/Rigify):
  - Units: meters (1.0 = 1m)
  - Front = -Y, Back = +Y, Up = +Z, Left = +X, Right = -X
  - Origin at ground center (0, 0, 0), lowest vertex rests on Z = 0 when grounded.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

Vec3 = Tuple[float, float, float]
Vec2 = Tuple[float, float]
ColorRGB = Tuple[float, float, float]


@dataclass
class MaterialSpec:
    """Stylized PBR material definition for low-poly palette rendering."""

    name: str
    color: ColorRGB = (0.75, 0.75, 0.75)
    roughness: float = 0.75
    metallic: float = 0.0
    emission: float = 0.0
    transmission: float = 0.0
    alpha: float = 1.0


@dataclass
class AnchorSpec:
    """Relative placement constraint against another named part."""

    target: str
    relation: str  # "top" | "bottom" | "left" | "right" | "front" | "back"
    overlap: float = 0.005
    offset: Vec3 = (0.0, 0.0, 0.0)
    align_z: str = "center"  # "center" | "top" | "bottom" (for side/front/back)


@dataclass
class PartSpec:
    """Single modular low-poly part."""

    name: str
    kind: str  # "box" | "cylinder" | "cone" | "sphere" | "wedge" | "lathe" | "tube" | "text"
    # Dimensions (in meters)
    size: Vec3 = (0.2, 0.2, 0.2)  # (width_x, depth_y, height_z) for box/wedge
    radius: float = 0.1           # radius (or bottom radius for cone / tube radius)
    radius_top: float = 0.0       # top radius for cone (0.0 = pointed)
    height: float = 0.2           # height along Z for cylinder/cone
    segments: int = 8             # radial segments for cylinder/cone/sphere/lathe/tube
    rings: int = 6                # ring count for sphere

    # Extended geometry payloads (v0.1.5)
    profile: List[Vec2] = field(default_factory=list)   # lathe: [(radius, z), ...]
    closed_profile: bool = True                         # lathe: connect last point back to first
    points: List[Vec3] = field(default_factory=list)    # tube: [(x, y, z), ...] in local space
    text_body: str = ""                                 # text: string to extrude
    text_size: float = 0.2                              # text: height in meters
    text_depth: float = 0.03                            # text: extrusion thickness

    # Transform (world-space center & Euler XYZ degrees)
    loc: Vec3 = (0.0, 0.0, 0.0)
    rot: Vec3 = (0.0, 0.0, 0.0)

    # Low-poly shaping modifiers
    taper_top: Optional[Vec2] = None     # (sx, sy) scale applied to top verts
    taper_bottom: Optional[Vec2] = None  # (sx, sy) scale applied to bottom verts
    bevel: float = 0.0                   # bevel width in meters (0 = off)
    bevel_segments: int = 1
    mirror_x: bool = False               # mirror copy across X = 0

    # Shading & normals (Blender 5.0+ sharp-edge compatible)
    shade: str = "auto"          # "auto" | "flat" | "smooth"
    sharp_angle: float = 35.0    # degrees, used when shade == "auto"

    # Surface material key (references ModelSpec.materials)
    material: str = "default"

    # Optional relative placement anchor (resolved into `loc` by Model.resolve())
    anchor: Optional[AnchorSpec] = None

    # Optional metadata
    parent_group: str = ""


@dataclass
class ModelSpec:
    """Complete resolved model specification consumed by mesh_adapter."""

    name: str = "MeshForge_Model"
    parts: List[PartSpec] = field(default_factory=list)
    materials: Dict[str, MaterialSpec] = field(default_factory=dict)
    origin_ground: bool = True
    join_mesh: bool = False  # Keep separate parts by default (clean inspection/editing)
    weighted_normals: bool = True
    auto_uv: bool = False    # Reserved for v0.2 material/UV pass
    bounds_min: Vec3 = (0.0, 0.0, 0.0)
    bounds_max: Vec3 = (0.0, 0.0, 0.0)

    def part_count(self) -> int:
        return sum(2 if p.mirror_x else 1 for p in self.parts)
