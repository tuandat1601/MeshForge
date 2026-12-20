"""N-Panel UI, Hot-Reload Timer, and Operators for MeshForge."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import bpy
from bpy.app.handlers import persistent
from bpy.props import BoolProperty, PointerProperty, StringProperty
from bpy.types import Operator, Panel, PropertyGroup

from . import mesh_adapter
from . import preview_adapter
from . import rigify_adapter

_watch_state = {
    "last_mtime": 0.0,
    "last_path": "",
    "last_summary": "",
}


def _default_workspace_dir() -> str:
    candidate = Path(__file__).resolve().parent.parent / "workspace"
    return str(candidate) if candidate.exists() else ""


def _default_model_file() -> str:
    candidate = Path(__file__).resolve().parent.parent / "workspace" / "models" / "demo_stylized_bot.py"
    return str(candidate) if candidate.exists() else ""


def _resolve_workspace(settings) -> Path:
    ws = bpy.path.abspath(settings.workspace_dir).strip()
    if ws:
        return Path(ws)
    return Path(__file__).resolve().parent.parent / "workspace"


def _run_build(context, settings, with_preview: bool = False) -> str:
    model_path_str = bpy.path.abspath(settings.model_file).strip()
    if not model_path_str:
        raise ValueError("Please select a Model Script (.py) first.")

    model_path = Path(model_path_str)
    ws_dir = _resolve_workspace(settings)
    report_path = ws_dir / "mesh_report.json"

    spec = mesh_adapter.load_model_from_file(model_path)
    report = mesh_adapter.build_model_in_scene(context, spec, report_path=report_path)

    dims = report["dimensions_m"]
    summary = (
        f"{report['model_name']}: {report['parts_count']} parts | "
        f"{report['total_tris']} tris | "
        f"{dims['width_x']:.2f}x{dims['depth_y']:.2f}x{dims['height_z']:.2f}m"
    )
    if report["non_manifold_edges"] > 0:
        summary += f" | WARN: {report['non_manifold_edges']} non-manifold"

    if with_preview:
        out_img = preview_adapter.render_4view_preview(
            context,
            output_dir=ws_dir / "previews",
            filename="preview.png",
        )
        summary += f" | Preview -> {out_img.name}"

    _watch_state["last_summary"] = summary
    return summary


def _hot_reload_timer() -> Optional[float]:
    scene = getattr(bpy.context, "scene", None)
    if scene is None or not hasattr(scene, "meshforge"):
        return None

    settings = scene.meshforge
    if not settings.auto_reload:
        return None

    model_path_str = bpy.path.abspath(settings.model_file).strip()
    if model_path_str:
        path = Path(model_path_str)
        if path.exists():
            try:
                mtime = path.stat().st_mtime
            except OSError:
                mtime = 0.0

            if model_path_str != _watch_state["last_path"]:
                _watch_state["last_path"] = model_path_str
                _watch_state["last_mtime"] = mtime
            elif mtime > _watch_state["last_mtime"]:
                _watch_state["last_mtime"] = mtime
                try:
                    summary = _run_build(
                        bpy.context,
                        settings,
                        with_preview=settings.auto_preview_on_reload,
                    )
                    print(f"[MeshForge] Auto-rebuilt: {summary}")
                except Exception as exc:
                    print(f"[MeshForge] Auto-reload error: {exc}")

    return 0.6


def _on_auto_reload_toggle(self, context) -> None:
    if self.auto_reload:
        model_path_str = bpy.path.abspath(self.model_file).strip()
        _watch_state["last_path"] = model_path_str
        try:
            _watch_state["last_mtime"] = Path(model_path_str).stat().st_mtime if model_path_str else 0.0
        except OSError:
            _watch_state["last_mtime"] = 0.0
        if not bpy.app.timers.is_registered(_hot_reload_timer):
            bpy.app.timers.register(_hot_reload_timer, first_interval=0.6)
    else:
        if bpy.app.timers.is_registered(_hot_reload_timer):
            bpy.app.timers.unregister(_hot_reload_timer)


@persistent
def _on_file_load_post(_dummy) -> None:
    """Resume Auto-Reload watcher automatically when reopening a .blend file."""
    scene = getattr(bpy.context, "scene", None)
    if scene is not None and hasattr(scene, "meshforge") and scene.meshforge.auto_reload:
        _on_auto_reload_toggle(scene.meshforge, bpy.context)


class MeshForgeSettings(PropertyGroup):
    workspace_dir: StringProperty(
        name="Workspace",
        description="Folder containing models/, previews/, and mesh_report.json",
        subtype="DIR_PATH",
        default=_default_workspace_dir(),
    )
    model_file: StringProperty(
        name="Model Script",
        description="Python model script defining `def build_model(m):` or `def build_character(c):`",
        subtype="FILE_PATH",
        default=_default_model_file(),
    )
    auto_reload: BoolProperty(
        name="Auto Reload",
        description="Watch Model Script and automatically rebuild on save",
        default=False,
        update=_on_auto_reload_toggle,
    )
    auto_preview_on_reload: BoolProperty(
        name="Auto 4-View Preview",
        description="Also re-render 4-view preview.png on auto-reload",
        default=False,
    )
    apply_auto_weights: BoolProperty(
        name="Draft Auto Weights",
        description="Parent character mesh to fitted Rigify Metarig with Automatic Weights",
        default=False,
    )


class MESHFORGE_OT_build_model(Operator):
    bl_idname = "meshforge.build_model"
    bl_label = "Build Model"
    bl_description = "Build low-poly model from the selected Python script"

    def execute(self, context):
        settings = context.scene.meshforge
        try:
            summary = _run_build(context, settings, with_preview=False)
            self.report({"INFO"}, f"MeshForge: {summary}")
            return {"FINISHED"}
        except Exception as exc:
            self.report({"ERROR"}, f"Build failed: {exc}")
            return {"CANCELLED"}


class MESHFORGE_OT_build_and_preview(Operator):
    bl_idname = "meshforge.build_and_preview"
    bl_label = "Build + 4-View Preview"
    bl_description = "Build model and render 4-view preview.png for visual inspection"

    def execute(self, context):
        settings = context.scene.meshforge
        try:
            summary = _run_build(context, settings, with_preview=True)
            self.report({"INFO"}, f"MeshForge: {summary}")
            return {"FINISHED"}
        except Exception as exc:
            self.report({"ERROR"}, f"Build + Preview failed: {exc}")
            return {"CANCELLED"}


class MESHFORGE_OT_render_preview(Operator):
    bl_idname = "meshforge.render_preview"
    bl_label = "Render 4-View Preview"
    bl_description = "Render 4-view turnaround of current MeshForge_Build collection"

    def execute(self, context):
        settings = context.scene.meshforge
        try:
            ws_dir = _resolve_workspace(settings)
            out_img = preview_adapter.render_4view_preview(
                context,
                output_dir=ws_dir / "previews",
                filename="preview.png",
            )
            self.report({"INFO"}, f"Saved 4-view preview: {out_img}")
            return {"FINISHED"}
        except Exception as exc:
            self.report({"ERROR"}, f"Preview failed: {exc}")
            return {"CANCELLED"}


class MESHFORGE_OT_clear_model(Operator):
    bl_idname = "meshforge.clear_model"
    bl_label = "Clear Model"
    bl_description = "Remove all generated objects in MeshForge_Build"

    def execute(self, context):
        removed = mesh_adapter.clear_model(context)
        _watch_state["last_summary"] = ""
        self.report({"INFO"}, f"Cleared {removed} MeshForge objects.")
        return {"FINISHED"}


class MESHFORGE_OT_finalize_model(Operator):
    bl_idname = "meshforge.finalize_model"
    bl_label = "Finalize to Scene"
    bl_description = "Move current model out of MeshForge_Build into Scene Collection for safe manual editing"

    join_mesh: BoolProperty(name="Join into 1 Mesh", default=False)

    def execute(self, context):
        try:
            msg = mesh_adapter.finalize_model_to_scene(context, join=self.join_mesh)
            self.report({"INFO"}, msg)
            return {"FINISHED"}
        except Exception as exc:
            self.report({"ERROR"}, f"Finalize failed: {exc}")
            return {"CANCELLED"}


class MESHFORGE_OT_fit_rigify(Operator):
    bl_idname = "meshforge.fit_rigify"
    bl_label = "Fit Rigify Metarig"
    bl_description = "Spawn and snap a Rigify Metarig to the character's blueprint joint coordinates"

    def execute(self, context):
        settings = context.scene.meshforge
        try:
            res = rigify_adapter.fit_rigify_metarig(
                context,
                apply_auto_weights=settings.apply_auto_weights,
            )
            mode_str = "Rigify Metarig" if res["used_rigify"] else "Compatible Armature"
            w_str = " + Auto Weights" if res["weights_applied"] else ""
            self.report(
                {"INFO"},
                f"Fitted {mode_str} '{res['rig_name']}' ({res['bones_snapped']} bones{w_str})",
            )
            return {"FINISHED"}
        except Exception as exc:
            self.report({"ERROR"}, f"Fit Rigify failed: {exc}")
            return {"CANCELLED"}


class MESHFORGE_OT_auto_uv(Operator):
    bl_idname = "meshforge.auto_uv"
    bl_label = "Auto-UV (Smart Project)"
    bl_description = "Generate clean non-overlapping UVs on MeshForge_Build meshes (or active mesh)"

    def execute(self, context):
        try:
            col = bpy.data.collections.get(mesh_adapter.COLLECTION_NAME)
            targets = [o for o in col.objects if o.type == "MESH"] if col is not None else []
            if not targets and context.active_object and context.active_object.type == "MESH":
                targets = [context.active_object]
            if not targets:
                raise RuntimeError("No mesh found in MeshForge_Build or active selection.")
            done = sum(1 for o in targets if mesh_adapter.apply_auto_uv(context, o))
            self.report({"INFO"}, f"Auto-UV generated on {done} mesh(es).")
            return {"FINISHED"}
        except Exception as exc:
            self.report({"ERROR"}, f"Auto-UV failed: {exc}")
            return {"CANCELLED"}


class MESHFORGE_PT_main_panel(Panel):
    bl_label = "MeshForge v0.2.0"
    bl_idname = "MESHFORGE_PT_main_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "MeshForge"

    def draw(self, context):
        layout = self.layout
        settings = context.scene.meshforge

        box = layout.box()
        box.label(text="Workspace & Script", icon="FILE_SCRIPT")
        box.prop(settings, "workspace_dir")
        box.prop(settings, "model_file")

        row = box.row(align=True)
        row.prop(settings, "auto_reload", toggle=True, icon="FILE_REFRESH")
        sub = row.row(align=True)
        sub.enabled = settings.auto_reload
        sub.prop(settings, "auto_preview_on_reload", toggle=True, icon="RENDER_STILL")

        act = layout.box()
        act.label(text="Build & Inspect", icon="MESH_CUBE")
        col = act.column(align=True)
        col.scale_y = 1.25
        col.operator("meshforge.build_model", icon="PLAY")
        col.operator("meshforge.build_and_preview", icon="RENDER_RESULT")

        row2 = act.row(align=True)
        row2.operator("meshforge.render_preview", text="4-View Only", icon="CAMERA_DATA")
        row2.operator("meshforge.clear_model", text="Clear", icon="TRASH")

        row3 = act.row(align=True)
        op_sep = row3.operator("meshforge.finalize_model", text="Finalize (Parts)", icon="EXPORT")
        op_sep.join_mesh = False
        op_join = row3.operator("meshforge.finalize_model", text="Finalize (1 Mesh)", icon="AUTOMERGE_ON")
        op_join.join_mesh = True

        rig_box = layout.box()
        rig_box.label(text="Rigify & UV Pipeline", icon="ARMATURE_DATA")
        rig_box.prop(settings, "apply_auto_weights")
        rig_box.operator("meshforge.fit_rigify", icon="OUTLINER_OB_ARMATURE")
        rig_box.operator("meshforge.auto_uv", icon="UV")

        if _watch_state["last_summary"]:
            info = layout.box()
            info.label(text="Last Build:", icon="INFO")
            info.label(text=_watch_state["last_summary"])


_CLASSES = (
    MeshForgeSettings,
    MESHFORGE_OT_build_model,
    MESHFORGE_OT_build_and_preview,
    MESHFORGE_OT_render_preview,
    MESHFORGE_OT_clear_model,
    MESHFORGE_OT_finalize_model,
    MESHFORGE_OT_fit_rigify,
    MESHFORGE_OT_auto_uv,
    MESHFORGE_PT_main_panel,
)


def register() -> None:
    for cls in _CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.meshforge = PointerProperty(type=MeshForgeSettings)
    if _on_file_load_post not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(_on_file_load_post)


def unregister() -> None:
    if _on_file_load_post in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_on_file_load_post)
    if bpy.app.timers.is_registered(_hot_reload_timer):
        bpy.app.timers.unregister(_hot_reload_timer)
    if hasattr(bpy.types.Scene, "meshforge"):
        del bpy.types.Scene.meshforge
    for cls in reversed(_CLASSES):
        try:
            bpy.utils.unregister_class(cls)
        except RuntimeError:
            pass
