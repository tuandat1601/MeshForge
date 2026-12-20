"""Blender 5.0+ Rigify Metarig Fitting Bridge for MeshForge.

Reads `meshforge_joints` stored on a MeshForge character mesh, spawns a
Rigify Basic Human Metarig (or Rigify-compatible fallback armature if the
Rigify add-on cannot be enabled), snaps every bone head/tail to the exact
blueprint joint coordinates, and optionally applies draft Automatic Weights.
"""

from __future__ import annotations

import json
from typing import Dict, Optional, Tuple

import bpy
from mathutils import Vector

from .mesh_adapter import COLLECTION_NAME, _ensure_object_mode


def _find_character_object(context) -> Tuple[bpy.types.Object, Dict[str, Vector]]:
    """Locate the target MeshForge character object and parse its world-space joints."""
    candidates = []
    active = getattr(context, "active_object", None)
    if active is not None and active.type == "MESH" and "meshforge_joints" in active:
        candidates.append(active)

    col = bpy.data.collections.get(COLLECTION_NAME)
    if col is not None:
        for obj in col.objects:
            if obj.type == "MESH" and "meshforge_joints" in obj and obj not in candidates:
                candidates.append(obj)

    for obj in context.scene.objects:
        if obj.type == "MESH" and "meshforge_joints" in obj and obj not in candidates:
            candidates.append(obj)

    if not candidates:
        raise RuntimeError(
            "No MeshForge character with joint landmarks found. Build a Continuous Character first."
        )

    char_obj = candidates[0]
    raw_joints = json.loads(char_obj["meshforge_joints"])
    mw = char_obj.matrix_world
    joints: Dict[str, Vector] = {k: mw @ Vector(v) for k, v in raw_joints.items()}
    return char_obj, joints


def _mirror_x(v: Vector) -> Vector:
    return Vector((-v.x, v.y, v.z))


def _lerp(a: Vector, b: Vector, t: float) -> Vector:
    return a.lerp(b, t)


def _spawn_metarig(context, target_col: bpy.types.Collection, name: str) -> Tuple[bpy.types.Object, bool]:
    """Spawn Blender's Rigify Basic Human Metarig, or a compatible fallback armature."""
    _ensure_object_mode(context)
    used_rigify = False

    # Note: hasattr(bpy.ops.object, ...) is ALWAYS True in Blender's dynamic ops proxy!
    # Check preferences.addons directly to ensure Rigify is enabled before calling the operator.
    if "rigify" not in context.preferences.addons:
        try:
            bpy.ops.preferences.addon_enable(module="rigify")
        except Exception:
            pass

    if "rigify" in context.preferences.addons:
        try:
            bpy.ops.object.select_all(action="DESELECT")
            bpy.ops.object.armature_basic_human_metarig_add()
            arm_obj = context.view_layer.objects.active
            arm_obj.name = name
            arm_obj.location = Vector((0.0, 0.0, 0.0))
            # Move to target collection
            for c in list(arm_obj.users_collection):
                c.objects.unlink(arm_obj)
            target_col.objects.link(arm_obj)
            used_rigify = True
            return arm_obj, used_rigify
        except Exception:
            pass

    # Fallback: build a clean Rigify-compatible bone hierarchy directly
    arm_data = bpy.data.armatures.new(name=f"{name}_Data")
    arm_obj = bpy.data.objects.new(name=name, object_data=arm_data)
    target_col.objects.link(arm_obj)
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    def _mk(bname: str, parent_name: Optional[str] = None, connected: bool = False):
        b = eb.new(bname)
        b.head = (0.0, 0.0, 0.0)
        b.tail = (0.0, 0.0, 0.1)
        if parent_name and parent_name in eb:
            b.parent = eb[parent_name]
            b.use_connect = connected
        return b

    _mk("spine")
    _mk("spine.001", "spine", True)
    _mk("spine.002", "spine.001", True)
    _mk("spine.003", "spine.002", True)
    _mk("spine.004", "spine.003", True)
    _mk("spine.005", "spine.004", True)
    _mk("spine.006", "spine.005", True)

    for s in (".L", ".R"):
        _mk(f"shoulder{s}", "spine.003", False)
        _mk(f"upper_arm{s}", f"shoulder{s}", False)
        _mk(f"forearm{s}", f"upper_arm{s}", True)
        _mk(f"hand{s}", f"forearm{s}", True)
        _mk(f"thigh{s}", "spine", False)
        _mk(f"shin{s}", f"thigh{s}", True)
        _mk(f"foot{s}", f"shin{s}", True)
        _mk(f"toe{s}", f"foot{s}", True)

    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj, used_rigify


