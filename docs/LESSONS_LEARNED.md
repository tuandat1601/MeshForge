# MeshForge — Lessons Learned, Engineering Notes & Pitfalls

Tài liệu ghi chép toàn bộ **kinh nghiệm thực chiến, kiến thức hình học/topology, bẫy API Blender 5.0+, và các lỗi đã gặp** trong quá trình xây dựng và thử nghiệm **MeshForge** (qua các bài test thực tế: *Guard Dog*, *Steampunk Money Cannon*, và *Anime Girl Continuous Base Mesh*).

---

## 1. Phân loại Bài toán: Chọn đúng công cụ cho đúng loại Asset

| Loại Asset | Ví dụ đã test | Cách làm hiệu quả nhất | Ghi chú / Giới hạn |
|---|---|---|---|
| **Modular Props & Kiến trúc** | *Money Cannon*, nhà, hàng rào, máy móc, vũ khí | **Modular DSL (`build_model`)**: `box`, `lathe`, `tube`, `text`, vòng lặp `for` | **Sở trường mạnh nhất của code**: sinh hàng chục viên gạch so le, đinh tán đều, phễu rỗng, ống cong nhanh và chính xác hơn nặn tay. |
| **Sinh vật/Nhân vật Stylized đơn giản (góc nhìn xa)** | *Guard Dog* (diorama) | **Modular DSL** (nếu tĩnh hoặc animate kiểu toy-like) | Nhanh ra silhouette, nhưng các mảnh vẫn tách rời nhau (overlap). Không phù hợp để skin/uốn dẻo da liền mạch. |
| **Nhân vật Anime / Hữu cơ cần Rig** | *Anime Girl* (Model Sheet 3 góc) | **Continuous Quad Base Mesh (`build_character`)** → Quần áo (Shell/Shrinkwrap) → Tóc (Curves) → Texture Projection | **Tuyệt đối không ép Modular DSL ghép hộp**. Ngoài hình khối, **50–60% vẻ đẹp nhân vật anime đến từ Texture 2D** (mắt, miệng, họa tiết áo) chứ không chỉ geometry. |

---

## 2. Kiến thức Topology & Geometry (`bmesh` thực chiến)

### 2.1. Nhân vật liền khối 100% Quad (`character_adapter.py`)
- **Tách háng 12 → 2×8 (Crotch Split)**:
  - Thân dùng vòng 12 đỉnh (`0` = Front `-Y`, `3` = Left `+X`, `6` = Back `+Y`, `9` = Right `-X`).
  - Thêm 1 đỉnh háng trung tâm `crotch_v` tại `X = 0` → tách đáy chậu thành 2 hốc đùi 8 đỉnh đối xứng (`[0..6, crotch_v]` và `[0, 11..6, crotch_v]`).
  - Mỗi cạnh nối `0-crotch_v` và `crotch_v-6` có đúng 2 mặt (1 chân trái, 1 chân phải) → **100% Manifold, `0` lỗi non-manifold, kín nước tuyệt đối**.
  - **Lỗi đã gặp & cách sửa dứt điểm (Anatomical Pelvis V-Loop)**:
    - Nếu để vòng đáy chậu `slice[0]` nằm phẳng ngang thì khi nối vào `crotch_v` sẽ tạo **hốc tam giác lõm ngược** ở cả háng trước lẫn giữa mông sau.
    - **Chuẩn giải phẫu low-poly**: Vòng đáy chậu phải uốn hình **chữ V (underwear loop)** — hạ thấp điểm giữa háng trước (`idx 0`) và giữa mông sau (`idx 6`), nâng cao 2 bên hông ngoài (`idx 2,3,4` & `8,9,10`), đồng thời đảm bảo vòng đùi đầu tiên (`leg_rings[0]`) luôn nằm **thấp hơn `crotch_v`** (khoảng 2–3cm) và hơi nghiêng theo góc bẹn. Khi đó mặt quad chảy từ hông/mông xuống đùi phẳng mượt 100%, không còn gờ ngang hay hốc lõm!
- **Mở hốc vai 2×2 (Shoulder Socket)**:
  - Bỏ đỉnh tâm `(shoulder_mid, col 3)` và `(shoulder_mid, col 9)` trên lưới thân 12 đỉnh → tự nhiên sinh ra lỗ biên 8 đỉnh hình bát giác ở hai bên vai để nối thẳng vào ống tay 8 đỉnh (A-pose ~45–48°).
- **Quy tắc 3 Edge Loops tại khớp gập**:
  - Đầu gối (`Knee`) và khuỷu tay (`Elbow`) luôn phải có **3 vòng cạnh sát nhau** (và hơi gập nhẹ đúng chiều giải phẫu: gối nhô nhẹ `-Y`, khuỷu lùi nhẹ `+Y`) để khi gắn **Rigify IK** khớp biết hướng gập và không bị móp lưới.
