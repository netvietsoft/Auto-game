# BÁO CÁO KỸ THUẬT 22: KIẾN TRÚC ĐIỀU HƯỚNG AN TOÀN THEO BẰNG CHỨNG P0–P4 (TASK-055)
======================================================================
- **Nhánh Git**: `feat/ai-game-agent-hybrid`
- **Phạm vi kiểm chứng**: **100% Ngoại tuyến (Offline Image Analysis + Closed-Loop Grid Simulation, `0` OS inputs gửi vào game)** — tuân thủ nghiêm ngặt Điều 7.3 / Điều 17 Terms of Use.
- **Mục tiêu giai đoạn 1**: Hoàn thiện một chặng từ điểm xuất phát đến đúng cổng, phân biệt được nhiều cổng, dừng sạch khi thiếu bằng chứng (`WAIT_TARGET` / `PAUSE_REVIEW`), và chỉ xác nhận hoàn thành khi tên khu đến được đọc nhất quán sau chuyển cảnh.

---

## 1. ĐỐI CHIẾU TRƯỚC & SAU TRÊN 7 CA TÁI HIỆN (1280×720)

| Ca thử (1280×720, tắt Backend & Student) | Kết quả bản gốc (`a529b96`) | Kết quả sau bản vá P0–P4 (`TASK-055`) | Trạng thái |
| :--- | :--- | :--- | :---: |
| **1. Cổng bên trái** | Tâm cam gộp `(111,92)` lệch `23.8 px`, đề xuất đi phải `(+1,0)` | Tách cụm liên thông: tâm nhân vật đúng `(134,86)` (**sai số `<1.0 px`**), hướng trái (`vx < -0.70`), điểm click `< 640` | `PASS` |
| **2. Cổng bên phải chếch xuống** | Hướng `(+0.866,-0.5)` lệch Đông-Bắc | Bỏ thiên vị Đông-Bắc + cắt trần khoảng cách tia theo cự ly cổng: hướng chuẩn Đông-Nam (`vx > 0.65, vy > 0.15`) | `PASS` |
| **3. Hai cổng giống nhau** | Gộp thành 1 điểm giữa, vẫn sinh hướng đi | Trích riêng `2` `MapCandidate`, trả `target_status="WAIT_TARGET"`, `minimap_heading=None`, `action="wait"` | `PASS` |
| **4. Chỉ có chữ vàng** | Hàm Tab báo nhầm + rơi sang vệt vàng Diablo IV | Yêu cầu `>=3` dòng chữ vàng tách biệt + không rơi sang `_compute_minimap_heading()`: `tab=False`, `LOST_MINIMAP`, `action="wait"` | `PASS` |
| **5. Chỉ có tường (không đích)** | Tự thiên vị Đông-Bắc, đề xuất đi sang phải | Loại bỏ vector mặc định `(0.85,-0.42)` khi thiếu đích/đối xứng: `target_status="NO_TARGET"`, `action="wait"` | `PASS` |
| **6. Nước ở điểm cuối** | Kiểm `(922,338)` nhưng xuất `(998,360)` là `river_water` | Thống nhất gốc `(0.50W, 0.47H)`, phép chiếu bảo toàn tỉ lệ & kiểm toàn hành lang + điểm cuối + vòng `±6px` jitter (`verified_move_xy`) | `PASS` |
| **7. Mất minimap (10/10 khung)** | `10/10` sinh di chuyển, đổi sang tuần tra/thoát kẹt | **`0/10` khung sinh di chuyển**, chuyển `PAUSE_REVIEW` (`safety_hold=True`), lưu ảnh PNG + JSON chẩn đoán | `PASS` |

---

## 2. KIẾN TRÚC ĐÃ TRIỂN KHAI (`P0` → `P4`)

### P0 — Cổng Kiểm Duyệt Cuối Chung (`FinalActionSafetyGate`) & Watchdog
- **File**: `apps/windows-agent/nextai_agent/navigation_engine.py`, `tactical_brain.py`, `student_policy.py`, `agent_runner.py`, `watchdog.py`, `Backend/server/src/controllers/agentController.js`.
- Đưa **100% đề xuất** từ FSM, Distilled Student và Backend qua duy nhất `FinalActionSafetyGate.validate()` (kiểm mọi lệnh di chuyển/click chuột bất kể nhãn `state`).
- Xóa sạch lệnh xoay mù `frame_index * 1.1` / `Date.now()` và tuần tra mù `frame_index * 0.35` / `cx + 0.16W` trên luồng PoE 2.
- Sau khi mất dữ liệu hoặc chuyển cảnh (`LOADING`), đòi hỏi **`>= 2` khung hợp lệ nhất quán** trước khi cho phép di chuyển lại.
- Quá ngưỡng đợi (`max_wait_frames`) → lưu chẩn đoán cục bộ (`.png` + `.json`), chốt `GameState.PAUSE_REVIEW` (`safety_hold=True`), và **Watchdog (`watchdog.py`) tuyệt đối không tự khởi động lại** phiên có mã thoát `EXIT_INTENTIONAL_PAUSE (2)` hoặc trạng thái `paused_review` / `user_stopped` / `completed_goal`.

