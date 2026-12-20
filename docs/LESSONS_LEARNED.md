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

---

### 9. Các lỗi & bẫy Blender 5.1 đã phát hiện và xử lý triệt để (v0.2.0 Audit & Test Suite)

1. **`hasattr(bpy.ops.object, "...")` LUÔN trả về `True` trong Blender**:
   - **Bẫy**: `bpy.ops.object` là dynamic proxy (`BPyOpsSubMod`) nên `hasattr(bpy.ops.object, "armature_basic_human_metarig_add")` luôn là `True` kể cả khi chưa bật Rigify, khiến code bỏ qua bước `addon_enable(module="rigify")`.
   - **Cách tránh**: Luôn kiểm tra `"rigify" in context.preferences.addons` trước khi gọi operator, và gọi `bpy.ops.object.armature_basic_human_metarig_add()` **không truyền `location=`** (Blender 5.1 không nhận tham số `location` trên operator này).
2. **`ReferenceError: StructRNA of type Object has been removed` sau `bpy.ops.object.join()`**:
   - **Bẫy**: Khi join nhiều mesh trong `finalize_model_to_scene(join=True)`, các mesh phụ bị xóa khỏi `bpy.data.objects`. Nếu sau đó duyệt lại list `objs` ban đầu để tìm `EMPTY` xóa đi sẽ crash `ReferenceError`.
   - **Cách tránh**: Tách sẵn `empty_objs = [o for o in objs if o.type == "EMPTY"]` **trước** khi gọi `join()`, luôn ép về `OBJECT` mode trước mọi operator cấp object, và lưu `mw = obj.matrix_world.copy()` trước khi `obj.parent = None` để không mất transform.
3. **Cạnh dây nội bộ (1 non-manifold edge) trong `lathe` khi 2 điểm liên tiếp có `r = 0`**:
   - **Bẫy**: Nếu profile `lathe` kết thúc bằng 2 điểm trục liên tiếp `(0.0, 0.03)` → `(0.0, 0.00)` (như đáy phễu `brass_funnel`), vòng nối quad + `remove_doubles` sẽ tạo ra 1 cạnh dây (wire edge) nối 2 cực bên trong khối đặc.
   - **Cách tránh**: Trong `_build_lathe_bmesh()`, tạo đúng 1 đỉnh cực cho điểm có `|r| <= 1e-6`, nối tam giác vào cực, và **bỏ qua** cặp 2 điểm cực liên tiếp.
4. **Cực 12 tam giác (12-pole triangle fan) ở đỉnh đầu nhân vật**:
   - **Bẫy**: Đóng chóp đầu 12 đỉnh bằng 1 điểm `crown_v` sinh ra 12 tam giác chụm cực → khi chạy Catmull-Clark Subdivision (`sculpt_adapter.py`) tạo nếp nhăn/pinch trên đỉnh đầu.
   - **Cách tránh**: Đóng nắp vòng 12 đỉnh bằng **lưới `2×4` toàn Quad** (3 đỉnh nội tâm `i_f`, `i_m`, `i_b` trên trục đối xứng `X = 0` → 8 mặt quad, 0 tam giác, 100% quad base mesh).
5. **Tâm cục bộ của `tube` lệch khỏi `(0, 0, 0)`**:
   - **Bẫy**: `tube()` nhận danh sách điểm 3D trực tiếp (có thể không đối xứng quanh gốc như ống `money_cannon.py`), nên tính AABB giả định tâm `(0, 0, 0)` sẽ làm lệch anchor `on_top_of` / `bounds`.
   - **Cách tránh**: Tính `_part_local_center_offset()` riêng cho `tube` trong `dsl.py` khi resolve anchor & bounding box mà không làm thay đổi tọa độ điểm gốc của blueprint.
6. **Reset `Emission Strength` về `0.0` khi tái sử dụng Material**:
   - **Bẫy**: Chỉ set `Emission Strength` bên trong `if mat_spec.emission > 0.0:` khiến material cũ vẫn phát sáng mãi sau khi chỉnh về `0.0`.
   - **Cách tránh**: Luôn gán `bsdf.inputs["Emission Strength"].default_value = max(0.0, float(mat_spec.emission))` ở mọi lần build.
7. **Đồng bộ `joints` & `non_manifold` sau `sculpt_adapter.py` + chuẩn hóa mặt theo `head_span`**:
   - **Bẫy**: Sculpt re-ground `v.co.z -= min_z` làm lệch tọa độ `joints` so với lưới; công thức mặt chia theo chiều cao toàn thân `H` làm lệch mắt/mũi/miệng trên archetype đầu to (`child`, `teen_female`); thiếu nhánh `gender="female"`.
   - **Cách tránh**: Trả về `(verts, faces, quads, tris, non_manifold, shift_z)` từ `sculpt_adapter`, dịch `joints` theo `shift_z`, lưu `obj["meshforge_joints"]` trực tiếp lên object để `Fit Rigify` hoạt động mọi lúc, và chuẩn hóa tọa độ mặt theo `head_span = z_head_top - z_neck`.
8. **Auto-Reload timer mất sau khi mở lại file `.blend` & Preview bị lẫn object ngoài**:
   - **Cách tránh**: Đăng ký `@persistent` `load_post` handler để tự bật lại watcher; trong `preview_adapter.py`, tạm ẩn (`hide_render = True`) mọi object ngoài `MeshForge_Build` (khôi phục trong `finally:`), dùng camera `ORTHO` thật cho 3 góc Front/Side/Back và ghép ảnh bằng `numpy`.
9. **Kiểm thử tự động chống hồi quy (Regression Testing)**:
   - Pure-Python Core test: `python3 -m unittest discover -s tests -p "test_*.py" -v`
   - Blender 5.1 Headless Integration test: `/Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup --python-exit-code 1 --python tests/blender_integration_test.py` (luôn dùng `--factory-startup` để tránh xung đột đăng ký với symlink extension đang bật sẵn).