- **Bàn chân & Bàn tay**:
  - **Lỗi đã gặp ở bàn tay**: Nếu thu nhỏ 2 vòng cuối bàn tay quá nhanh, nhìn góc Front sẽ bị nhọn như mũi kim. Cần giữ độ rộng lòng bàn tay & đầu ngón bo tròn (hoặc tách 5 ngón riêng ở bước nâng cao).
  - **Đóng nắp bằng Quad**: Với vòng 8 đỉnh (đế chân, đầu ngón tay), luôn đóng bằng **3 mặt Quad** `(7,0,1,2)`, `(7,2,3,6)`, `(6,3,4,5)` thay vì 1 mặt N-gon 8 cạnh; ép phẳng toàn bộ vòng đế bàn chân tại `Z = 0.0`.
- **Vertex Groups dựng sẵn**:
  - Gán luôn Vertex Groups theo vùng (`Head`, `Neck`, `Chest`, `Waist`, `Pelvis`, `Thigh/Shin/Foot`, `UpperArm/Forearm/Hand`) ngay khi tạo đỉnh → dùng được ngay cho cả **tách vỏ quần áo (Shell/Shrinkwrap)** lẫn **gợi ý Weight Paint**.

### 2.2. Modular Props (`mesh_adapter.py`)
- **Phễu / Vật thể rỗng kín nước (`lathe`)**:
  - Vẽ biên dạng 2D `(radius, z)` đi khép kín từ đáy ngoài → thành ngoài → miệng loe → vành trong → lòng rỗng → tâm đáy → `closed=True` + `remove_doubles(1e-5)` ở trục `r = 0`. Tạo độ dày thành thật, bóng đổ bên trong đẹp hơn nhiều so với xóa mặt đáy `cone`.
- **Ống uốn cong (`tube`)**:
  - Dùng **Parallel-Transport Frame (Bishop Frame)** dọc theo polyline để mặt cắt ống không bị xoắn (twist) khi đổi hướng 3D; giới hạn hệ số kéo góc `miter_scale <= 1.6` để khúc cua gắt không bị phình nhọn.
  - **Lỗi dễ gặp khi `mirror_x=True` cho `tube`**: Ống có các điểm cục bộ bất đối xứng theo trục X (ví dụ uốn ra `+X`). Khi tạo bản `_R`, phải lật tọa độ đỉnh `v.co.x = -v.co.x` rồi gọi `recalc_face_normals`, nếu chỉ đảo vị trí object thì ống sẽ bị ngược hướng!
- **Ghép mảnh có Neo (`Anchor`)**:
  - **Lỗi đã gặp (*Guard Dog* vòng 1)**: Đuôi có góc xoay `rx = -38°` nhưng `overlap = 0.032m` là quá nhỏ → nhìn góc Side thấy khe hở đen giữa gốc đuôi và thân. Khi bộ phận bị xoay nghiêng, luôn tăng `overlap` (`0.05–0.07m`) và kiểm tra bằng góc Side.
  - **Chiều cao chân đối xứng**: Khi chân sau gồm nhiều khúc nghiêng (`thigh` + `shin` + `paw`) còn chân trước là 1 khúc thẳng, phải kiểm tra góc Side để đảm bảo 4 bàn chân chạm cùng mặt phẳng `Z = 0`.
- **Gạch xếp so le (`Money Cannon` vòng 1)**:
  - Kiểm tra kỹ độ rộng gạch ở cả 4 mặt (`Front/Back` và `Left/Right`) theo hàng chẵn/lẻ, tránh khe đen quá rộng ở giữa tường bên.

---

## 3. Bẫy API Blender 5.0+ & Quy ước Shading

1. **KHÔNG dùng `mesh.use_auto_smooth`** (đã bị xóa từ Blender 4.1+):
   - Thay bằng đánh dấu cạnh sắc trực tiếp trong `bmesh`: `f.smooth = True` và `e.smooth = (e.calc_face_angle(0.0) <= radians(sharp_angle))`.
2. **Phân biệt Shading cho Props vs Nhân vật**:
   - **Hard-surface / Props**: Dùng `shade="auto"` (đánh Sharp Edge cyan ở góc > 35°) + modifier `WeightedNormal(keep_sharp=True)`. Đường màu xanh ngọc trong Edit Mode chỉ là Sharp Edge, **không khóa mesh**, vẫn edit bình thường (muốn bỏ: `A → Ctrl+E → Clear Sharp`).
   - **Organic / Nhân vật**: Dùng `shade_smooth = True` mượt toàn thân, **không** đánh Sharp Edge lên da.
3. **Tên socket Principled BSDF & Workbench Preview**:
   - Trong Blender 4.x/5.x, kính trong suốt dùng socket `"Transmission Weight"` (fallback `"Transmission"`), phát sáng dùng `"Emission Color"` + `"Emission Strength"`.
   - Luôn gán đồng bộ `mat.diffuse_color = (r, g, b, alpha)` để render chụp nhanh bằng `BLENDER_WORKBENCH` (`color_type = 'MATERIAL'`, `light = 'STUDIO'`, `show_cavity = True`) vẫn hiện đúng màu vật liệu & độ trong suốt trong **~0.6–1.2 giây** mà không cần biên dịch shader EEVEE.