### P1 — Tách 4 Hệ Tọa Độ & Định Vị Tương Đối (`MinimapRelativeLocalizer`)
- Khai báo rõ 4 hệ tọa độ (`desktop`, `playfield`, `minimap_crop`, `map_grid`), tuyệt đối không dùng pixel minimap làm tọa độ chuột vùng chơi.
- Tách cụm liên thông 8 hướng (`extract_connected_clusters`): nhận diện riêng dấu nhân vật `'X'` theo hình dạng gọn + màu cam + tính liên tục; tách riêng từng cổng/waypoint. Khi không thấy dấu nhân vật đáng tin → trả `localization_status="UNKNOWN"`, `player_minimap_xy=None` (không bịa tâm ảnh).
- Đo dịch chuyển địa hình tương đối `estimate_terrain_shift_px()` trên lớp địa hình đã che chữ/dấu nhân vật/biểu tượng: bước trên `map_grid` bằng **`m − d`**, từ chối đỉnh tương quan mơ hồ (`min_peak_ratio < 1.20`) và reset gốc `(0,0)` khi nhảy bước quá lớn hoặc đổi khu.

### P2 — Khóa Mục Tiêu Theo Bằng Chứng & Xác Nhận Hoàn Thành (`TargetDisambiguator`, `ZoneProgressTracker`)
- `HudTelemetry` bổ sung đầy đủ: `zone_name`, `zone_confidence`, `quest_step`, `quest_confidence`, `map_session_id`, `player_minimap_xy`, `player_grid_xy`, `localization_status`, `map_candidates`, `selected_target_id`, `target_status`, `verified_move_xy`, `tab_overlay_open`, `checkpoints_modal_open`, `pause_menu_open`, `debug_meta`.
- Khi `>= 2` cổng không có nhãn phân biệt → trả `WAIT_TARGET` (không chọn cổng gần nhất).
- `ZoneProgressTracker`: chỉ xác nhận `"Sang khu B"` khi tên khu B xuất hiện nhất quán `>= 2` khung **sau** chuyển cảnh (`is_loading=True`); chỉ xác nhận `"Nói chuyện NPC C"` khi đúng NPC C và `quest_step` thực sự thay đổi sau hội thoại; tách rõ `actions_executed` vs `goal_confirmed` trong `agent_runner.py`.

### P3 — Lưới 3 Trạng Thái, A* Mở Rộng Vật Cản, Phép Chiếu Bảo Toàn Tỉ Lệ & Chống Lặp A–B–A–B (`OccupancyGridPlanner`)
- Lưu lưới 3 trạng thái `CELL_UNKNOWN (0)`, `CELL_FREE_VERIFIED (1)`, `CELL_BLOCKED (2)`.
- Mở rộng vùng cấm theo `player_radius_cells`, chỉ chạy A* trên ô `FREE_VERIFIED`, tự tìm ô tiếp cận an toàn ngay cạnh cổng (không xuyên tường sang phòng khác), hỗ trợ **tường chữ U** (đi vòng ngược khỏi đích trước khi vòng lên), **cầu hẹp 1 ô**, và dừng sạch khi **ngõ cụt hết biên**.
- `project_heading_to_playfield()`: chiếu bảo toàn góc theo `min(W, H)` (sai số góc `< 2°` trên cả `1280×720`, `1920×1080`, `3840×2160`), kết hợp `verify_corridor_and_endpoint_walkable()` kiểm đoạn đường + điểm cuối + vòng `±6px` jitter.
- `record_move_progress()`: chỉ đánh giá kẹt sau bước di chuyển dự kiến, phát hiện lặp **A–B–A–B**, đánh dấu cạnh nghi ngờ để tính lại A* và dừng ở `PAUSE_REVIEW` khi hết `max_replan_attempts`.

---

## 3. KẾT QUẢ KIỂM THỬ NGHIỆM THU NGOẠI TUYẾN (`P4`)
- **Windows Agent Core + P0–P4 Benchmark Suite**: **`33/33` PASS** (`21` test cốt lõi + `12` test kiểm chứng 7 ca đối chiếu, P0, P1 `m−d`, P2 hoàn thành khu/NPC, P3 A* tường chữ U / cầu hẹp / ngõ cụt / A–B–A–B, P4 cổng 4 phía & đa độ phân giải `720p/1080p/4K`).
- **macOS Agent Parity Suite**: **`10/10` PASS (`0 FAILED`)**.
- **Đối chiếu ảnh đã lưu thực tế (`0` OS inputs)**:
  - `bridge_4k_t120s` (4K minimap `Besieged Encampment`): `loc=OK`, `p_mm=(541.28, 252.40)`, `tgt=LOCKED`, `vec=(-0.707, -0.707)`, `vxy=(1599, 694)` → `hold_move` an toàn.
  - `bridge_torch` (`seg01_t361s.png`): `tgt=NO_TARGET` → `P0 SafetyGate HOLD (WAIT_TARGET)` (0 đề xuất mù).
  - `checkpoints_modal` (`seg01_t241s.png`): `cp=True` → `key_tap(Esc)` đóng bảng sạch.
