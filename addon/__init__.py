"""MeshForge — Code-driven Low-Poly 3D Modeling Extension for Blender 5.0+."""

import importlib

if "ui_panel" in locals():
    from .core import character_dsl, character_ir, dsl, ir
    from . import character_adapter, mesh_adapter, preview_adapter, rigify_adapter, sculpt_adapter, ui_panel

    importlib.reload(ir)
    importlib.reload(dsl)
    importlib.reload(character_ir)
    importlib.reload(character_dsl)
    importlib.reload(sculpt_adapter)
    importlib.reload(character_adapter)
    importlib.reload(mesh_adapter)
    importlib.reload(rigify_adapter)
    importlib.reload(preview_adapter)
    importlib.reload(ui_panel)
else:
    from . import ui_panel


def register() -> None:
    ui_panel.register()


def unregister() -> None:
    ui_panel.unregister()
