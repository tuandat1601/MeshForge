"""Fluent Modular Low-Poly DSL for MeshForge (Zero-bpy).

Model scripts live in `workspace/models/*.py` and define:

    def build_model(m):
        m.config("MyProp", ground=True)
        ...

The DSL resolves all relative anchors (`on_top_of`, `attach_side`, `in_front_of`,
`behind`, `below`) in pure Python so models can be validated without Blender.
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple, Union

from .ir import AnchorSpec, ColorRGB, MaterialSpec, ModelSpec, PartSpec, Vec2, Vec3

# Built-in stylized low-poly material presets
BUILTIN_MATERIALS: Dict[str, MaterialSpec] = {
    "default": MaterialSpec("default", (0.72, 0.74, 0.78), roughness=0.75, metallic=0.0),
    "wood": MaterialSpec("wood", (0.42, 0.25, 0.13), roughness=0.82, metallic=0.0),
    "dark_wood": MaterialSpec("dark_wood", (0.24, 0.13, 0.07), roughness=0.85, metallic=0.0),
    "metal": MaterialSpec("metal", (0.58, 0.62, 0.66), roughness=0.35, metallic=0.85),
    "dark_metal": MaterialSpec("dark_metal", (0.20, 0.22, 0.25), roughness=0.40, metallic=0.85),
    "gold": MaterialSpec("gold", (0.85, 0.65, 0.20), roughness=0.28, metallic=0.90),
    "fabric": MaterialSpec("fabric", (0.26, 0.36, 0.56), roughness=0.88, metallic=0.0),
    "cloth_red": MaterialSpec("cloth_red", (0.68, 0.16, 0.16), roughness=0.86, metallic=0.0),
    "cloth_blue": MaterialSpec("cloth_blue", (0.18, 0.34, 0.64), roughness=0.86, metallic=0.0),
    "cloth_green": MaterialSpec("cloth_green", (0.20, 0.48, 0.26), roughness=0.86, metallic=0.0),
    "leather": MaterialSpec("leather", (0.28, 0.16, 0.10), roughness=0.65, metallic=0.0),
    "skin": MaterialSpec("skin", (0.86, 0.66, 0.52), roughness=0.72, metallic=0.0),
    "hair": MaterialSpec("hair", (0.15, 0.11, 0.09), roughness=0.78, metallic=0.0),
    "eye": MaterialSpec("eye", (0.04, 0.04, 0.05), roughness=0.12, metallic=0.0),
    "eye_white": MaterialSpec("eye_white", (0.94, 0.94, 0.96), roughness=0.20, metallic=0.0),
    "plastic": MaterialSpec("plastic", (0.82, 0.84, 0.86), roughness=0.42, metallic=0.0),
    "stone": MaterialSpec("stone", (0.48, 0.49, 0.50), roughness=0.92, metallic=0.0),
    "glow": MaterialSpec("glow", (0.35, 0.85, 1.00), roughness=0.20, metallic=0.0, emission=2.5),
    "glass": MaterialSpec("glass", (0.88, 0.94, 0.96), roughness=0.08, metallic=0.0, transmission=0.88, alpha=0.35),
}


def _to_taper(value: Union[float, Vec2]) -> Vec2:
    if isinstance(value, (int, float)):
        v = float(value)
        return (v, v)
    return (float(value[0]), float(value[1]))


def _part_local_half_extents(part: PartSpec) -> Vec3:
    """Compute half-extents (hx, hy, hz) of a part in its own local space."""
    if part.kind in ("box", "wedge"):
        hx, hy, hz = part.size[0] * 0.5, part.size[1] * 0.5, part.size[2] * 0.5
    elif part.kind == "cylinder":
        hx = hy = part.radius
        hz = part.height * 0.5
    elif part.kind == "cone":
        r = max(part.radius, part.radius_top)
        hx = hy = r
        hz = part.height * 0.5
    elif part.kind == "sphere":
        hx = hy = hz = part.radius
    elif part.kind == "lathe":
        if part.profile:
            max_r = max(abs(r) for r, _ in part.profile)
            zs = [z for _, z in part.profile]
            hx = hy = max_r
            hz = max((max(zs) - min(zs)) * 0.5, 0.01)
        else:
            hx = hy = hz = 0.1
    elif part.kind == "tube":
        if part.points:
            xs = [p[0] for p in part.points]
            ys = [p[1] for p in part.points]
            zs = [p[2] for p in part.points]
            hx = max((max(xs) - min(xs)) * 0.5 + part.radius, part.radius)
            hy = max((max(ys) - min(ys)) * 0.5 + part.radius, part.radius)
            hz = max((max(zs) - min(zs)) * 0.5 + part.radius, part.radius)
        else:
            hx = hy = hz = part.radius
    elif part.kind == "text":
        n_chars = max(len(part.text_body), 1)
        hx = part.text_size * 0.35 * n_chars
        hy = max(part.text_depth * 0.5, 0.01)
        hz = part.text_size * 0.5
    else:
        hx = hy = hz = 0.1

    # Expand conservatively if taper > 1.0
    max_sx = 1.0
    max_sy = 1.0
    for taper in (part.taper_top, part.taper_bottom):
        if taper is not None:
            max_sx = max(max_sx, taper[0])
            max_sy = max(max_sy, taper[1])
    return (hx * max_sx, hy * max_sy, hz)


def _part_local_center_offset(part: PartSpec) -> Vec3:
    """Compute local-space center offset of a part's geometry relative to its origin."""
    if part.kind == "tube" and part.points:
        xs = [p[0] for p in part.points]
        ys = [p[1] for p in part.points]
        zs = [p[2] for p in part.points]
        return (
            (min(xs) + max(xs)) * 0.5,
            (min(ys) + max(ys)) * 0.5,
            (min(zs) + max(zs)) * 0.5,
        )
    return (0.0, 0.0, 0.0)


