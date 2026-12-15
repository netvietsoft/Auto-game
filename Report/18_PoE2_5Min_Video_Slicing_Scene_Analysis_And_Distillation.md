# BÁO CÁO 18: PHIÊN AUTO CHƠI 5 PHÚT, BĂM VIDEO CẢNH BẰNG PYSCENEDETECT & CHƯNG CẤT TRI THỨC PATH OF EXILE 2 (TASK-051)
========================================================================================================================
- **Task ID**: `TASK-051`
- **Ngày thực hiện**: `2026-12-15`
- **Nền tảng thực thi**: Windows 4K (`3840×2160` Màn hình 1) · Game: **Path of Exile 2 (Act 1 — The Riverbank)** · Profile: `poe2_click_to_move`
- **Thư mục công cụ tải từ Git**: `E:\Auto Game\Tools\` (`PySceneDetect`, `ffmpeg-python`, `OpenCV 5.1.0`, `bin\ffmpeg.exe`, `.venv` độc lập)

---

## 1. BỘ CÔNG CỤ BĂM VIDEO & PHÂN TÍCH ẢNH ĐÃ TẢI VỀ `E:\Auto Game\Tools\`
| Công cụ / Script | Nguồn gốc | Vai trò |
| :--- | :--- | :--- |
| `E:\Auto Game\Tools\PySceneDetect` | `git clone https://github.com/Breakthrough/PySceneDetect.git` (`v0.7.5-dev0`) | Phát hiện chuyển cảnh tự động (`ContentDetector`), băm video dài thành các phân đoạn cảnh độc lập |
| `E:\Auto Game\Tools\ffmpeg-python` | `git clone https://github.com/kkroening/ffmpeg-python.git` | Wrapper Python điều phối luồng ghi & cắt ghép FFmpeg |
| `E:\Auto Game\Tools\bin\ffmpeg.exe` | Cài qua `imageio-ffmpeg` vào `Tools\.venv` | Quay màn hình trực tiếp (`gdigrab` H.264 MP4) và cắt nhanh từng clip cảnh không mất chất lượng (`-c copy`) |
| `E:\Auto Game\Tools\poe2_5min_recorder_runner.py` | Tự động hóa quay + chơi + ghi JSONL | Vừa điều khiển Path of Exile 2 bằng LiDAR 24 tia vừa quay MP4, chụp ảnh màn hình & minimap mỗi 45s và ghi 103 mẫu demo JSONL |
| `E:\Auto Game\Tools\slice_and_analyze_video.py` | Băm video & ghép bảng lộ trình | Băm MP4 thành 24 clip cảnh + 24 keyframe, lấy mẫu mỗi 5s (61 điểm), xuất `scenes_contact_sheet.png` và `minimap_route_mosaic.png` |

---

## 2. KẾT QUẢ PHIÊN AUTO CHƠI TRỰC TIẾP 5 PHÚT (`OBSERVED`)
| Chỉ số | Giá trị thực đo | Ghi chú |
| :--- | :---: | :--- |
| **Thời lượng thực tế** | **`302.06 giây`** (`5m 02s`) | Liên tục 100%, `0` chu kỳ mất focus (`unfocused_cycles = 0`) |
| **Tử vong / Hồi sinh** | **`0 lần chết`** | **Sống sót 100% suốt 5 phút**, HP duy trì `90%–96%` ở hầu hết các chu kỳ |
| **Tiến độ nhân vật** | **Lên Level 2!** | Máu tối đa tăng `58 → 70`, Mana tăng `48 → 52`, nhận `+1 SKILL POINT GAINED` & nhặt buff Fire Shrine |
| **Tổng sự kiện Win32 OS** | `18,769` sự kiện | Chuột đường cong Cubic Bézier + phím phần cứng DirectInput Scancode |
| **Điều hướng LiDAR & Tránh vật cản** | `89` bước LiDAR · **`41` lần từ chối vật cản** | Chủ động loại bỏ 41 tọa độ bụi rậm tối/mặt sông trước khi click; `61/61` mẫu 5s đi trên nền `walkable_ground` |
| **Giao tranh & Sinh tồn** | `14` lần khóa mục tiêu (`8` mục tiêu lớn) · `41` đòn Mace Strike · `4` lần uống Flask `1` · `10` lần Dodge Roll | Chai Life Flask `1` cuối phiên vẫn còn `26.6%` charges (không cạn bình như phiên 3 phút trước!) |
| **Video MP4 & Dữ liệu ghi được** | **`134.77 MB`** (`3,219` frames, `301.25s`) | `poe2_5min_gameplay.mp4` + `103` mẫu quỹ đạo `poe2_5min_demos.jsonl` + 8 ảnh mốc + 2 ảnh Actions |

