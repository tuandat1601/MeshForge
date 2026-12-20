<div align="center">

# MeshForge

**Code-driven Low-Poly 3D Modeling & Rigify Fitting Extension for Blender 5.0+**

[![Blender](https://img.shields.io/badge/Blender-5.0%2B-E87D0D?logo=blender&logoColor=white)](https://www.blender.org/)
[![Python](https://img.shields.io/badge/Python-Zero--bpy%20Core-3776AB?logo=python&logoColor=white)](#architecture)
[![Version](https://img.shields.io/badge/version-0.2.0-blue)](#roadmap)
[![License](https://img.shields.io/badge/license-MIT-green)](#license)

*Part of the **Forge Suite** for Blender 5.0+: **MeshForge** → [RetopoForge](https://github.com/tuandat1601/RetopoForge) → [TexForge](https://github.com/tuandat1601/TexForge) → [AnimForge](https://github.com/tuandat1601/AnimForge).*

*English • [Tiếng Việt](README.vi.md)*

</div>

---

## Philosophy

1. **Blueprint First, Not Raw Vertices**: Describe high-level structure (parts, relative anchors, proportions, and skeleton joints) in clean Python instead of guessing hundreds of raw `(x, y, z)` coordinates.
2. **Modular vs Continuous Separation**:
   - **Modular Engine** (Anchors & Snapping) for rigid props, furniture, weapons, vehicles, and accessories.
   - **Continuous Engine** (Skeleton-guided Box Modeling) for organic low-poly characters with clean quad topology and 3-loop bending joints.
3. **Visual Feedback Loop**: Every build renders a fast 4-view orthographic/3-4 preview (`preview.png`) + `mesh_report.json` so AI agents can inspect geometry and iterate accurately.
4. **Rigify-Ready, Human-Polished**: Automatically spawns and snaps Blender's **Rigify Metarig** to your character's joint coordinates (optional draft Automatic Weights), ready to animate immediately in **AnimForge**.

---

## Quick Start

### 1. Clone the repository
```bash
git clone https://github.com/tuandat1601/MeshForge.git
cd MeshForge
```

### 2. Link the Extension into Blender 5.0+
**macOS (Blender 5.1):**
```bash
mkdir -p "$HOME/Library/Application Support/Blender/5.1/extensions/user_default"
ln -s "$(pwd)/addon" \
      "$HOME/Library/Application Support/Blender/5.1/extensions/user_default/meshforge"
```

**Linux (Blender 5.1):**
```bash
mkdir -p "$HOME/.config/blender/5.1/extensions/user_default"
ln -s "$(pwd)/addon" \
      "$HOME/.config/blender/5.1/extensions/user_default/meshforge"
```

**Windows (PowerShell — Admin or Developer Mode):**
```powershell
New-Item -ItemType Directory -Force "$env:APPDATA\Blender Foundation\Blender\5.1\extensions\user_default"
New-Item -ItemType SymbolicLink -Path "$env:APPDATA\Blender Foundation\Blender\5.1\extensions\user_default\meshforge" -Target "$PWD\addon"
```

### 3. Enable & Build in Blender
1. Open Blender → **Edit → Preferences → Add-ons** → enable **MeshForge**.
2. Open the 3D Viewport sidebar (`N`) → **MeshForge** tab.
3. Pick a blueprint in `workspace/models/` (e.g., `demo_stylized_bot.py`, `humanoid_archetype.py`) → click **Build** → inspect 4-view preview or click **Fit Rigify Metarig**.

---

## Architecture

```text
MeshForge/
├── addon/                        # Standalone Blender 5.0+ Extension
│   ├── blender_manifest.toml     # Extension manifest
│   ├── ui_panel.py               # N-Panel UI & Build/Preview Operators
│   ├── mesh_adapter.py           # [Adapter] Modular Props Mesh Builder & Auto-UV
│   ├── character_adapter.py      # [Adapter] Continuous 100%-Quad Character Builder
│   ├── rigify_adapter.py         # [Adapter] Rigify Metarig Fitting & Auto Weights
│   ├── sculpt_adapter.py         # [Adapter] Organic Sculpt Base Builder (Male & Female)
│   ├── preview_adapter.py        # [Adapter] 4-View Ortho/Iso Preview & mesh_report.json
│   └── core/                     # [Pure Python — Zero bpy]
│       ├── ir.py / dsl.py        # Modular Props IR & Blueprint DSL
│       └── character_ir.py / character_dsl.py # Character Skeleton & Loop DSL
├── tests/                        # Pure-Python unit tests & Blender 5.x headless tests
├── workspace/
│   ├── models/                   # Example prop & character Python blueprints
│   ├── references/               # Orthographic reference sheets
│   └── previews/                 # Rendered 4-view previews & mesh reports
└── docs/                         # Architecture, Modeling Playbook & Rigify Bridge
```

---

## Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — 3-layer Zero-`bpy` architecture, Modular vs Continuous engines, and AnimForge integration.
- [docs/MODELING_PLAYBOOK.md](docs/MODELING_PLAYBOOK.md) — Low-poly rules for AI: triangle budgets, joint edge-loops, surface normals, and stylized material palettes.
- [docs/RIGIFY_BRIDGE.md](docs/RIGIFY_BRIDGE.md) — Joint-to-Rigify Metarig mapping and fast manual weight-painting workflow.
- [docs/LESSONS_LEARNED.md](docs/LESSONS_LEARNED.md) — Practical geometry & topology lessons from real character builds.

---

## Roadmap

- [x] **v0.1** — Zero-`bpy` Core, Modular Props DSL (`box`, `cylinder`, `cone`, `taper`, `bevel`, `mirror`, `anchors`), 4-view Preview & `mesh_report.json`.
- [x] **v0.2** — Continuous 100%-Quad Character Engine, Stage-2 Male/Female Sculpting, Rigify Metarig Fitting Bridge, Smart Auto-UV, and automated test suite.
- [ ] **v0.3** — Stylized Material Palette presets, Clothing/Hair modules, & direct **TexForge** export.

---

## License

Distributed under the **MIT License**. See [blender_manifest.toml](addon/blender_manifest.toml) for details.
