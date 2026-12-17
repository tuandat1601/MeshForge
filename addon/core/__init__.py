"""MeshForge Zero-bpy Core exports."""

from .character_dsl import CharacterBuilder
from .character_ir import CharacterSpec, LimbRing, TorsoSlice
from .dsl import BUILTIN_MATERIALS, Model, PartBuilder
from .ir import AnchorSpec, ColorRGB, MaterialSpec, ModelSpec, PartSpec, Vec2, Vec3

__all__ = [
    "AnchorSpec",
    "BUILTIN_MATERIALS",
    "CharacterBuilder",
    "CharacterSpec",
    "ColorRGB",
    "LimbRing",
    "MaterialSpec",
    "Model",
    "ModelSpec",
    "PartBuilder",
    "PartSpec",
    "TorsoSlice",
    "Vec2",
    "Vec3",
]