def _rotate_vec(vec: Vec3, rot_deg: Vec3) -> Vec3:
    """Rotate a 3D vector by XYZ Euler angles in degrees (Rz * Ry * Rx)."""
    if vec == (0.0, 0.0, 0.0) or rot_deg == (0.0, 0.0, 0.0):
        return vec
    rx, ry, rz = (math.radians(a) for a in rot_deg)
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    vx, vy, vz = vec
    r00 = cy * cz
    r01 = cz * sx * sy - cx * sz
    r02 = cx * cz * sy + sx * sz
    r10 = cy * sz
    r11 = cx * cz + sx * sy * sz
    r12 = cx * sy * sz - cz * sx
    r20 = -sy
    r21 = cy * sx
    r22 = cx * cy
    return (
        r00 * vx + r01 * vy + r02 * vz,
        r10 * vx + r11 * vy + r12 * vz,
        r20 * vx + r21 * vy + r22 * vz,
    )


def _rotated_half_extents(half: Vec3, rot_deg: Vec3) -> Vec3:
    """Approximate world-space AABB half-extents after XYZ Euler rotation."""
    rx, ry, rz = (math.radians(a) for a in rot_deg)
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)

    # Rotation matrix R = Rz * Ry * Rx
    r00 = cy * cz
    r01 = cz * sx * sy - cx * sz
    r02 = cx * cz * sy + sx * sz
    r10 = cy * sz
    r11 = cx * cz + sx * sy * sz
    r12 = cx * sy * sz - cz * sx
    r20 = -sy
    r21 = cy * sx
    r22 = cx * cy

    hx, hy, hz = half
    wx = abs(r00) * hx + abs(r01) * hy + abs(r02) * hz
    wy = abs(r10) * hx + abs(r11) * hy + abs(r12) * hz
    wz = abs(r20) * hx + abs(r21) * hy + abs(r22) * hz
    return (wx, wy, wz)


