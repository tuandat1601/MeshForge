<div align="center">

# MeshForge

**Extension dựng hình 3D Low-Poly bằng Code & Khớp Rigify Metarig cho Blender 5.0+**

[![Blender](https://img.shields.io/badge/Blender-5.0%2B-E87D0D?logo=blender&logoColor=white)](https://www.blender.org/)
[![Python](https://img.shields.io/badge/Python-Zero--bpy%20Core-3776AB?logo=python&logoColor=white)](#kiến-trúc)
[![Version](https://img.shields.io/badge/version-0.1.0-blue)](#lộ-trình)
[![License](https://img.shields.io/badge/license-MIT-green)](#giấy-phép)

*Thuộc bộ công cụ **Forge Suite** cho Blender 5.0+: **MeshForge** → [RetopoForge](https://github.com/tuandat1601/RetopoForge) → [TexForge](https://github.com/tuandat1601/TexForge) → [AnimForge](https://github.com/tuandat1601/AnimForge).*

*[English](README.md) • Tiếng Việt*

</div>

---

## Triết lý thiết kế

1. **Blueprint trước, không đoán tọa độ đỉnh thô**: AI mô tả cấu trúc bậc cao (bộ phận, điểm neo tương đối, tỷ lệ, khớp xương) bằng Python ngắn gọn thay vì đoán hàng trăm tọa độ `(x, y, z)`.
2. **Tách biệt Modular vs Continuous**:
   - **Modular Engine** (Neo & Khớp) cho vật thể cứng: vũ khí, nội thất, xe cộ, đạo cụ.
   - **Continuous Engine** (Box Modeling theo khung xương) cho nhân vật low-poly liền khối với topology chuẩn Quad và 3 vòng lưới tại khớp gập.
3. **Vòng lặp kiểm chứng bằng ảnh**: Mỗi lần build tự động render ảnh xem trước 4 góc (`preview.png`) + `mesh_report.json` để AI tự soi hình khối và sửa chính xác.
4. **Sẵn sàng cho Rigify & AnimForge**: Tự động sinh và khớp **Rigify Metarig** đúng tọa độ khớp của nhân vật, sẵn sàng chuyển thẳng sang **TexForge** và **AnimForge**.

---

## Cài đặt & Sử dụng nhanh

### 1. Clone repo
```bash
git clone https://github.com/tuandat1601/MeshForge.git
cd MeshForge
```

### 2. Liên kết Extension vào Blender 5.0+
**macOS (Blender 5.1):**
```bash
mkdir -p "$HOME/Library/Application Support/Blender/5.1/extensions/user_default"
ln -s "$(pwd)/addon" \
      "$HOME/Library/Application Support/Blender/5.1/extensions/user_default/meshforge"
```

### 3. Bật & Build trong Blender
1. Mở Blender → **Edit → Preferences → Add-ons** → bật **MeshForge**.
2. Mở Sidebar (`N`) → tab **MeshForge**.
3. Chọn một blueprint trong `workspace/models/` (ví dụ `demo_stylized_bot.py`, `humanoid_archetype.py`) → bấm **Build** → xem ảnh 4 góc hoặc bấm **Fit Rigify Metarig**.

---

## Kiến trúc

```text
MeshForge/
├── addon/                        # Extension độc lập cho Blender 5.0+
│   ├── blender_manifest.toml     # Manifest extension
│   ├── ui_panel.py               # Giao diện N-Panel & Operators
│   ├── mesh_adapter.py           # [Adapter] Dựng vật thể cứng Modular
│   ├── character_adapter.py      # [Adapter] Dựng nhân vật liền khối & Khớp Rigify
│   ├── sculpt_adapter.py         # [Adapter] Dựng khối nền Sculpt
│   ├── preview_adapter.py        # [Adapter] Render 4 góc & xuất mesh_report.json
│   └── core/                     # [Pure Python — Zero bpy]
│       ├── ir.py / dsl.py        # Modular Props IR & Blueprint DSL
│       └── character_ir.py / character_dsl.py # Character Skeleton & Loop DSL
├── workspace/
│   ├── models/                   # Các blueprint mẫu (vật thể & nhân vật)
│   ├── references/               # Ảnh tham chiếu trực giao
│   └── previews/                 # Ảnh render 4 góc & mesh report
└── docs/                         # Tài liệu kiến trúc, Playbook & Rigify Bridge
```

---

## Tài liệu hướng dẫn

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — Kiến trúc 3 lớp Zero-`bpy`, Modular vs Continuous và kết nối AnimForge.
- [docs/MODELING_PLAYBOOK.md](docs/MODELING_PLAYBOOK.md) — Quy tắc dựng low-poly cho AI: định mức tam giác, vòng lưới khớp, normals và bảng màu.
- [docs/RIGIFY_BRIDGE.md](docs/RIGIFY_BRIDGE.md) — Ánh xạ khớp xương sang Rigify Metarig và quy trình weight paint nhanh.
- [docs/LESSONS_LEARNED.md](docs/LESSONS_LEARNED.md) — Kinh nghiệm thực chiến về hình khối và topology.

---

## Lộ trình

- [x] **v0.1** — Core Zero-`bpy`, Modular Props DSL, render preview 4 góc & `mesh_report.json`.
- [x] **v0.2** — Continuous Character Engine & cầu nối khớp Rigify Metarig.
- [ ] **v0.3** — Preset Material Palette & kết nối tự động Auto-UV với **TexForge**.

---

## Giấy phép

Phân phối theo giấy phép **MIT License**. Xem chi tiết tại [blender_manifest.toml](addon/blender_manifest.toml).
