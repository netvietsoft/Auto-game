# BÁO CÁO 21: ĐỘNG CƠ PHẢN XẠ THỜI GIAN THỰC <4MS PHÁT HIỆN HƯỚNG LỰC ĐÁNH TỚI & QUÁI NHỎ SÁT MẶT ĐẤT (TASK-054)
=================================================================================================================
- **Task ID**: `TASK-054`
- **Ngày thực hiện**: `2026-12-15`
- **Bối cảnh thực chiến (`OBSERVED`)**: Trong phiên chạy 5 phút `poe2_5min_fixed_v3` (`166` chu kỳ, `0` đánh nhầm đuốc lửa), khi gặp các **quái nhỏ nằm sát mặt đất** (không hiện thanh máu trên đầu trước khi trúng đòn), nhân vật bị đánh mất máu liên tục và tử vong trong ~25–30s vì vòng quét chuột hover cũ phản ứng quá chậm (`~2.5s/chu kỳ`) và không bắt được hướng lực đánh tới.

---

## 1. KIẾN TRÚC PHẢN XẠ SIÊU NHANH (`< 4ms` CPU — `perception.py` + `tactical_brain.py`)

### A. Cảm biến 8 Hướng Lực Đánh Tới & Hiệu Ứng Đòn Đánh (`detect_incoming_threat_direction`)
- Giữ bộ đệm khung hình thu gọn `320×180` (`_prev_combat_small`) để tính độ biến thiên từng pixel `diff = |curr - prev|` trong **`< 4ms` trên CPU**.
- Cộng trọng số cho **hiệu ứng chiến đấu thời gian thực** (`hit_fx`): tia máu đỏ (`r > 155, r - max(g,b) > 65`), tia lửa va chạm / đạn phép sáng (`r > 210, g > 185, b > 140`).
- Chia vành đai chiến đấu sát chân nhân vật (`r = 4%..24%` màn hình quanh `(cx, cy)`, loại trừ thanh máu trên đầu nhân vật) thành **8 cung hướng (`45°/cung`: Đông, Đông-Nam, Nam, Tây-Nam, Tây, Tây-Bắc, Bắc, Đông-Bắc)**.
- Chọn ngay cung có năng lượng biến thiên + hiệu ứng cao nhất → trả về tọa độ khóa mục tiêu tầm gần `(aim_x, aim_y, energy)` ngay trên quái nhỏ sát mặt đất!

### B. Chuỗi Phản Công AoE & Né Ngược Chiều Trong `< 50ms` (`tactical_brain.py` + `poe2_pro_player_worker.py`)
1. **Ngay khi `hp_delta <= -1.2%`** (dù `enemies == []`):
   - **Bỏ qua hoàn toàn vòng quét chuột chậm** (`step_sleep_s = 0.0`, giảm độ trễ vòng lặp từ `2.5s` xuống `< 0.15s`!).
   - **Uống ngay Life Flask (`1`)** nếu `HP <= 74%` và chai còn nước (`>= 12%`).
   - **Tung ngay kỹ năng AoE (`Rolling Slam Q` hoặc chiêu đang sẵn sàng)** thẳng vào hướng lực đánh tới `(ax, ay)` — đòn diện rộng nghiền nát quái nhỏ sát mặt đất mà không cần trỏ chuột trúng từng pixel!
   - Quét liền **3 nhát Mace Strike tầm sát chân** (chính diện, `+35°`, `-35°`) với `hold_ms = 65ms`.
2. **Khi bị đánh liên tục (`damage_streak >= 2` & `HP <= 56%`)**:
   - **Lăn né (`Space`) NGƯỢC CHIỀU HƯỚNG LỰC ĐÁNH TỚI (`-dx, -dy`)** để thoát khỏi bầy quái vây trong `< 50ms`, thay vì đứng chịu đòn đến chết trong 30 giây.
3. **Chặn mở lặp bảng `CHECKPOINTS` & Hiệu chỉnh La bàn `Besieged Encampment`**:
   - Khi bảng `CHECKPOINTS` vừa đóng, tự khóa click trụ xanh trong `60s`; đồng thời hạ ngưỡng màu cam của `_detect_minimap_objective_vector` (`r > 145, g > 82`) để khóa chính xác biểu tượng cổng **`Besieged Encampment`** từ xa.

---

## 2. XÁC THỰC KIỂM THỬ (`19/19` WINDOWS AGENT + MACOS PASS)
- Bổ sung `test_19_poe2_incoming_threat_8sector_and_hyper_reflex_aoe` kiểm chứng cảm biến 8 hướng bắt chính xác hướng Tây-Nam (`SW`) khi HP sụt giảm và `HybridTacticalBrain` lập tức xả **`Rolling Slam (Q)`** vào đúng tọa độ `(ax, ay)` dù `enemies == []`.