class PartBuilder:
    """Fluent builder wrapper around a PartSpec."""

    def __init__(self, spec: PartSpec, model: "Model") -> None:
        self.spec = spec
        self._model = model

    @property
    def name(self) -> str:
        return self.spec.name

    def at(self, x: float, y: float, z: float) -> "PartBuilder":
        self.spec.loc = (float(x), float(y), float(z))
        self.spec.anchor = None
        return self

    def rot(self, rx: float = 0.0, ry: float = 0.0, rz: float = 0.0) -> "PartBuilder":
        self.spec.rot = (float(rx), float(ry), float(rz))
        return self

    def taper(self, top: Union[float, Vec2], bottom: Optional[Union[float, Vec2]] = None) -> "PartBuilder":
        self.spec.taper_top = _to_taper(top)
        if bottom is not None:
            self.spec.taper_bottom = _to_taper(bottom)
        return self

    def taper_bottom(self, bottom: Union[float, Vec2]) -> "PartBuilder":
        self.spec.taper_bottom = _to_taper(bottom)
        return self

    def bevel(self, width: float = 0.01, segments: int = 1) -> "PartBuilder":
        self.spec.bevel = max(0.0, float(width))
        self.spec.bevel_segments = max(1, int(segments))
        return self

    def mirror_x(self, enabled: bool = True) -> "PartBuilder":
        self.spec.mirror_x = bool(enabled)
        return self

    def mat(self, material_name: str) -> "PartBuilder":
        self.spec.material = str(material_name)
        return self

    def shade(self, mode: str = "auto", sharp_angle: float = 35.0) -> "PartBuilder":
        if mode not in ("auto", "flat", "smooth"):
            raise ValueError(f"Unknown shade mode '{mode}'. Use 'auto', 'flat', or 'smooth'.")
        self.spec.shade = mode
        self.spec.sharp_angle = float(sharp_angle)
        return self

    def _target_name(self, other: Union[str, "PartBuilder"]) -> str:
        return other.name if isinstance(other, PartBuilder) else str(other)

    def on_top_of(
        self,
        other: Union[str, "PartBuilder"],
        overlap: float = 0.005,
        offset: Vec3 = (0.0, 0.0, 0.0),
    ) -> "PartBuilder":
        self.spec.anchor = AnchorSpec(
            target=self._target_name(other),
            relation="top",
            overlap=float(overlap),
            offset=(float(offset[0]), float(offset[1]), float(offset[2])),
        )
        return self

    def below(
        self,
        other: Union[str, "PartBuilder"],
        overlap: float = 0.005,
        offset: Vec3 = (0.0, 0.0, 0.0),
    ) -> "PartBuilder":
        self.spec.anchor = AnchorSpec(
            target=self._target_name(other),
            relation="bottom",
            overlap=float(overlap),
            offset=(float(offset[0]), float(offset[1]), float(offset[2])),
        )
        return self

    def attach_side(
        self,
        other: Union[str, "PartBuilder"],
        side: str = "L",
        overlap: float = 0.005,
        offset: Vec3 = (0.0, 0.0, 0.0),
        align_z: str = "center",
    ) -> "PartBuilder":
        s = side.upper()
        if s in ("L", "LEFT", "+X"):
            relation = "left"
        elif s in ("R", "RIGHT", "-X"):
            relation = "right"
        else:
            raise ValueError(f"Invalid side '{side}'. Use 'L' (+X) or 'R' (-X).")
        self.spec.anchor = AnchorSpec(
            target=self._target_name(other),
            relation=relation,
            overlap=float(overlap),
            offset=(float(offset[0]), float(offset[1]), float(offset[2])),
            align_z=align_z,
        )
        return self

    def in_front_of(
        self,
        other: Union[str, "PartBuilder"],
        overlap: float = 0.005,
        offset: Vec3 = (0.0, 0.0, 0.0),
        align_z: str = "center",
    ) -> "PartBuilder":
        self.spec.anchor = AnchorSpec(
            target=self._target_name(other),
            relation="front",
            overlap=float(overlap),
            offset=(float(offset[0]), float(offset[1]), float(offset[2])),
            align_z=align_z,
        )
        return self

    def behind(
        self,
        other: Union[str, "PartBuilder"],
        overlap: float = 0.005,
        offset: Vec3 = (0.0, 0.0, 0.0),
        align_z: str = "center",
    ) -> "PartBuilder":
        self.spec.anchor = AnchorSpec(
            target=self._target_name(other),
            relation="back",
            overlap=float(overlap),
            offset=(float(offset[0]), float(offset[1]), float(offset[2])),
            align_z=align_z,
        )
        return self


