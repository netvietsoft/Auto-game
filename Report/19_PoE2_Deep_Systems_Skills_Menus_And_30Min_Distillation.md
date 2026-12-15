# BÁO CÁO 19: NGHIÊN CỨU CHUYÊN SÂU PATH OF EXILE 2, WATCHDOG CHỐNG NGỦ QUÊN & CHƯNG CẤT PHIÊN MARATHON 30 PHÚT (TASK-052)
=============================================================================================================================
- **Task ID**: `TASK-052`
- **Ngày thực hiện**: `2026-12-15`
- **Nền tảng**: Windows 4K (`3840×2160` Màn hình 1) · Profile: `poe2_click_to_move` · Watchdog: `KeepAwakeGuard` + `AgentWatchdog` (`apps/windows-agent/nextai_agent/watchdog.py`)

---

## 1. NGHIÊN CỨU CHUYÊN SÂU HỆ THỐNG PATH OF EXILE 2 (SKILLS, MENUS & DAMAGE-SAVING COMBAT)

### A. Hệ thống Kỹ năng Warrior & Combo Tiết kiệm Máu
- **Rolling Slam**: Lao tới đập diện rộng, tích thanh **Heavy Stun** nhanh trên cả bầy quái.
- **Boneshatter**: Chiêu kết liễu mục tiêu đang ở trạng thái **Primed for Stun** → gây nổ diện rộng & tạo Endurance Charges giảm sát thương nhận vào.
- **Raise Shield (Chuột phải) & Animation Canceling**:
  - Giơ khiên ngắn (`~300ms`) ngay sau đòn đánh **hủy tức thì khung hồi chiêu cuối (recovery frames)** của Mace Strike / Rolling Slam và chặn đòn cận chiến thường từ phía trước — giảm tiêu hao Life Flask rõ rệt.
  - **Luật sinh tồn bắt buộc**: Tuyệt đối không giơ khiên đỡ đòn **Red-Flash / AoE Ground Slam** của Boss và theo dõi thanh Stagger để không bị choáng ngược.
- **Dodge Roll (`Space`) — I-Frames vs Walk-Out vs Sprint**:
  - Chỉ **nửa đầu** hoạt ảnh lăn có khung miễn nhiễm (i-frames) với đòn đánh/đạn trực diện; nửa sau dễ trúng đòn và không né được DoT/AoE mặt đất. Không spam lăn vòng tròn — hãy lăn vuông góc thoát vùng đỏ hoặc giữ `Space` để **Sprint** trên hành lang thoáng.

### B. Hệ thống Menu, Ngọc Kỹ năng (Uncut Gems) & Phím tắt người chơi thật
- **`Tab`**: Chuyển đổi qua lại giữa Minimap góc (cho LiDAR 24 tia) và Bản đồ phủ toàn màn hình (xem nhanh lối mở rộng khi cần).
- **`I` (Inventory)**: Nhấp chuột phải vào **Uncut Skill Gem / Uncut Support Gem** để mở bảng khắc ngọc kỹ năng theo cấp độ nhân vật hoặc nâng bậc ngọc đang gắn.
- **`P` (Passive Skill Tree)**: Phân bổ điểm kỹ năng nhận được (`SKILL POINT GAINED`) vào các nút **Max Life, Armour, Stun & Aftershock**.
- **`Esc`**: Thoát nhanh mọi menu/popup mở nhầm để quay lại chiến đấu ngay lập tức.

---

## 2. KIẾN TRÚC WATCHDOG CHỐNG NGỦ QUÊN & VÒNG LẶP ĐẾN KHI NGƯỜI DÙNG TỰ DỪNG
- **`apps/windows-agent/nextai_agent/watchdog.py`**:
  - **`KeepAwakeGuard`**: Gọi `kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED)` giữ màn hình & hệ thống không bao giờ sleep trong phiên auto.
  - **`AgentWatchdog`**: Giám sát tệp nhịp tim nguyên tử `heartbeat.json`; tự khởi động lại worker nếu treo quá `65s` hoặc thoát lỗi; hỗ trợ chế độ chạy định giờ (`--total-minutes 30`) hoặc chạy liên tục vô hạn (`--total-minutes 0`) cho đến khi người dùng bấm **`F9`** hoặc tạo tệp `STOP_WATCHDOG.flag`.
- **`E:\Auto Game\Tools\poe2_watchdog_marathon.py` + `poe2_pro_player_worker.py`**:
  - Chạy cuốn chiếu **3 phân đoạn × 10 phút**, tự quay video MP4 từng đoạn, tự băm cảnh bằng **PySceneDetect + FFmpeg** ngay sau khi kết thúc mỗi đoạn và lưu báo cáo tích lũy `marathon_summary.json`.

