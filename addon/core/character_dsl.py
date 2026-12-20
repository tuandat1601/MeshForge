"""Fluent Character Base Mesh DSL for MeshForge (Zero-bpy).

Model scripts can define `def build_character(c):` to generate a continuous,
100%-quad anatomical low-poly humanoid base mesh calibrated to a turnaround sheet.
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

from .character_ir import CharacterSpec, LimbRing, TorsoSlice, Vec3


class CharacterBuilder:
    """Parametric humanoid base-mesh builder driven by anatomical landmarks."""

    def __init__(self, name: str = "Character_Base") -> None:
        self._spec = CharacterSpec(name=name)

    def config(
        self,
        name: str = "Character_Base",
        height: float = 1.60,
        shade_smooth: bool = True,
        clay_color: Tuple[float, float, float] = (0.82, 0.78, 0.75),
        auto_uv: bool = False,
    ) -> "CharacterBuilder":
        self._spec.name = str(name)
        self._spec.height = float(height)
        self._spec.shade_smooth = bool(shade_smooth)
        self._spec.clay_color = (float(clay_color[0]), float(clay_color[1]), float(clay_color[2]))
        self._spec.auto_uv = bool(auto_uv)
        return self

    def references(
        self,
        front: Optional[str] = None,
        side: Optional[str] = None,
        back: Optional[str] = None,
    ) -> "CharacterBuilder":
        self._spec.ref_front = front
        self._spec.ref_side = side
        self._spec.ref_back = back
        return self

    def sculpt(
        self,
        subdiv_levels: int = 2,
        anatomy: bool = True,
        strength: float = 1.0,
        gender: str = "male",
        fingers: bool = True,
    ) -> "CharacterBuilder":
        """Enable Stage-2 high-res Subdivision + Procedural Anatomical Sculpting on top of the base mesh."""
        self._spec.subdiv_levels = max(0, min(int(subdiv_levels), 3))
        self._spec.sculpt_anatomy = bool(anatomy)
        self._spec.anatomy_strength = float(strength)
        self._spec.sculpt_gender = str(gender)
        self._spec.fingers = bool(fingers)
        return self

    def anime_female(
        self,
        height: Optional[float] = None,
        head_scale: float = 1.0,
        shoulder_width: float = 0.285,
        waist_width: float = 0.185,
        hip_width: float = 0.265,
        bust_depth: float = 0.025,
        arm_angle_deg: float = 47.0,
        leg_stance_x: float = 0.082,
    ) -> "CharacterBuilder":
        """Build a 6-head stylized anime female low-poly base mesh (A-pose, Z=0 grounded)."""
        return self.humanoid(
            archetype="teen_female",
            height=height,
            head_scale=head_scale,
            shoulder_width=shoulder_width,
            waist_width=waist_width,
            hip_width=hip_width,
            bust_depth=bust_depth,
            arm_angle_deg=arm_angle_deg,
            leg_stance_x=leg_stance_x,
        )

    def humanoid(
        self,
        archetype: str = "teen_female",
        height: Optional[float] = None,
        head_scale: Optional[float] = None,
        shoulder_width: Optional[float] = None,
        waist_width: Optional[float] = None,
        hip_width: Optional[float] = None,
        bust_depth: Optional[float] = None,
        arm_angle_deg: float = 47.0,
        leg_stance_x: Optional[float] = None,
    ) -> "CharacterBuilder":
        """Build a continuous 100%-quad low-poly humanoid base mesh for any age/gender archetype.

        Supported archetypes:
          - 'child'        : ~1.12m, 4.5-head ratio, soft proportions, shorter fuller limbs
          - 'teen_female'  : ~1.60m, 6.0-head anime teen female (slim waist, gentle bust)
          - 'teen_male'    : ~1.68m, 6.5-head anime teen male (broader shoulders, flat chest)
          - 'adult_female' : ~1.70m, 7.2-head adult female (longer legs, hourglass curves)
          - 'adult_male'   : ~1.82m, 7.6-head adult male (broad V-taper shoulders, athletic)
        """
        presets: Dict[str, Dict[str, float]] = {
            "child": {
                "height": 1.12,
                "head_scale": 1.48,       # Big cute 4.5-head ratio
                "shoulder_width": 0.295,  # Normalized to 1.60m scale before s
                "waist_width": 0.245,     # Soft straight child torso
                "hip_width": 0.260,
                "bust_depth": 0.0,
                "chest_depth": 0.088,
                "neck_rx": 0.048,
                "limb_bulk": 1.12,        # Slightly chubbier child limbs
                "glute_back": 0.098,
                "chin_pinch": 0.16,       # Rounder child cheeks/chin
                "leg_stance_x": 0.082,
                "crotch_frac": 0.435,     # Shorter legs, longer torso/head
                "neck_frac": 0.775,
                "chin_frac": 0.805,
            },
            "teen_female": {
                "height": 1.60,
                "head_scale": 1.18,
                "shoulder_width": 0.290,
                "waist_width": 0.188,
                "hip_width": 0.272,
                "bust_depth": 0.022,
                "chest_depth": 0.088,
                "neck_rx": 0.042,
                "limb_bulk": 1.00,
                "glute_back": 0.112,
                "chin_pinch": 0.30,
                "leg_stance_x": 0.088,
                "crotch_frac": 0.468,
                "neck_frac": 0.822,
                "chin_frac": 0.864,
            },
            "teen_male": {
                "height": 1.68,
                "head_scale": 1.10,
                "shoulder_width": 0.355,  # Broader male teen shoulders
                "waist_width": 0.232,     # Straighter torso
                "hip_width": 0.258,       # Narrower hips than female
                "bust_depth": 0.0,
                "chest_depth": 0.096,
                "neck_rx": 0.049,
                "limb_bulk": 1.06,
                "glute_back": 0.098,
                "chin_pinch": 0.22,
                "leg_stance_x": 0.092,
                "crotch_frac": 0.472,
                "neck_frac": 0.828,
                "chin_frac": 0.868,
            },
            "adult_female": {
                "height": 1.70,
                "head_scale": 0.98,       # Mature 7.2-head ratio
                "shoulder_width": 0.305,
                "waist_width": 0.186,     # Defined hourglass waist
                "hip_width": 0.298,       # Fuller mature hips
                "bust_depth": 0.036,      # Fuller bust
                "chest_depth": 0.090,
                "neck_rx": 0.040,
                "limb_bulk": 0.98,
                "glute_back": 0.124,
                "chin_pinch": 0.32,
                "leg_stance_x": 0.088,
                "crotch_frac": 0.482,     # Longer elegant legs
                "neck_frac": 0.838,
                "chin_frac": 0.882,
            },
            "adult_male": {
                "height": 1.80,
                "head_scale": 0.93,       # Classic 7.5-head athletic male turnaround
                "shoulder_width": 0.430,  # Broad V-taper deltoid/shoulder span
                "waist_width": 0.258,     # Athletic V-taper waist
                "hip_width": 0.282,       # Solid athletic pelvis
                "bust_depth": 0.0,
                "chest_depth": 0.112,     # Deep muscular ribcage/pecs
                "neck_rx": 0.054,         # Strong masculine neck
                "limb_bulk": 1.18,        # Athletic quads, calves, biceps
                "glute_back": 0.108,      # Rounded athletic glutes (Side/Back ref)
                "chin_pinch": 0.14,       # Squarer masculine jaw
                "leg_stance_x": 0.092,    # Clean natural stance matching turnaround
                "crotch_frac": 0.476,
                "neck_frac": 0.838,
                "chin_frac": 0.878,
            },
        }
        if archetype not in presets:
            raise ValueError(f"Unknown archetype '{archetype}'. Choose from: {list(presets.keys())}")

        p = presets[archetype]
        H = float(height) if height is not None else p["height"]
        self._spec.height = H
        s = H / 1.60

        sh_rx = ((shoulder_width if shoulder_width is not None else p["shoulder_width"]) * 0.5) * s
        wa_rx = ((waist_width if waist_width is not None else p["waist_width"]) * 0.5) * s
        hi_rx = ((hip_width if hip_width is not None else p["hip_width"]) * 0.5) * s
        bd = bust_depth if bust_depth is not None else p["bust_depth"]
        cd = p["chest_depth"]
        hs = (head_scale if head_scale is not None else p["head_scale"]) * s
        lb = p["limb_bulk"]
        n_rx = p["neck_rx"] * s
        glute_b = p["glute_back"] * s
        c_pinch = p["chin_pinch"]
        ls_x = leg_stance_x if leg_stance_x is not None else p["leg_stance_x"]

        # Vertical landmark mapping (adapts smoothly from 4.5-head child to 7.6-head adult!)
        z_crotch = p["crotch_frac"] * H
        z_neck0 = p["neck_frac"] * H
        z_chin = p["chin_frac"] * H
        torso_span = z_neck0 - z_crotch
        head_span = H - z_chin

        def _tz(t: float) -> float:
            return z_crotch + t * torso_span

        def _hz(t: float) -> float:
            return z_chin + t * head_span

        # --- Continuous Torso + Neck + Head cross-sections (12-vert rings) ---
        slices: List[TorsoSlice] = [
            # 0: Pelvis bottom (V-loop crotch split)
            TorsoSlice(z=_tz(0.00), rx=hi_rx * 0.96, ry_front=0.078 * s, ry_back=glute_b * 0.86, cy=0.005 * s, region="Pelvis"),
            # 1: Lower hip / glute fullness
            TorsoSlice(z=_tz(0.13), rx=hi_rx * 1.02, ry_front=0.084 * s, ry_back=glute_b, cy=0.008 * s, region="Pelvis"),
            # 2: Upper hip / iliac crest
            TorsoSlice(z=_tz(0.26), rx=hi_rx * 0.93, ry_front=0.082 * s, ry_back=glute_b * 0.86, cy=0.002 * s, region="Pelvis"),
            # 3: Lower waist
            TorsoSlice(z=_tz(0.38), rx=wa_rx * 1.04, ry_front=0.076 * s, ry_back=0.080 * s, cy=-0.004 * s, region="Waist"),
            # 4: Narrowest waist
            TorsoSlice(z=_tz(0.48), rx=wa_rx * 0.98, ry_front=0.076 * s, ry_back=0.078 * s, cy=-0.005 * s, region="Waist"),
            # 5: Under-bust / lower ribcage (smooth athletic lats/V-taper transition)
            TorsoSlice(z=_tz(0.60), rx=wa_rx * 1.05 + (sh_rx - wa_rx) * 0.44, ry_front=(cd * 0.96 + bd * 0.45) * s, ry_back=cd * 0.98 * s, cy=-0.002 * s, chest_push=bd * 0.35 * s, region="Chest"),
            # 6: Bust / pectorals / mid-chest
            TorsoSlice(z=_tz(0.72), rx=sh_rx * 0.89, ry_front=(cd + bd * 0.72) * s, ry_back=cd * 1.02 * s, cy=0.000 * s, chest_push=bd * 0.65 * s, region="Chest"),
            # 7: Armpit / lower shoulder socket
            TorsoSlice(z=_tz(0.81), rx=sh_rx * 0.96, ry_front=cd * 0.96 * s, ry_back=cd * 1.00 * s, cy=0.002 * s, region="Chest"),
            # 8: Mid shoulder socket (arm center)
            TorsoSlice(z=_tz(0.89), rx=sh_rx * 1.00, ry_front=cd * 0.84 * s, ry_back=cd * 0.88 * s, cy=0.004 * s, region="Chest"),
            # 9: Top shoulder / trapezius slope
            TorsoSlice(z=_tz(0.96), rx=sh_rx * 0.72, ry_front=cd * 0.66 * s, ry_back=cd * 0.72 * s, cy=0.004 * s, region="Neck"),
            # 10: Neck base
            TorsoSlice(z=z_neck0, rx=n_rx, ry_front=n_rx * 1.00, ry_back=n_rx * 1.08, cy=0.002 * s, region="Neck"),
            # 11: Neck top (under jaw)
            TorsoSlice(z=z_neck0 + (z_chin - z_neck0) * 0.62, rx=n_rx * 0.94, ry_front=n_rx * 0.98, ry_back=n_rx * 1.08, cy=-0.004 * s, region="Neck"),
            # 12: Chin / lower jaw
            TorsoSlice(z=_hz(0.00), rx=0.064 * hs, ry_front=0.084 * hs, ry_back=0.072 * hs, cy=-0.008 * hs, front_pinch=c_pinch, region="Head"),
            # 13: Mouth / jaw angle
            TorsoSlice(z=_hz(0.18), rx=0.082 * hs, ry_front=0.095 * hs, ry_back=0.090 * hs, cy=-0.005 * hs, front_pinch=c_pinch * 0.6, region="Head"),
            # 14: Cheekbones / nose tip level
            TorsoSlice(z=_hz(0.38), rx=0.089 * hs, ry_front=0.100 * hs, ry_back=0.098 * hs, cy=-0.003 * hs, front_pinch=c_pinch * 0.35, region="Head"),
            # 15: Eyes / brow level
            TorsoSlice(z=_hz(0.60), rx=0.090 * hs, ry_front=0.097 * hs, ry_back=0.100 * hs, cy=-0.001 * hs, front_pinch=0.04, region="Head"),
            # 16: Forehead / upper cranium
            TorsoSlice(z=_hz(0.81), rx=0.080 * hs, ry_front=0.086 * hs, ry_back=0.092 * hs, cy=0.002 * hs, region="Head"),
            # 17: Near crown
            TorsoSlice(z=_hz(0.94), rx=0.048 * hs, ry_front=0.054 * hs, ry_back=0.058 * hs, cy=0.004 * hs, region="Head"),
        ]
        self._spec.torso_slices = slices
        self._spec.shoulder_slice_idx = 8

        # --- Left Leg (+X) chain scaled cleanly to z_crotch ---
        lx_hip = hi_rx * 0.51
        lx_knee = ls_x * s
        lx_ankle = (ls_x + 0.003) * s
        leg_rings: List[LimbRing] = [
            LimbRing((lx_hip, 0.004 * s, z_crotch * 0.885), rx=0.067 * s * lb, ry=0.072 * s * lb, region="Thigh"),
            LimbRing((lx_hip + (lx_knee - lx_hip) * 0.42, 0.000 * s, z_crotch * 0.780), rx=0.059 * s * lb, ry=0.063 * s * lb, region="Thigh"),
            LimbRing((lx_hip + (lx_knee - lx_hip) * 0.75, -0.004 * s, z_crotch * 0.695), rx=0.051 * s * lb, ry=0.053 * s * lb, region="Thigh"),
            # 3-loop knee zone
            LimbRing((lx_knee, -0.008 * s, z_crotch * 0.642), rx=0.046 * s * lb, ry=0.048 * s * lb, region="Knee"),
            LimbRing((lx_knee, -0.011 * s, z_crotch * 0.605), rx=0.044 * s * lb, ry=0.047 * s * lb, region="Knee"),
            LimbRing((lx_knee, -0.006 * s, z_crotch * 0.568), rx=0.044 * s * lb, ry=0.046 * s * lb, region="Knee"),
            # Calf & ankle
            LimbRing((lx_knee + 0.002 * s, 0.006 * s, z_crotch * 0.440), rx=0.048 * s * lb, ry=0.054 * s * lb, region="Shin"),
            LimbRing((lx_ankle, 0.004 * s, z_crotch * 0.278), rx=0.036 * s * lb, ry=0.040 * s * lb, region="Shin"),
            LimbRing((lx_ankle, 0.002 * s, z_crotch * 0.132), rx=0.030 * s * lb, ry=0.035 * s * lb, region="Foot"),
        ]
        self._spec.leg_rings = leg_rings

        # --- Left Arm (+X) chain in A-pose ---
        ang = math.radians(arm_angle_deg)
        dir_x = math.cos(ang)
        dir_z = -math.sin(ang)

        sh_origin = (sh_rx * 0.96, 0.006 * s, _tz(0.87))
        arm_scale = (torso_span / (0.354 * 1.60)) * 0.5 + s * 0.5
        upper_len = 0.235 * arm_scale
        lower_len = 0.215 * arm_scale

        def _arm_pt(dist: float, y_off: float = 0.0) -> Vec3:
            return (
                sh_origin[0] + dir_x * dist,
                sh_origin[1] + y_off * s,
                sh_origin[2] + dir_z * dist,
            )

        arm_rings: List[LimbRing] = [
            LimbRing(_arm_pt(0.035 * s, 0.002), rx=0.048 * s * lb, ry=0.048 * s * lb, region="UpperArm"),
            LimbRing(_arm_pt(0.105 * arm_scale, 0.006), rx=0.042 * s * lb, ry=0.043 * s * lb, region="UpperArm"),
            LimbRing(_arm_pt(0.185 * arm_scale, 0.010), rx=0.038 * s * lb, ry=0.039 * s * lb, region="UpperArm"),
            # 3-loop elbow zone
            LimbRing(_arm_pt(upper_len - 0.020 * s, 0.013), rx=0.035 * s * lb, ry=0.036 * s * lb, region="Elbow"),
            LimbRing(_arm_pt(upper_len, 0.016), rx=0.034 * s * lb, ry=0.035 * s * lb, region="Elbow"),
            LimbRing(_arm_pt(upper_len + 0.020 * s, 0.013), rx=0.035 * s * lb, ry=0.036 * s * lb, region="Elbow"),
            # Forearm & wrist
            LimbRing(_arm_pt(upper_len + lower_len * 0.45, 0.006), rx=0.034 * s * lb, ry=0.035 * s * lb, region="Forearm"),
            LimbRing(_arm_pt(upper_len + lower_len * 0.85, 0.000), rx=0.028 * s * lb, ry=0.029 * s * lb, region="Forearm"),
            LimbRing(_arm_pt(upper_len + lower_len, -0.004), rx=0.026 * s * lb, ry=0.027 * s * lb, region="Hand"),
        ]
        self._spec.arm_rings = arm_rings

        self._spec.foot_length = 0.205 * s * (0.95 + 0.05 * lb)
        self._spec.foot_width = 0.082 * s * lb
        self._spec.foot_height = 0.062 * s
        self._spec.hand_length = 0.145 * arm_scale
        self._spec.hand_width = 0.072 * s * lb

        # Store Rigify-compatible joint coordinates
        self._spec.joints = {
            "pelvis": (0.0, 0.005 * s, _tz(0.13)),
            "spine_mid": (0.0, -0.004 * s, _tz(0.48)),
            "chest": (0.0, 0.000 * s, _tz(0.72)),
            "neck": (0.0, 0.002 * s, z_neck0),
            "head": (0.0, -0.004 * s, _hz(0.38)),
            "head_top": (0.0, 0.004 * s, H),
            "shoulder.L": sh_origin,
            "elbow.L": _arm_pt(upper_len, 0.016),
            "wrist.L": _arm_pt(upper_len + lower_len, -0.004),
            "hip.L": (lx_hip, 0.004 * s, z_crotch * 1.03),
            "knee.L": (lx_knee, -0.011 * s, z_crotch * 0.605),
            "ankle.L": (lx_ankle, 0.002 * s, z_crotch * 0.132),
        }
        return self

    def resolve(self) -> CharacterSpec:
        return self._spec
