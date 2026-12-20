"""Pure-Python Character Blueprint IR for MeshForge (Zero-bpy).

Represents a continuous, 100%-quad anatomical humanoid base mesh driven by
cross-section rings (torso/neck/head) and limb chains (arms/legs), plus
joint landmarks ready for Rigify Metarig fitting and reference image alignment.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

Vec3 = Tuple[float, float, float]


@dataclass
class TorsoSlice:
    """Horizontal anatomical cross-section of the torso, neck, or head."""

    z: float              # Height in meters (Z = 0 is floor)
    rx: float             # Half-width along +/-X
    ry_front: float       # Depth toward -Y (Front)
    ry_back: float        # Depth toward +Y (Back)
    cy: float = 0.0       # Center Y offset (captures spine S-curve)
    front_pinch: float = 0.0  # >0 sharpens front center (chin, nose bridge)
    chest_push: float = 0.0   # >0 adds subtle bilateral bust volume on front-sides
    region: str = "Torso"     # Vertex group name


@dataclass
class LimbRing:
    """Cross-section along a leg or arm chain (defined on Left / +X side, mirrored to -X)."""

    center: Vec3          # World center of this ring
    rx: float             # Radius along local X (width/thickness)
    ry: float             # Radius along local Y (front-back depth)
    region: str = "Limb"  # Vertex group name


@dataclass
class CharacterSpec:
    """Complete continuous humanoid base mesh specification."""

    name: str = "Anime_BaseMesh"
    height: float = 1.60
    torso_slices: List[TorsoSlice] = field(default_factory=list)
    leg_rings: List[LimbRing] = field(default_factory=list)   # Left (+X) leg, hip -> ankle
    arm_rings: List[LimbRing] = field(default_factory=list)   # Left (+X) arm, shoulder -> wrist
    # Indices in torso_slices where shoulder socket opens (bottom_idx, mid_idx, top_idx)
    shoulder_slice_idx: int = 8
    foot_length: float = 0.21
    foot_width: float = 0.082
    foot_height: float = 0.068
    hand_length: float = 0.145
    hand_width: float = 0.068
    # Reference image paths (optional, placed in MeshForge_References collection)
    ref_front: Optional[str] = None
    ref_side: Optional[str] = None
    ref_back: Optional[str] = None
    # Key anatomical landmarks (for Rigify Metarig fitting & diagnostics)
    joints: Dict[str, Vec3] = field(default_factory=dict)
    shade_smooth: bool = True
    clay_color: Tuple[float, float, float] = (0.82, 0.78, 0.75)
    # High-res / Sculpt refinement options (built directly on top of the clean quad base mesh)
    fingers: bool = False
    subdiv_levels: int = 0
    sculpt_anatomy: bool = False
    anatomy_strength: float = 1.0
    sculpt_gender: str = "male"
    auto_uv: bool = False
