# MeshForge — Low-Poly Modeling Playbook (AI Knowledge Base)

Tài liệu quy chuẩn kỹ thuật để AI đọc trước khi sinh file `workspace/models/<asset>.py`. Giúp model low-poly **đẹp silhouette, sạch lưới quad, không lỗi bóng đen Normal, và dễ Rig/Weight**.

---

## 1. Ngân sách Polygon (Triangle Budget)

| Loại Asset | Số mặt mục tiêu (Tris) | Số cạnh trụ/chi (Segments) | Ghi chú |
|---|---|---|---|
| **Prop nhỏ** (ly, chảo, kiếm, mũ, sách) | `80 – 350` | `6 – 8` cạnh | Ưu tiên hình bóng (silhouette) rõ ở góc nhìn xa |
| **Prop lớn / Nội thất** (bàn, ghế, xe trượt tuyết) | `300 – 1,200` | `8 – 12` cạnh | Tách thành các module con ghép neo (`anchor`) |
| **Nhân vật Stylized Low-Poly** | `800 – 2,500` | Tay/chân `6–8` cạnh, Thân `8–10` cạnh | Thân–tay–chân **liền khối**, phụ kiện dạng **module** |

---

## 2. Quy tắc chọn chế độ: Modular vs Continuous

### A. Dùng **Modular** khi:
- Vật thể cứng, không uốn cong theo xương: nhà cửa, bàn ghế, xe cộ, vũ khí, dụng cụ bếp, cây cối stylized, phụ kiện gắn lên nhân vật (mũ, sừng, mắt, ba lô, giày cứng).
- **Quy tắc ghép neo**: Luôn dùng quan hệ tương đối (`on_top_of`, `attach_side`, `in_front_of`) thay vì tự nhẩm số tọa độ tuyệt đối.
- Cho phép các khối cứng **giao nhẹ `0.005–0.01m`** (thay vì hở khe) để không bị lọt ánh sáng khi render.

### B. Dùng **Continuous (Liền đoạn)** khi:
- Bộ phận cần uốn cong mượt bằng Rigify: thân (`spine`), cổ, cánh tay (`upper_arm` → `forearm`), chân (`thigh` → `shin`).
- **Quy tắc 3 Vòng Cạnh (3-Loop Joint Rule)**: Tại mọi khớp gập (**khuỷu tay, đầu gối, cổ tay, cổ chân, vai, eo**), lưới **bắt buộc phải có ít nhất 3 edge loops sát nhau** (1 vòng tâm khớp + 2 vòng đệm hai bên). Thiếu vòng đệm sẽ làm tay/chân bị bẹp dí khi gập góc `> 70°`.
- **Tư thế dựng (Rest Pose)**: Luôn dựng nhân vật ở **A-Pose nhẹ** (tay xuôi xuống khoảng `30°–45°` thay vì dang ngang 90° cứng) và **gối/khuỷu hơi chùng nhẹ `5°`** để khớp định hướng gập đúng chiều khi đặt Rigify!

---

## 3. Quy tắc Surface Normals (Chống lỗi bóng đen)

Low-poly xấu thường do **Normal sai**, không phải do ít polygon:
1. **Outward Normals**: Mọi mesh sau khi dựng bắt buộc chạy `recalculate_outside` để không bị lộn mặt trái (inverted face).
2. **Hard vs Soft Shading**:
   - **Đồ cứng / Kiến trúc / Vũ khí / Faceted Low-Poly**: Dùng **Flat Shading** hoặc **Auto-Smooth / Mark Sharp** tại mọi cạnh có góc nhị diện `> 35°–45°`, kèm modifier **Weighted Normal** nếu có `Bevel` 1–2 đoạn.
   - **Nhân vật hữu cơ / Quần áo mềm**: Dùng **Smooth Shading** cho thân–tay–chân, nhưng giữ **Sharp Edge** tại ranh giới cứng (viền áo, thắt lưng, đế giày).

---

## 4. Quy tắc Stylized Material Palette (Đẹp ngay cả khi chưa có Texture)

Theo kinh nghiệm từ **Kotte Animation** và các game indie Stylized (Synty, Animal Crossing): **chỉ cần tách đúng độ nhám (`Roughness`) và độ kim loại (`Metallic`)** là model low-poly đã "lên đời" mà chưa cần vẽ texture phức tạp:

| Chất liệu (`mat`) | Roughness | Metallic | Ghi chú |
|---|---|---|---|
| `skin` (da/lông) | `0.72` | `0.0` | Mềm, không bóng nhựa |
| `fabric` (vải/áo) | `0.85` | `0.0` | Nhám rõ, tách khỏi da và kim loại |
| `wood` (gỗ) | `0.75` | `0.0` | Tông ấm, hơi nhám |
| `metal` (kim loại/vũ khí) | `0.25` | `0.85` | Phản chiếu ánh sáng Rim Light cực đẹp |
| `eye` (mắt nhân vật) | `0.05` | `0.0` | **Rất bóng** để bắt điểm sáng đèn (*catchlight*) -> có hồn ngay! |
| `plastic` (nhựa/đồ chơi) | `0.35` | `0.0` | Bóng nhẹ kiểu đồ chơi |

---

## 5. Quy trình AI tự kiểm tra qua Ảnh 4 Góc (`preview.png`)

Mỗi lần build model xong, AI kiểm tra nhanh 5 điểm trên ảnh 4 góc (Front / Side / Back / 3/4) + `mesh_report.json`:
1. **Tỷ lệ tổng thể (Silhouette)**: Nhìn từ xa có nhận ra ngay là vật gì/nhân vật gì không?
2. **Tiếp đất**: Đáy chân/đế có chạm đúng `Z = 0` không?
3. **Khớp nối**: Có bộ phận nào bị bay rời hoặc xuyên lố bất thường không?
4. **Cân xứng**: Các cặp trái/phải (tay, chân, tai, bánh xe) có đều nhau không?
5. **Topology**: `mesh_report.json` báo `non_manifold_edges == 0` và `tris` nằm trong ngân sách.
