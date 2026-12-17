# MeshForge — System Architecture & Workflow

Tài liệu kiến trúc tổng thể của **MeshForge**: công cụ tạo model 3D Low-Poly bằng **Blueprint + Code + AI** cho Blender 5.0+, thiết kế làm dự án song hành cùng **[AnimForge](https://github.com/tuandat1601/AnimForge)** theo cùng triết lý **Zero-`bpy` Core**, **ít token AI**, và **tách rõ từng adapter để dễ bảo trì**.

---

## 1. Triết lý thiết kế (4 nguyên tắc cốt lõi)

1. **Blueprint thay vì tọa độ thô**: AI không tự bịa hàng trăm đỉnh `(x, y, z)`. AI chỉ mô tả **cấu trúc hình học** (bộ phận, neo ghép tương đối, tỷ lệ mặt cắt, tọa độ khớp xương) — còn Engine Python tự dựng lưới quad sạch bằng `bmesh`.
2. **Tách bạch 2 nhánh dựng lưới (Modular vs Continuous)**:
   - **Modular (Ghép mảnh có neo)**: Cho Props, Vũ khí, Nội thất, Kiến trúc, Xe cộ, Phụ kiện. Mỗi bộ phận ghép bằng **Anchor/Snap** (`on_top_of`, `attach_side`, `mirror`), không bao giờ bay lơ lửng.
   - **Continuous (Liền khối từ khung xương)**: Cho Nhân vật & Sinh vật cần Rig/Weight. Dựng bằng **Skeleton-guided Box Modeling** từ khối gốc, đảm bảo 100% quad và có đủ vòng cạnh (edge loops) tại khớp gập.
3. **Vòng lặp Tự Nhìn (Visual Feedback Loop)**: Sau mỗi lần dựng lưới, Blender tự chụp nhanh **4 góc (Front / Side / Back / 3/4)** lưu ra `workspace/previews/preview.png` kèm `mesh_report.json` (số tam giác, bounding box, lỗi non-manifold/normal) để AI tự xem ảnh và tinh chỉnh tỷ lệ.
4. **Hợp tác AI + Con người tại khâu Rigify & Weight**: Tool tự sinh & căn **Rigify Metarig** khớp 100% tọa độ khớp của Blueprint (tùy chọn gắn Automatic Weights nháp) → người dùng chỉ cần tinh chỉnh Weight Paint bằng tay ở các vùng khó (vai, háng) rồi đẩy thẳng sang **AnimForge**.

---

## 2. Kiến trúc 3 lớp

```text
meshforge/
├── docs/
│   ├── ARCHITECTURE.md          # Kiến trúc tổng thể & luồng dữ liệu (file này)
│   ├── MODELING_PLAYBOOK.md     # Quy tắc low-poly, edge-loop, normal & vật liệu cho AI
│   ├── RIGIFY_BRIDGE.md         # Ánh xạ khớp Blueprint -> Rigify Metarig & quy trình Weight tay
│   └── LESSONS_LEARNED.md       # Kinh nghiệm thực chiến, bẫy Blender 5.0+ & lỗi topology đã rút ra
├── addon/                       # Blender 5.0+ Extension độc lập
│   ├── blender_manifest.toml
│   ├── __init__.py
│   ├── ui_panel.py              # N-Panel: Build Model, Preview 4-View, Fit Rigify, Auto Reload
│   ├── mesh_adapter.py          # [LỚP 2] bmesh dựng lưới + Auto Normals / Sharp Edges / Weighted Normal
│   ├── material_adapter.py      # [LỚP 2] Palette Shader (Roughness/Metallic) + Auto-UV
│   ├── rigify_adapter.py        # [LỚP 2] Spawn & Snap Rigify Metarig theo Blueprint joints
│   ├── preview_adapter.py       # [LỚP 2] Render nhanh 4 góc (Workbench/EEVEE) + xuất mesh_report.json
│   └── core/                    # [LỚP 1] Pure Python (KHÔNG đụng bpy)
│       ├── ir.py                # ModelSpec, PartSpec, AnchorSpec, JointMap, MaterialSpec
│       ├── dsl.py               # Modular Builder API (box, cylinder, cone, taper, bevel, anchor, mirror)
│       └── character_dsl.py     # (v0.3) Continuous Character API (skeleton joints -> box extrude/loft)
└── workspace/                   # [LỚP 3] Thư mục làm việc hằng ngày của User & AI
    ├── models/                  # Script model (`def build_model(m):`)
    ├── previews/                # Ảnh 4 góc tự chụp để AI kiểm tra hình khối
    └── mesh_report.json         # Thống kê tris, kích thước, cảnh báo topology/normal
```

---

## 3. Luồng dữ liệu (Data Flow)

```text
[User mô tả Prop / Nhân vật]
         │
         ▼
[AI + MODELING_PLAYBOOK.md] ──► viết workspace/models/<asset>.py (20–60 dòng)
         │
         ▼
[addon/core/dsl.py] ──► sinh ModelSpec (IR thuần Python, zero bpy)
         │
         ▼
[mesh_adapter + material_adapter] ──► dựng Mesh sạch + Auto Normals + Palette/UV
         │
         ├──► [preview_adapter] ──► workspace/previews/preview.png + mesh_report.json
         │            │
         │            └──► AI xem ảnh 4 góc -> tự chỉnh tỷ lệ nếu cần
         │
         └──► (Nếu là nhân vật) [rigify_adapter] ──► Fit Rigify Metarig theo khớp
                      │
                      ▼
         [User tinh chỉnh Weight Paint tay] ──► Đưa thẳng sang AnimForge diễn xuất!
```

---

## 4. Quy ước Hệ tọa độ & Tỷ lệ chuẩn (Đồng bộ với AnimForge)

- **Đơn vị**: Mét (`1.0 = 1m`).
- **Hướng mặt nhân vật/prop**: Hướng **Front = `-Y`**, **Up = `+Z`**, **Left của nhân vật = `+X`**, **Right = `-X`** (chuẩn Blender & Rigify).
- **Origin (Tâm đối tượng)**: Luôn đặt tại đáy mặt đất `(0, 0, 0)` (chân chạm sàn `Z = 0`) để khi đưa sang **AnimForge** hoặc **Godot** không bị chìm đất hay lơ lửng.

---

## 5. Lộ trình phát triển cuốn chiếu

- **v0.1 — Modular Props & Visual Feedback Loop**:
  - Core IR/DSL cho đồ lắp ghép (`box`, `cylinder`, `cone`, `taper`, `bevel`, `mirror`, `on_top_of`, `attach_side`).
  - `mesh_adapter.py`: dựng `bmesh` + tự động `recalculate_outside`, `mark_sharp` theo góc, `WeightedNormal`.
  - `preview_adapter.py`: chụp 4 góc `preview.png` + xuất `mesh_report.json`.
- **v0.2 — Stylized Material Palette & Auto-UV**:
  - `material_adapter.py`: bảng màu phẳng kết hợp `Roughness / Metallic` tách biệt theo chất liệu (`wood`, `metal`, `fabric`, `skin`, `eye`, `plastic`) + `Smart UV Project`.
- **v0.3 — Continuous Character + Rigify Metarig Fitting**:
  - `character_dsl.py`: dựng nhân vật liền khối từ khung khớp (`joints`), tự chèn 3 vòng cạnh (edge loops) tại khuỷu tay, đầu gối, vai, háng.
  - `rigify_adapter.py`: 1 nút **Fit Rigify Metarig** đặt toàn bộ xương khớp vào đúng tâm lưới + tùy chọn `Automatic Weights` nháp để người dùng sửa tay.
- **v0.4 — Multi-View Texture & External AI 3D Cleanup (Mở rộng sau)**:
  - Bridge nhập mesh/ảnh từ Hunyuan3D / Tripo → tự Decimate/Remesh sạch, sửa trục & chuẩn hóa vật liệu.