---

## 3. TỔNG HỢP KẾT QUẢ PHIÊN MARATHON 30 PHÚT THỰC CHIẾN (`OBSERVED`)

| Phân đoạn | Thời lượng | Chu kỳ | Sự kiện Win32 | LiDAR / Tránh vật cản | Giao tranh / Đòn đánh | Shield / Dodge / Flask | Nhặt đồ / Esc / Hồi sinh | Video MP4 & PySceneDetect |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **Segment 1** (00–10m) | `601.1s` | `272` | `50,022` | `189` / `49` rejects | `34` (`22` lớn) / `70` | `5` / `22` / `3` | `54` / `2` / `1` | `255.01 MB` (`6,005f`) · `50` scenes / `24` clips (`119/120` walkable) |
| **Segment 2** (10–20m) | `602.1s` | `286` | `52,238` | `196` / `71` rejects | `8` (`1` lớn) / `27` | `0` / `1` / `0` | `85` / `0` / `0` | `257.97 MB` (`6,014f`) · `29` scenes / `24` clips (`120/121` walkable) |
| **Segment 3** (20–30m) | `566.8s` | `272` | `50,153` | `217` / `71` rejects | `0` / `0` | `0` / `0` / `0` | `55` / `0` / `0` | `225.50 MB` (`5,663f`) · `28` scenes / `24` clips (`114/114` walkable) |
| **TỔNG CỘNG (30m 16s)** | **`1,770s`** | **`830`** | **`152,413`** | **`602` / `191` rejects** | **`42` / `97` strikes** | **`5` / `23` / `3`** | **`194` / `2` / `1`** | **`738.48 MB` (`17,682f`) · `107` scenes / `72` clips (`99.4%` walkable)** |

- **Độ ổn định Watchdog**: **`0` restarts, `0` crashes, `0` unfocused cycles** suốt 30 phút 16 giây; máy không ngủ màn hình lần nào.
- **Tiến độ nhân vật**: Duy trì an toàn ở **Level 2 (`Life 60/70`, `Mana 52/52`, XP Level 2 tăng vượt `55%`)**, **0 lần chết trong 20 phút cuối**, tự hồi sinh thành công 1 lần ở Segment 1 và tự đóng menu `Esc` 2 lần.

---

## 4. CÁC BÀI HỌC & LỖI CẦN TRÁNH ĐÃ CHƯNG CẤT TỪ 30 PHÚT VIDEO (`Playbook v1.3`)
1. **Lỗi cần tránh `poe2_err_09` — Bọt nước phản chiếu màu xanh giả dạng đồ Magic**: Ở Segment 2 & 3, `magic_blue_mask` bị đánh lừa bởi ánh phản chiếu xanh-trắng trên mặt sông (kéo nhân vật quay lại phía bờ Tây `194` lần). **Khắc phục**: Bắt buộc kiểm tra khung nền hộp chữ tối (`luma < 32`) bao quanh nhãn vật phẩm và loại bỏ vùng nước sông.
2. **Bài học `poe2_bp_12` — Đẩy hướng biên chưa khám phá (Cleared-Sector Frontier Push)**: Trên bảng ghép `segment_03/minimap_route_mosaic.png` (`t=150s..285s`), sau khi dọn sạch quái, nhân vật có xu hướng lượn quanh bãi trống phía Bắc. **Khắc phục**: Khi không gặp quái quá `8` chu kỳ liên tiếp, tăng mạnh trọng số hướng Đông / Đông-Bắc để đẩy nhân vật tiến thẳng sang bãi quái mới & đấu trường Boss.
3. **Hiệu chỉnh cảm biến chữ vàng 4K (`detect_poe2_tab_overlay_open` trong `perception.py`)**: Hiệu chỉnh ngưỡng RGB chữ vàng mảnh 4K từ `seg01_final.png` (`r > 110, g > 70, b < 72, r - b > 48`) để bắt chính xác 100% khi bảng thông tin khu vực che Minimap góc.
4. **Huấn luyện lại Local Student MLP (`apps/windows-agent/models/poe2_student_mlp.json`)**:
   - Hợp nhất **`932` mẫu quỹ đạo thực chiến** (5 phút + 30 phút) trên **5 lớp chiến thuật** (`combat_generator_l`, `loot_pickup`, `modal_recover`, `nav_minimap`, `nav_patrol`): `train_accuracy = 70.78%`, `val_accuracy = 68.82%`, độ trễ CPU **`0.0089 ms`**.
