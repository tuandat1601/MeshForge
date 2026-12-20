"""Fast 4-View Visual Feedback Renderer for MeshForge (Blender 5.0+).

Renders Front (-Y), Side (+X), Back (+Y), and 3/4 Isometric views using
BLENDER_WORKBENCH (material colors + studio lighting) and stitches them into
a single 2x2 `preview.png` using Blender's native Image pixel buffer (zero PIL).
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Dict, List, Tuple

import bpy
import numpy as np
from mathutils import Vector

from .mesh_adapter import COLLECTION_NAME


def _get_build_bounds() -> Tuple[Vector, float]:
    col = bpy.data.collections.get(COLLECTION_NAME)
    if col is None:
        return Vector((0.0, 0.0, 0.5)), 1.0

    min_v = Vector((float("inf"), float("inf"), float("inf")))
    max_v = Vector((float("-inf"), float("-inf"), float("-inf")))
    found = False

    for obj in col.objects:
        if obj.type != "MESH":
            continue
        found = True
        mw = obj.matrix_world
        for corner in obj.bound_box:
            wc = mw @ Vector(corner)
            min_v.x = min(min_v.x, wc.x)
            min_v.y = min(min_v.y, wc.y)
            min_v.z = min(min_v.z, wc.z)
            max_v.x = max(max_v.x, wc.x)
            max_v.y = max(max_v.y, wc.y)
            max_v.z = max(max_v.z, wc.z)

    if not found:
        return Vector((0.0, 0.0, 0.5)), 1.0

    center = (min_v + max_v) * 0.5
    radius = max((max_v - min_v).length * 0.5, 0.15)
    return center, radius


def _point_camera_at(cam_obj: bpy.types.Object, eye: Vector, target: Vector) -> None:
    cam_obj.location = eye
    direction = target - eye
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def _stitch_2x2(tile_paths: List[Path], out_path: Path, tile_size: int) -> None:
    """Stitch 4 square PNGs [top_left, top_right, bottom_left, bottom_right] via NumPy + bpy.data.images."""
    full_w = tile_size * 2
    full_h = tile_size * 2
    out_img = bpy.data.images.new(name="MF_Preview_Grid", width=full_w, height=full_h, alpha=True)

    # RGBA buffer (Blender image origin is bottom-left!)
    # Layout:
    #   Top-Left  (row >= tile_size, col < tile_size)  = tile_paths[0] (Front)
    #   Top-Right (row >= tile_size, col >= tile_size) = tile_paths[1] (Side)
    #   Bot-Left  (row < tile_size,  col < tile_size)  = tile_paths[2] (Back)
    #   Bot-Right (row < tile_size,  col >= tile_size) = tile_paths[3] (3/4 Iso)
    grid = np.empty((full_h, full_w, 4), dtype=np.float32)
    grid[:] = (0.12, 0.12, 0.14, 1.0)
    offsets = [
        (0, tile_size),          # Top-Left
        (tile_size, tile_size),  # Top-Right
        (0, 0),                  # Bottom-Left
        (tile_size, 0),          # Bottom-Right
    ]

    for idx, tile_path in enumerate(tile_paths):
        img = bpy.data.images.load(str(tile_path), check_existing=False)
        try:
            tw, th = img.size[0], img.size[1]
            buf = np.empty(tw * th * 4, dtype=np.float32)
            img.pixels.foreach_get(buf)
            tile = buf.reshape((th, tw, 4))
            ox, oy = offsets[idx]
            h_copy = min(th, tile_size)
            w_copy = min(tw, tile_size)
            grid[oy : oy + h_copy, ox : ox + w_copy, :] = tile[:h_copy, :w_copy, :]
        finally:
            bpy.data.images.remove(img)

    out_img.pixels.foreach_set(grid.ravel())
    out_img.filepath_raw = str(out_path)
    out_img.file_format = "PNG"
    out_img.save()
    bpy.data.images.remove(out_img)


def render_4view_preview(
    context,
    output_dir: Path,
    filename: str = "preview.png",
    tile_size: int = 512,
) -> Path:
    """Render 4-view turnaround (Front, Side, Back, 3/4) and stitch into `preview.png`."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    scene = context.scene
    center, radius = _get_build_bounds()

    # Backup scene render settings so we never pollute user's scene
    prev_engine = scene.render.engine
    prev_camera = scene.camera
    prev_res_x = scene.render.resolution_x
    prev_res_y = scene.render.resolution_y
    prev_res_pct = scene.render.resolution_percentage
    prev_filepath = scene.render.filepath
    prev_file_format = scene.render.image_settings.file_format
    prev_color_type = scene.display.shading.color_type
    prev_light = scene.display.shading.light
    prev_show_cavity = scene.display.shading.show_cavity

    cam_data = bpy.data.cameras.new(name="MF_Preview_Cam_Data")
    cam_data.lens = 50.0
    cam_obj = bpy.data.objects.new(name="MF_Preview_Cam", object_data=cam_data)
    scene.collection.objects.link(cam_obj)

    # Isolate MeshForge_Build objects during preview so references/other scene objects don't obscure it
    build_col = bpy.data.collections.get(COLLECTION_NAME)
    build_objs = set(build_col.objects) if build_col is not None else set()
    prev_hide_render: Dict[bpy.types.Object, bool] = {}
    if build_objs:
        for obj in scene.objects:
            if obj is cam_obj:
                continue
            prev_hide_render[obj] = obj.hide_render
            obj.hide_render = obj not in build_objs

    tile_paths: List[Path] = []
    final_path = out_dir / filename

    try:
        scene.camera = cam_obj
        scene.render.engine = "BLENDER_WORKBENCH"
        scene.render.resolution_x = tile_size
        scene.render.resolution_y = tile_size
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"

        scene.display.shading.light = "STUDIO"
        scene.display.shading.color_type = "MATERIAL"
        scene.display.shading.show_cavity = True

        # True Orthographic views for Front/Side/Back + 50mm Perspective for 3/4 Iso
        dist = radius * 3.2
        ortho_scale = radius * 2.35
        views = [
            ("front", Vector((0.0, -1.0, 0.0)), "ORTHO"),
            ("side", Vector((1.0, 0.0, 0.0)), "ORTHO"),
            ("back", Vector((0.0, 1.0, 0.0)), "ORTHO"),
            ("iso", Vector((0.72, -0.78, 0.42)), "PERSP"),
        ]

        for label, dir_vec, cam_type in views:
            cam_data.type = cam_type
            if cam_type == "ORTHO":
                cam_data.ortho_scale = ortho_scale
            else:
                cam_data.lens = 50.0
            eye = center + dir_vec.normalized() * dist
            _point_camera_at(cam_obj, eye, center)
            tile_path = out_dir / f"_tile_{label}.png"
            scene.render.filepath = str(tile_path)
            bpy.ops.render.render(write_still=True)
            tile_paths.append(tile_path)

        _stitch_2x2(tile_paths, final_path, tile_size)
    finally:
        # Restore object visibility
        for obj, was_hidden in prev_hide_render.items():
            try:
                obj.hide_render = was_hidden
            except ReferenceError:
                pass

        # Restore all user scene settings
        scene.render.engine = prev_engine
        scene.camera = prev_camera
        scene.render.resolution_x = prev_res_x
        scene.render.resolution_y = prev_res_y
        scene.render.resolution_percentage = prev_res_pct
        scene.render.filepath = prev_filepath
        scene.render.image_settings.file_format = prev_file_format
        scene.display.shading.color_type = prev_color_type
        scene.display.shading.light = prev_light
        scene.display.shading.show_cavity = prev_show_cavity

        bpy.data.objects.remove(cam_obj, do_unlink=True)
        bpy.data.cameras.remove(cam_data)

        # Clean up intermediate tiles
        for tp in tile_paths:
            try:
                if tp.exists():
                    tp.unlink()
            except OSError:
                pass

    return final_path