def fit_rigify_metarig(
    context,
    apply_auto_weights: bool = False,
) -> Dict[str, object]:
    """Spawn and snap a Rigify Metarig to the active/built MeshForge character."""
    char_obj, j = _find_character_object(context)
    height = float(char_obj.get("meshforge_height", 1.60))
    scale = height / 1.60

    # Target collection: same collection as character object
    target_col = char_obj.users_collection[0] if char_obj.users_collection else context.scene.collection
    rig_name = f"MF_Metarig_{char_obj.name}"

    # Remove any previous metarig for this character
    old_rig = bpy.data.objects.get(rig_name)
    if old_rig is not None:
        old_data = old_rig.data
        bpy.data.objects.remove(old_rig, do_unlink=True)
        if old_data is not None and old_data.users == 0:
            bpy.data.armatures.remove(old_data)

    arm_obj, used_rigify = _spawn_metarig(context, target_col, rig_name)
    arm_obj.location = Vector((0.0, 0.0, 0.0))
    arm_obj.show_in_front = True
    arm_obj.data.display_type = "OCTAHEDRAL"

    # Derive full spine / limb coordinates from blueprint landmarks
    pelvis = j["pelvis"]
    spine_mid = j["spine_mid"]
    chest = j["chest"]
    neck = j["neck"]
    head = j["head"]
    head_top = j["head_top"]

    s0_head = pelvis + Vector((0.0, 0.0, -0.04 * scale))
    s1_head = _lerp(pelvis, spine_mid, 0.45)
    s2_head = spine_mid
    s3_head = _lerp(spine_mid, chest, 0.55)
    s4_head = neck
    s5_head = _lerp(neck, head, 0.48)
    s6_head = _lerp(neck, head, 0.85)
    s6_tail = head_top

    sh_L = j["shoulder.L"]
    el_L = j["elbow.L"]
    wr_L = j["wrist.L"]
    arm_dir_L = (wr_L - el_L).normalized() if (wr_L - el_L).length > 1e-5 else Vector((0.7, 0.0, -0.7)).normalized()
    hand_tip_L = wr_L + arm_dir_L * (0.12 * scale)
    clav_L = Vector((sh_L.x * 0.24, chest.y - 0.015 * scale, _lerp(chest, neck, 0.52).z))

    hip_L = j["hip.L"]
    knee_L = j["knee.L"]
    ankle_L = j["ankle.L"]
    ball_L = Vector((ankle_L.x, ankle_L.y - 0.105 * scale, 0.024 * scale))
    toe_L = Vector((ankle_L.x, ankle_L.y - 0.165 * scale, 0.018 * scale))
    heel_in_L = Vector((ankle_L.x - 0.028 * scale, ankle_L.y + 0.045 * scale, 0.0))
    heel_out_L = Vector((ankle_L.x + 0.028 * scale, ankle_L.y + 0.045 * scale, 0.0))

    # Build bone placement map (Left + mirrored Right)
    bone_map: Dict[str, Tuple[Vector, Vector]] = {
        "spine": (s0_head, s1_head),
        "spine.001": (s1_head, s2_head),
        "spine.002": (s2_head, s3_head),
        "spine.003": (s3_head, s4_head),
        "spine.004": (s4_head, s5_head),
        "spine.005": (s5_head, s6_head),
        "spine.006": (s6_head, s6_tail),
        # Left side (+X)
        "shoulder.L": (clav_L, sh_L),
        "upper_arm.L": (sh_L, el_L),
        "forearm.L": (el_L, wr_L),
        "hand.L": (wr_L, hand_tip_L),
        "pelvis.L": (s0_head, Vector((hip_L.x * 1.15, hip_L.y, s1_head.z))),
        "thigh.L": (hip_L, knee_L),
        "shin.L": (knee_L, ankle_L),
        "foot.L": (ankle_L, ball_L),
        "toe.L": (ball_L, toe_L),
        "heel.02.L": (heel_in_L, heel_out_L),
        # Right side (-X)
        "shoulder.R": (_mirror_x(clav_L), _mirror_x(sh_L)),
        "upper_arm.R": (_mirror_x(sh_L), _mirror_x(el_L)),
        "forearm.R": (_mirror_x(el_L), _mirror_x(wr_L)),
        "hand.R": (_mirror_x(wr_L), _mirror_x(hand_tip_L)),
        "pelvis.R": (s0_head, _mirror_x(Vector((hip_L.x * 1.15, hip_L.y, s1_head.z)))),
        "thigh.R": (_mirror_x(hip_L), _mirror_x(knee_L)),
        "shin.R": (_mirror_x(knee_L), _mirror_x(ankle_L)),
        "foot.R": (_mirror_x(ankle_L), _mirror_x(ball_L)),
        "toe.R": (_mirror_x(ball_L), _mirror_x(toe_L)),
        "heel.02.R": (_mirror_x(heel_in_L), _mirror_x(heel_out_L)),
    }

    _ensure_object_mode(context)
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    eb = arm_obj.data.edit_bones
    snapped_count = 0
    for bname, (h_co, t_co) in bone_map.items():
        bone = eb.get(bname)
        if bone is None:
            continue
        bone.head = h_co
        if (t_co - h_co).length > 1e-4:
            bone.tail = t_co
        snapped_count += 1

    # Remove breast bones if present on basic human metarig and character is male/child
    # (keep them positioned cleanly if present)
    for s in (".L", ".R"):
        b_breast = eb.get(f"breast{s}")
        if b_breast is not None:
            sign = 1.0 if s == ".L" else -1.0
            b_breast.head = Vector((sign * 0.065 * scale, chest.y - 0.04 * scale, chest.z))
            b_breast.tail = Vector((sign * 0.065 * scale, chest.y - 0.11 * scale, chest.z))

    bpy.ops.object.mode_set(mode="OBJECT")

    weights_applied = False
    if apply_auto_weights:
        try:
            bpy.ops.object.select_all(action="DESELECT")
            char_obj.select_set(True)
            arm_obj.select_set(True)
            context.view_layer.objects.active = arm_obj
            bpy.ops.object.parent_set(type="ARMATURE_AUTO")
            weights_applied = True
        except Exception as exc:
            print(f"[MeshForge] Draft Automatic Weights warning: {exc}")

    return {
        "rig_name": arm_obj.name,
        "character_name": char_obj.name,
        "used_rigify": used_rigify,
        "bones_snapped": snapped_count,
        "weights_applied": weights_applied,
    }
