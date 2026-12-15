# BÁO CÁO 20: PHÂN TÍCH 9 VIDEO YOUTUBE PATH OF EXILE 2 & VÁ TRIỆT ĐỂ 3 LỖI ĐÁNH LOẠN XẠ / CHECKPOINT / CHẠY VÒNG QUANH (TASK-053)
========================================================================================================================================
- **Task ID**: `TASK-053`
- **Ngày thực hiện**: `2026-12-15`
- **Nguồn dữ liệu tải & băm cảnh**: `E:\Auto Game\Tools\study_videos\poe2_yt\` (tải bằng Cookie tại `E:\Auto Game\Tools\AI-downloader\cookies\www.youtube.com_cookies.txt`, `yt-dlp 2026.12.12` + `deno` + `PySceneDetect` + `FFmpeg`).

---

## 1. TỔNG HỢP 9 VIDEO YOUTUBE PATH OF EXILE 2 ĐÃ TẢI & BĂM CẢNH (`396.4 MB` · `306` SCENES)

| STT | Video ID | Tiêu đề / Kênh | Dung lượng 720p | Cảnh PySceneDetect / Keyframes | Trọng tâm chưng cất |
| :-: | :--- | :--- | :---: | :---: | :--- |
| 1 | `6iR6HEL2RqE` | *FULL CAMPAIGN Warrior Leveling BUILD (Spud The King)* | `63.6 MB` | `27` / `12` | Lộ trình Warrior Act 1–4, Clearfell Encampment NPCs, Boss Red-Flash aura, khắc Uncut Skill Gem |
| 2 | `Uf6a-lWCmUc` | *Warrior Act 1 to 4 in 5 Hours (P4wnyhof)* | `86.8 MB` | `44` / `12` | Lộ trình Riverbank → Bloated Miller → cổng `CLEARFELL ENCAMPMENT` → NPC `Renly (!)` |
| 3 | `rN_5qF7pXj8` | *Path of Exile 2: 1.0 #1 (Chang Doran)* | `29.7 MB` | `34` / `12` | Chuyển cảnh Act 1, cổng hầm ngục & boss endgame |
| 4 | `GlHEAvKflGU` | *Path of Exile 2: 1.0 #4 — Chap 5 (Chang Doran)* | `50.4 MB` | `24` / `12` | Waypoint xanh trên sàn, mở `DOOR`, cập nhật chuỗi nhiệm vụ |
| 5 | `QKiVjS1o85o` | *Path of Exile 2: 1.0 #3 (Chang Doran)* | `44.1 MB` | `21` / `12` | Điều hướng hầm ngục bản đồ phủ `Tab`, Checkpoint & cửa phòng |
| 6 | `ZKF1oMDsE08` | *PATH OF EXILE 2 #2 — Qua Act 2 (Vua Trò Chơi)* | `15.9 MB` | `11` / `11` | **Bản đồ thế giới (`U`)**, ghim nhiệm vụ, cây kỹ năng Passive Tree (`P`) |
| 7 | `EeyGLvEIp9k` | *Làm tí POE 2 nào! 1.0 (LeoPio)* | `22.9 MB` | `9` / `9` | Bảng Options Click-to-Move, bảng Skills (`G`), hình dáng sảnh Boss Riverbank trên Minimap |
| 8 | `_N_87s_NtcU` | *Hướng dẫn tân thủ PoE 2 (Leo Gaming)* | `64.6 MB` | `130` / `12` | Tổng quan cơ chế tân thủ, League, hành trang & chuẩn bị build |
| 9 | `EXLPJrfMNkk` | *PATH OF EXILE 2 #1 — Bước chân vào vùng đất chết* | `18.3 MB` | `6` / `6` | Bảng Skills (`G`), bố cục map *Clearfell* & các điểm Checkpoint |

---

## 2. GIẢI PHẪU NGUYÊN NHÂN GỐC & VÁ TRIỆT ĐỂ 3 LỖI THỰC CHIẾN (`OBSERVED` TRÊN `seg01_t361s.png` & `seg01_t241s.png`)

### Lỗi 1: Không có quái cũng đánh đấm loạn xạ (`Rolling Slam Q` + `Mace Strike` 59 lần vào ngọn đuốc)
- **Nguyên nhân gốc (`OBSERVED`)**: Trên ảnh thật `seg01_t361s.png`, **ngọn đuốc lửa cạnh cầu gỗ** tại `(1036, 710)` có cụm màu cam-đỏ kích thước `66×25` (tỷ lệ `2.64`, `g≈72`) vượt qua bộ lọc cũ (`aspect >= 2.1`, `g < 85`) nên bị nhận nhầm là thanh máu quái vật VÀ nhãn vật phẩm rơi! Nhân vật đứng yên trên cầu tung `Rolling Slam (Q)` & `Mace Strike` 59 lần vào ngọn đuốc dù xung quanh sạch bóng quái.
- **Bản vá (`perception.py`)**:
  - Siết bộ lọc thanh máu quái PoE 2 sang **đỏ thẫm phẳng mỏng**: `g < 55`, `b < 55`, `r - max(g, b) > 72`, chiều cao `bh <= 1.5% * H`, tỷ lệ ngang **`bw / bh >= 3.0`**, độ đặc chữ nhật **`>= 0.42`**.
  - Siết `_detect_loot_labels` cho PoE 2 yêu cầu **khung hộp nền tối (`luma < 34 >= 22%`)** + tỷ lệ ngang `>= 1.8`.
- **Xác thực trên đúng ảnh `seg01_t361s.png`**: `enemies = 0`, `loot = 0`, `state = NAVIGATION`!

### Lỗi 2: Không nhận ra điểm Checkpoint & bị đứng hình trong bảng `CHECKPOINTS`
- **Nguyên nhân gốc (`OBSERVED`)**:
  - Trụ đá **Checkpoint** phát sáng **xanh lam đậm (cobalt)** không khớp ngưỡng cyan cũ; đồng thời trong PoE 2, **Checkpoint tự động kích hoạt khi đi ngang qua** — việc click liên tục vào trụ đá sẽ mở màn hình dịch chuyển toàn màn hình **`CHECKPOINTS`** (`seg01_t241s.png`), làm nhân vật đứng im tại chỗ!
- **Bản vá (`perception.py` + `poe2_pro_player_worker.py`)**:
  - Bổ sung `detect_poe2_checkpoint_pillar()` (bắt chính xác trụ đá xanh lam tại `(1356, 391)` trên `seg01_t361s.png`) để tránh click lặp vào trụ Checkpoint.
  - Bổ sung `detect_poe2_checkpoints_modal_open()` (bắt biểu ngữ vàng `"CHECKPOINTS"` + nút `X` đỏ trên `seg01_t241s.png` → `True`) để tự nhấn `Esc` đóng ngay.

### Lỗi 3: Nhân vật chạy loanh quanh 1 khu vực & bị nhảy sang Chrome khi mở Pause Menu
- **Nguyên nhân gốc (`OBSERVED`)**:
  1. Đánh nhầm ngọn đuốc ngay trước lối vào **`Besieged Encampment`** (chỉ cách 20m hướng Tây-Bắc `(-0.5, -0.866)` qua cầu gỗ!) cộng với bấm nhầm trụ Checkpoint giữ chân nhân vật ngay tại cây cầu.
  2. `FocusGuard` cũ dùng logic OR (process hoặc title) nên khi bảng `GAME PAUSED` bị click nhầm `REFER A FRIEND` mở tab Chrome có chữ `"Path of Exile 2"`, `FocusGuard` bám nhầm sang Chrome; đồng thời `watchdog.py` gặp lỗi `WinError 5` tranh chấp đọc/ghi `heartbeat.json`.
- **Bản vá (`perception.py`, `agent_runner.py`, `watchdog.py`, `poe2_pro_player_worker.py`)**:
  - Bổ sung **La bàn Mục tiêu Minimap (`_detect_minimap_objective_vector`)** + **Anti-Backtrack Frontier LiDAR** (phạt hướng lùi `0.28x`) — trên `seg01_t361s.png` đã khóa thẳng hướng `(-0.5, -0.866)` xuyên cầu gỗ vào **`Besieged Encampment`**!
  - Bổ sung `detect_poe2_pause_menu_open()` (tự bấm `RESUME GAME`, xác thực `PAUSE_FRAME: True / NORMAL_FRAME: False`), `detect_poe2_quest_npc_or_gate()` (bắt NPC dấu `!` vàng & cổng xanh), `detect_poe2_red_flash_telegraph()` (né chớp đỏ Boss), bật `FocusGuard(..., require_both=True)` và thêm cơ chế thử lại an toàn cho `write_heartbeat()`.

---

## 3. KIỂM THỬ XÁC THỰC (`18/18` WINDOWS AGENT + MACOS PASS)
- Đã bổ sung `test_17_poe2_quest_objective_compass_anti_backtrack_and_red_flash` và `test_18_poe2_torch_false_enemy_filter_and_checkpoints_modal` tại `apps/windows-agent/tests/test_agent_suite.py` — **18/18 PASS**.
