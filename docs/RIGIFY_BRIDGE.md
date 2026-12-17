# MeshForge — Rigify Bridge & Manual Weight Workflow

Tài liệu thiết kế cầu nối giữa **MeshForge (v0.3)** → **Blender Rigify** → **User Weight Paint tay** → **[AnimForge](https://github.com/tuandat1601/AnimForge)**.

---

## 1. Tại sao dùng Rigify Metarig + Chỉnh Weight tay?

- **Đặt khớp xương (Joint Placement)** là việc máy làm **chính xác 100%** vì Blueprint đã biết sẵn tọa độ 3D của từng khớp khi sinh lưới nhân vật.
- **Weight Painting** (tô trọng số biến dạng ở nách, vai, háng) là việc máy làm tự động dễ bị lỗi kéo giãn, nhưng **con người chỉnh tay chỉ mất 2–5 phút** nếu đã có sẵn bộ xương đặt chuẩn tâm + lưới có đủ 3 vòng cạnh ở khớp!
- **Lợi ích lớn nhất**: Vì dùng chuẩn **Rigify Metarig**, toàn bộ tên xương khớp 100% với các clip & shot của **AnimForge** (`spine`, `spine.003`, `spine.006`, `upper_arm.L/R`, `forearm.L/R`, `thigh.L/R`, `shin.L/R`, `foot.L/R`...).

---

## 2. Bản đồ ánh xạ Khớp Blueprint → Xương Rigify Metarig

Khi viết nhân vật trong MeshForge (v0.3), Blueprint khai báo một bảng `joints` tối giản (~12 điểm đối xứng, tự mirror `.L` sang `.R`). `rigify_adapter.py` sẽ tự động sinh Metarig của Blender và kéo `head` / `tail` của các xương về đúng tọa độ:

| Khớp trong MeshForge Blueprint | Xương Rigify Metarig tương ứng | Ghi chú căn chỉnh |
|---|---|---|
| `pelvis` → `waist` | `spine` → `spine.001` | Gốc hông, trọng tâm nhân vật |
| `waist` → `chest` | `spine.002` → `spine.003` | Lồng ngực, tâm xoay thân trên |
| `neck` → `head_base` → `head_top` | `spine.004` → `spine.005` → `spine.006` | Cổ & đầu (xương `spine.006` dùng cho Head Track bên AnimForge) |
| `clavicle.L` → `shoulder.L` | `shoulder.L` | Xương đòn (tự mirror `.R`) |
| `shoulder.L` → `elbow.L` | `upper_arm.L` | Bắp tay — nhớ hơi cong nhẹ ra sau ở khuỷu (`+Y`) |
| `elbow.L` → `wrist.L` | `forearm.L` | Cẳng tay |
| `wrist.L` → `hand_tip.L` | `hand.L` | Bàn tay (có thể ẩn hoặc giữ ngón tay tùy nhân vật stylized) |
| `hip.L` → `knee.L` | `thigh.L` | Đùi — hơi chùng nhẹ ra trước ở gối (`-Y`) để định hướng gập |
| `knee.L` → `ankle.L` | `shin.L` | Cẳng chân |
| `ankle.L` → `ball.L` → `toe.L` | `foot.L` → `toe.L` | Bàn chân chạm phẳng `Z = 0` |

*(Các phụ kiện thêm như tai dài, sừng, đuôi có thể khai báo thêm xương phụ `extra_bones` gắn vào `spine.006` hoặc `spine`).*

---

## 3. Quy trình 4 bước từ MeshForge sang AnimForge

1. **Bước 1 — Build Model (MeshForge)**:
   - AI viết Blueprint nhân vật → bấm **Build Model** → xem ảnh 4 góc `preview.png` chỉnh đến khi ưng dáng.
2. **Bước 2 — Fit Rigify Metarig (1 click trong MeshForge)**:
   - Bấm **Fit Rigify Metarig** (có checkbox tùy chọn `Apply Draft Automatic Weights`).
   - Tool tự spawn Rigify Metarig, snap toàn bộ xương khớp vào tâm lưới, bật **X-Ray (In Front)** để bạn dễ nhìn.
3. **Bước 3 — Chỉnh Weight Paint bằng tay (Bạn làm trong 2–5 phút)**:
   - Chuyển sang **Weight Paint Mode**, bật **X-Mirror** (chỉ cần tô 1 bên trái, bên phải tự đối xứng!).
   - Test nhanh bằng cách xoay thử `upper_arm.L` (vai), `forearm.L` (khuỷu), `thigh.L` (háng), `shin.L` (gối) → tô mịn lại chỗ bị kéo lệch.
   - *(Mẹo low-poly)*: Với nhân vật low-poly ít đỉnh, dùng **Assign Vertex Group trong Edit Mode** cho đầu (`spine.006 = 1.0`) và phụ kiện cứng (mũ, mắt, sừng gắn cứng `1.0` vào `spine.006`) sẽ cực nhanh và không bao giờ bị méo!
4. **Bước 4 — Diễn xuất & Quay phim (AnimForge)**:
   - Chuyển sang tab **AnimForge** → bấm **Export Rig Profile** (hoặc **Export Scene Profile**) → áp ngay `kotte_run.py`, `demo_kotte_shot.py` hoặc giao kịch bản mới cho AI!