class Model:
    """Top-level DSL entry point passed to `def build_model(m):`."""

    def __init__(self, name: str = "MeshForge_Model") -> None:
        self._name = name
        self._origin_ground = True
        self._join_mesh = False
        self._weighted_normals = True
        self._auto_uv = False
        self._parts: List[PartSpec] = []
        self._part_map: Dict[str, PartBuilder] = {}
        self._materials: Dict[str, MaterialSpec] = dict(BUILTIN_MATERIALS)

    def config(
        self,
        name: str = "MeshForge_Model",
        ground: bool = True,
        join_mesh: bool = False,
        weighted_normals: bool = True,
        auto_uv: bool = False,
    ) -> "Model":
        self._name = str(name)
        self._origin_ground = bool(ground)
        self._join_mesh = bool(join_mesh)
        self._weighted_normals = bool(weighted_normals)
        self._auto_uv = bool(auto_uv)
        return self

    def material(
        self,
        name: str,
        color: ColorRGB,
        roughness: float = 0.75,
        metallic: float = 0.0,
        emission: float = 0.0,
        transmission: float = 0.0,
        alpha: float = 1.0,
    ) -> str:
        self._materials[name] = MaterialSpec(
            name=name,
            color=(float(color[0]), float(color[1]), float(color[2])),
            roughness=float(roughness),
            metallic=float(metallic),
            emission=float(emission),
            transmission=float(transmission),
            alpha=float(alpha),
        )
        return name

    def _register(self, spec: PartSpec) -> PartBuilder:
        if spec.name in self._part_map:
            raise ValueError(f"Duplicate part name '{spec.name}' in model '{self._name}'.")
        self._parts.append(spec)
        builder = PartBuilder(spec, self)
        self._part_map[spec.name] = builder
        return builder

    def part(self, name: str) -> PartBuilder:
        if name not in self._part_map:
            raise KeyError(f"Unknown part '{name}' in model '{self._name}'.")
        return self._part_map[name]

    def box(
        self,
        name: str,
        size: Vec3 = (0.2, 0.2, 0.2),
        at: Vec3 = (0.0, 0.0, 0.0),
        rot: Vec3 = (0.0, 0.0, 0.0),
        mat: str = "default",
    ) -> PartBuilder:
        return self._register(
            PartSpec(
                name=name,
                kind="box",
                size=(float(size[0]), float(size[1]), float(size[2])),
                loc=(float(at[0]), float(at[1]), float(at[2])),
                rot=(float(rot[0]), float(rot[1]), float(rot[2])),
                material=mat,
            )
        )

    def wedge(
        self,
        name: str,
        size: Vec3 = (0.2, 0.2, 0.2),
        at: Vec3 = (0.0, 0.0, 0.0),
        rot: Vec3 = (0.0, 0.0, 0.0),
        mat: str = "default",
    ) -> PartBuilder:
        """Triangular prism / wedge sloping from back (+Y) down to front (-Y)."""
        return self._register(
            PartSpec(
                name=name,
                kind="wedge",
                size=(float(size[0]), float(size[1]), float(size[2])),
                loc=(float(at[0]), float(at[1]), float(at[2])),
                rot=(float(rot[0]), float(rot[1]), float(rot[2])),
                material=mat,
            )
        )

    def cylinder(
        self,
        name: str,
        radius: float = 0.08,
        height: float = 0.3,
        segments: int = 8,
        at: Vec3 = (0.0, 0.0, 0.0),
        rot: Vec3 = (0.0, 0.0, 0.0),
        mat: str = "default",
    ) -> PartBuilder:
        return self._register(
            PartSpec(
                name=name,
                kind="cylinder",
                radius=float(radius),
                height=float(height),
                segments=max(3, int(segments)),
                loc=(float(at[0]), float(at[1]), float(at[2])),
                rot=(float(rot[0]), float(rot[1]), float(rot[2])),
                material=mat,
            )
        )

    def cone(
        self,
        name: str,
        radius_bottom: float = 0.12,
        radius_top: float = 0.0,
        height: float = 0.25,
        segments: int = 8,
        at: Vec3 = (0.0, 0.0, 0.0),
        rot: Vec3 = (0.0, 0.0, 0.0),
        mat: str = "default",
    ) -> PartBuilder:
        return self._register(
            PartSpec(
                name=name,
                kind="cone",
                radius=float(radius_bottom),
                radius_top=float(radius_top),
                height=float(height),
                segments=max(3, int(segments)),
                loc=(float(at[0]), float(at[1]), float(at[2])),
                rot=(float(rot[0]), float(rot[1]), float(rot[2])),
                material=mat,
            )
        )

    def sphere(
        self,
        name: str,
        radius: float = 0.12,
        segments: int = 10,
        rings: int = 6,
        at: Vec3 = (0.0, 0.0, 0.0),
        rot: Vec3 = (0.0, 0.0, 0.0),
        mat: str = "default",
    ) -> PartBuilder:
        return self._register(
            PartSpec(
                name=name,
                kind="sphere",
                radius=float(radius),
                segments=max(4, int(segments)),
                rings=max(3, int(rings)),
                loc=(float(at[0]), float(at[1]), float(at[2])),
                rot=(float(rot[0]), float(rot[1]), float(rot[2])),
                material=mat,
                shade="smooth",
            )
        )

    def lathe(
        self,
        name: str,
        profile: List[Vec2],
        segments: int = 12,
        closed: bool = True,
        at: Vec3 = (0.0, 0.0, 0.0),
        rot: Vec3 = (0.0, 0.0, 0.0),
        mat: str = "default",
    ) -> PartBuilder:
        """Revolve a 2D (radius, z) profile around the Z axis (ideal for hollow funnels, vases, collars)."""
        pts = [(float(r), float(z)) for r, z in profile]
        # Recenter profile vertically around Z=0 so anchors align cleanly
        if pts:
            zs = [z for _, z in pts]
            mid_z = (min(zs) + max(zs)) * 0.5
            pts = [(r, z - mid_z) for r, z in pts]
        return self._register(
            PartSpec(
                name=name,
                kind="lathe",
                profile=pts,
                closed_profile=bool(closed),
                segments=max(3, int(segments)),
                loc=(float(at[0]), float(at[1]), float(at[2])),
                rot=(float(rot[0]), float(rot[1]), float(rot[2])),
                material=mat,
            )
        )

    def tube(
        self,
        name: str,
        points: List[Vec3],
        radius: float = 0.025,
        segments: int = 8,
        at: Vec3 = (0.0, 0.0, 0.0),
        rot: Vec3 = (0.0, 0.0, 0.0),
        mat: str = "default",
    ) -> PartBuilder:
        """Sweep a circular pipe along a 3D polyline (ideal for bent pipes, glass tubes, handles)."""
        pts = [(float(p[0]), float(p[1]), float(p[2])) for p in points]
        return self._register(
            PartSpec(
                name=name,
                kind="tube",
                points=pts,
                radius=float(radius),
                segments=max(3, int(segments)),
                loc=(float(at[0]), float(at[1]), float(at[2])),
                rot=(float(rot[0]), float(rot[1]), float(rot[2])),
                material=mat,
            )
        )

    def text(
        self,
        name: str,
        body: str,
        size: float = 0.22,
        depth: float = 0.03,
        bevel: float = 0.004,
        at: Vec3 = (0.0, 0.0, 0.0),
        rot: Vec3 = (0.0, 0.0, 0.0),
        mat: str = "default",
    ) -> PartBuilder:
        """Extruded 3D text emblem facing -Y (front) by default."""
        return self._register(
            PartSpec(
                name=name,
                kind="text",
                text_body=str(body),
                text_size=float(size),
                text_depth=float(depth),
                bevel=max(0.0, float(bevel)),
                loc=(float(at[0]), float(at[1]), float(at[2])),
                rot=(float(rot[0]), float(rot[1]), float(rot[2])),
                material=mat,
            )
        )

    def resolve(self) -> ModelSpec:
        """Resolve all relative anchors into world centers and ground to Z = 0."""
        resolved_loc: Dict[str, Vec3] = {}
        resolved_half: Dict[str, Vec3] = {}
        resolved_off: Dict[str, Vec3] = {}

        # Precompute world-space half extents and local center offsets for each part
        for p in self._parts:
            resolved_half[p.name] = _rotated_half_extents(_part_local_half_extents(p), p.rot)
            resolved_off[p.name] = _rotate_vec(_part_local_center_offset(p), p.rot)

        # Resolve anchors in declaration order (supports chained anchors)
        for p in self._parts:
            off_x, off_y, off_z = resolved_off[p.name]
            if p.anchor is None:
                resolved_loc[p.name] = (p.loc[0] + off_x, p.loc[1] + off_y, p.loc[2] + off_z)
                continue

            anc = p.anchor
            if anc.target not in resolved_loc:
                raise ValueError(
                    f"Part '{p.name}' anchors to '{anc.target}', which has not been defined earlier."
                )

            tx, ty, tz = resolved_loc[anc.target]
            thx, thy, thz = resolved_half[anc.target]
            phx, phy, phz = resolved_half[p.name]
            ox, oy, oz = anc.offset
            ov = anc.overlap

            # Optional vertical alignment for horizontal relations
            if anc.align_z == "top":
                base_z = (tz + thz) - phz
            elif anc.align_z == "bottom":
                base_z = (tz - thz) + phz
            else:
                base_z = tz

            if anc.relation == "top":
                nx = tx + ox
                ny = ty + oy
                nz = tz + thz + phz - ov + oz
            elif anc.relation == "bottom":
                nx = tx + ox
                ny = ty + oy
                nz = tz - thz - phz + ov + oz
            elif anc.relation == "left":  # +X
                nx = tx + thx + phx - ov + ox
                ny = ty + oy
                nz = base_z + oz
            elif anc.relation == "right":  # -X
                nx = tx - thx - phx + ov + ox
                ny = ty + oy
                nz = base_z + oz
            elif anc.relation == "front":  # -Y
                nx = tx + ox
                ny = ty - thy - phy + ov + oy
                nz = base_z + oz
            elif anc.relation == "back":  # +Y
                nx = tx + ox
                ny = ty + thy + phy - ov + oy
                nz = base_z + oz
            else:
                raise ValueError(f"Unknown anchor relation '{anc.relation}'.")

            resolved_loc[p.name] = (nx, ny, nz)
            p.loc = (nx - off_x, ny - off_y, nz - off_z)

        # Compute overall bounding box (including mirrored X copies)
        if not self._parts:
            return ModelSpec(
                name=self._name,
                parts=[],
                materials=dict(self._materials),
                origin_ground=self._origin_ground,
                join_mesh=self._join_mesh,
                weighted_normals=self._weighted_normals,
                auto_uv=self._auto_uv,
            )

        min_x = min_y = min_z = float("inf")
        max_x = max_y = max_z = float("-inf")
        for p in self._parts:
            cx, cy, cz = resolved_loc[p.name]
            hx, hy, hz = resolved_half[p.name]
            xs = [cx, -cx] if p.mirror_x else [cx]
            for x in xs:
                min_x = min(min_x, x - hx)
                max_x = max(max_x, x + hx)
            min_y = min(min_y, cy - hy)
            max_y = max(max_y, cy + hy)
            min_z = min(min_z, cz - hz)
            max_z = max(max_z, cz + hz)

        # Ground model so lowest point touches Z = 0
        if self._origin_ground and math.isfinite(min_z) and abs(min_z) > 1e-6:
            shift_z = -min_z
            for p in self._parts:
                p.loc = (p.loc[0], p.loc[1], p.loc[2] + shift_z)
            min_z = 0.0
            max_z += shift_z

        return ModelSpec(
            name=self._name,
            parts=list(self._parts),
            materials=dict(self._materials),
            origin_ground=self._origin_ground,
            join_mesh=self._join_mesh,
            weighted_normals=self._weighted_normals,
            auto_uv=self._auto_uv,
            bounds_min=(round(min_x, 4), round(min_y, 4), round(min_z, 4)),
            bounds_max=(round(max_x, 4), round(max_y, 4), round(max_z, 4)),
        )