4. **Cài đặt & Reload Extension trên macOS Blender 5.1**:
   - Đường dẫn dev-install symlink: `~/Library/Application Support/Blender/5.1/extensions/user_default/meshforge -> .../meshforge/addon`.
   - Nếu Blender đang mở sẵn lúc tạo symlink → vào `Edit → Preferences → Add-ons → ⌄ (góc trên phải) → Refresh Local` mới hiện extension.
   - Mỗi lần sửa code Python trong `addon/` → bấm `F3 → Reload Scripts` trong Blender để nạp bản mới ngay không cần tắt mở lại.
5. **An toàn dữ liệu khi Edit tay**:
   - Collection `MeshForge_Build` luôn bị xóa sạch mỗi lần bấm `Build Model`. Trước khi chỉnh sửa tay hoặc gắn Rig, luôn bấm **Finalize (Parts)** hoặc **Finalize (1 Mesh)** để đẩy model sang `Scene Collection`.

---

## 4. Quy trình Visual Feedback Loop (Bắt buộc)

1. **Ảnh tham chiếu nhỏ trong cảnh lớn** (như *Guard Dog*): Luôn **crop phóng cận cảnh** vùng đối tượng trước khi phân tích tỷ lệ và màu sắc — không đoán mò từ ảnh tổng thể.
2. **Model Sheet 3 góc** (như *Anime Girl*): Luôn cắt thành 3 ảnh `ref_front.png`, `ref_side.png`, `ref_back.png` và đặt vào collection riêng `MeshForge_References` (ẩn khi render clay preview, bật X-Ray `Alt + Z` khi kiểm tra độ khớp trong Viewport).
3. **Luôn tự chụp & tự soi 4 góc (`preview.png`)**:
   - Chạy Blender headless build + render 4 góc (`Front / Side / Back / 3/4`) mất < 1.5s, kiểm tra `mesh_report.json` (`non_manifold_edges == 0`, kích thước `Z = 0`), rồi đọc trực tiếp `preview.png` để sửa các lỗi hình khối mà số liệu không nhìn ra được.

---

## 5. Hạng mục cần cải thiện tiếp (Backlog kỹ thuật)

- [ ] **Base Mesh v0.2.1**: Làm mượt hơn nữa vùng chuyển tiếp hông → đùi ngoài; thêm tùy chọn tách **5 ngón tay low-poly** và khối **mũi / tai đơn giản** trên đầu.
- [ ] **Clothing Module (Bước 3)**: Tách Shell từ Vertex Groups của Base Mesh + `Solidify` + `Shrinkwrap`; thêm hàm sinh **váy xếp ly (`pleated_skirt`)** theo sóng sin.
- [ ] **Hair Curves Module (Bước 4)**: Sinh tóc low-poly bằng Blender Curves (`BEZIER` + taper profile) bám quanh sọ đầu.
- [ ] **Texture Projection & Rigify Bridge (Bước 5)**: Chiếu texture 3 góc (`Front / Side / Back`) lên UV chuẩn + nút **Fit Rigify Metarig** khớp trực tiếp vào `spec.joints`.

---

### 8. Lỗi xoắn 45° ở khớp háng (Hip-Socket Angular Misalignment)
- **Hiện tượng**: Dù đã hạ `leg_rings[0]` xuống dưới `crotch_v` và tạo V-loop ở pelvis, khi bật **Shade Flat** vẫn thấy các cạnh chéo xoắn cắt ngang mặt trước háng và mặt sau mông (tạo vết nhăn/bóng tam giác gãy mặt).
- **Nguyên nhân gốc rễ**:
  - Socket hông trái `left_hip_socket = [pelvis[0], pelvis[1], pelvis[2], pelvis[3], pelvis[4], pelvis[5], pelvis[6], crotch_v]` có `pelvis[0]` nằm ở `X = 0` (**góc `-135°` Front-Inner** so với tâm đùi trái), `pelvis[1]` ở **góc `-90°` Front**, ..., `pelvis[6]` ở **`+135°` Back-Inner**, và `crotch_v` ở **`180°` Inner**.
  - Code cũ lại map `_LEG_ANGLES_L` bắt đầu từ `-90°` (`s_i = 0 → -90°`), khiến **toàn bộ 8 đỉnh của đùi bị lệch góc 45°** so với socket hông → mọi quad nối từ chậu xuống đùi đều bị xoắn chéo (non-planar)!
- **Cách khắc phục dứt điểm**:
  - Đồng bộ 1-1 `_LEG_ANGLES = [-135°, -90°, -45°, 0°, +45°, +90°, +135°, 180°]` trong `character_adapter.py` (và cập nhật lại index vòng bàn chân tương ứng với `s_i = 1` là mũi chân Front, `s_i = 5` là gót chân Back).
  - Kết quả: mọi cạnh dọc từ thân chảy thẳng xuống đùi không xoắn 1 độ nào, các quad ở vùng háng và mông phẳng tuyệt đối dưới Shade Flat, khe mông và nếp háng sắc nét chuẩn giải phẫu low-poly.