---

## 3. PHÂN TÍCH CẢNH BĂM VIDEO (PYSCENEDETECT) & BẢN ĐỒ LỘ TRÌNH (`OBSERVED`)
- **Tổng số cảnh PySceneDetect phát hiện**: **`28` chuyển cảnh tự nhiên** → cắt xuất **`24` clip MP4** (`scene_01` → `scene_24`) và **`24` ảnh keyframe** cùng bảng lưới tổng hợp `scenes_contact_sheet.png`.
- **Phân tích theo mốc 5 giây (`61` mẫu dọc video)**:
  - `NAVIGATION`: `53` mẫu · `COMBAT`: `8` mẫu · `low_motion_or_stuck_samples`: **`0`** · `empty_flask_samples`: **`0`** · `dead_samples`: **`0`** · `lidar_walkable_ok`: **`61/61` (100%)**.
- **Ghép 20 ảnh Minimap lộ trình (`minimap_route_mosaic.png`, mỗi 15s từ `t=000s` → `t=285s`)**:
  - **`t=000s → t=060s`**: Minimap góc phải-trên hiển thị rõ ràng, nhân vật thoát khỏi vũng xuất phát bờ sông, vượt cầu gỗ và băng qua khu đảo đá.
  - **`t=071s` (chuyển cảnh `S08 → S09`)**: **Phát hiện cực kỳ quan trọng từ ảnh băm video** — chế độ bản đồ phủ toàn màn hình (`Tab`) vô tình bật lên làm góc phải-trên đổi từ *Minimap góc* sang **bảng chữ vàng thông tin khu vực** (*The Riverbank / Monster Level: 1 / Conquerors of Wraeclast League / Hong Kong Realm*), khiến bộ đọc Minimap LiDAR mất đường viền tường từ phút thứ 1:15 đến phút thứ 5:00 và phải quay về hướng dự phòng!
  - **`S15 (109s–135s)`**: Ảnh keyframe ghi lại rõ khoảnh khắc **Active Cursor Radar khóa trúng quái** — thân quái phát sáng viền đỏ rực kèm thanh máu đỏ trên-giữa màn hình và sau đó nhân vật hạ quái lên **Level 2 (`SKILL POINT GAINED`)**.

---

## 4. 3 KINH NGHIỆM MỚI ĐÃ CHƯNG CẤT VÀO MÃ NGUỒN & PLAYBOOK V1.2
1. **Cảm biến bảo vệ Minimap góc (`detect_poe2_tab_overlay_open` trong `perception.py` & `poe2_bp_10_corner_minimap_tab_guard`)**:
   - Đọc mật độ các dòng chữ vàng xếp chồng ở góc phải-trên `[0.84..0.995, 0.02..0.185]`. Ngay khi phát hiện bảng thông tin khu vực (bản đồ phủ `Tab` đang mở), Agent tự nhấn `Tab` 1 lần để trả về Minimap góc cho LiDAR hoạt động liên tục 100%.
2. **Chặn nhận nhầm bụi đỏ/lửa thành thanh máu quái & loại trừ banner Level-Up (`poe2_err_08`)**:
   - Nâng tỷ lệ khung ngang tối thiểu cho thanh máu trên đầu quái PoE 2 từ `1.8` lên **`2.1`** (`perception.py`), tránh đánh nhầm bụi cây đỏ hoặc đốm lửa Shrine; đồng thời loại trừ vùng banner `SKILL POINT GAINED` `[0.20..0.46, 0.74..0.88]` khỏi danh sách nhãn nhặt đồ.
3. **Huấn luyện thành công Mô hình Student cục bộ riêng cho Path of Exile 2 (`apps/windows-agent/models/poe2_student_mlp.json`)**:
   - Huấn luyện trực tiếp từ **`103` mẫu quỹ đạo thực chiến 5 phút** (`poe2_5min_demos.jsonl`) trong `0.019s`:
   - **`train_accuracy = 86.59%`**, **`val_accuracy = 90.48%`**, độ trễ suy luận CPU **`0.0102 ms`** (`3` lớp hành động: `combat_generator_l`, `nav_minimap`, `nav_patrol`).

---

## 5. XÁC THỰC KIỂM THỬ
- **Windows Agent Test Suite**: **15/15 PASS** (bổ sung `test_15_poe2_tab_overlay_guard_and_distilled_student_model` xác thực cảm biến bản đồ phủ `Tab` và suy luận mô hình `poe2_student_mlp.json`).
- **macOS Agent Test Suite**: **PASS (`0 FAILED`)**.
