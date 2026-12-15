# Report 15 — Đặc tả Hệ thống Chưng cất Tri thức 3 Tầng & Hành vi Tự nhiên (`TASK-048`)

**Task ID**: `TASK-048` · **Branch**: `feat/ai-game-agent-hybrid` · **Phạm vi**: `apps/windows-agent/`, `apps/macos-agent/`, `Backend/server/`  
**Mục tiêu**: Nâng cấp AI Game Agent từ phản xạ cố định sang vòng đời **Tự ghi nhận → Chưng cất có kiểm định → Huấn luyện Student cục bộ `< 1ms` → Học tăng cường DAgger cùng Teacher VLM**, kết hợp hành vi chuột/phím sinh học tự nhiên tuân thủ tuyệt đối an toàn.

---

## 1. Kiến trúc Chưng cất 3 Tầng (3-Tier Knowledge Distillation Pipeline)

```text
+-----------------------------------------------------------------------------+
|  Nguồn Dữ Liệu Thầy (Teachers):                                             |
|  (a) Người chơi thật (HUMAN_CONTROL)  (b) Video MP4 Replay  (c) Cloud VLM   |
+-------------------------------------+---------------------------------------+
                                      |
             [1] DemonstrationRecorder (recorder.py -> JSONL)
                 Ghi (16-D HUD Feature Vector, Action Class, Outcome Reward)
                                      |
          +---------------------------+---------------------------+
          v                                                       v
+----------------------------------+     +------------------------------------+
| [2] Stage Playbook Distiller     |     | [3] Local Student Policy (MLP)     |
|     (knowledge_distiller.py)     |     |     (student_policy.py)            |
| - Candidate -> Safety Critic     |     | - 16-D HUD -> 32 ReLU -> 9 Actions |
| - Chặn quy tắc vi phạm CAPTCHA   |     | - Train/Val holdout split (<1s CPU)|
| - Top-K context cho Tier-2 VLM   |     | - Suy luận local < 0.5ms trên CPU  |
+----------------+-----------------+     +-----------------+------------------+
                 |                                         |
                 +--------------------+--------------------+
                                      v
+-----------------------------------------------------------------------------+
|  HybridTacticalBrain — Cơ chế định tuyến DAgger-Style (tactical_brain.py)   |
|  Ưu tiên 0: CAPTCHA / Human Verification -> Dừng cứng `pause_human`         |
|  Ưu tiên 1: Sinh tồn khẩn (HP thấp -> Q / Space) — không phụ thuộc mạng     |
|  Ưu tiên 2: Distilled Student cục bộ (< 1ms) khi độ tự tin >= 0.78          |
|  Ưu tiên 3: Độ tự tin thấp / Modal phức tạp -> Hỏi Teacher VLM (Backend)    |
|             kèm Top-K Stage Playbook & Errors-To-Avoid, ghi mẫu mới học tiếp|
+-----------------------------------------------------------------------------+
```

## 2. Thiết kế Vector Đặc trưng & Lớp Hành động cho Student Policy
- **Đầu vào 16 chiều chuẩn hóa (`extract_state_features(HudTelemetry)`)**:
  `[hp_norm, resource_norm, has_enemy, enemy_count_norm, primary_enemy_dx, primary_enemy_dy, has_loot, loot_dx, loot_dy, ready_skills_norm, minimap_vx, minimap_vy, is_stuck, is_loading, is_modal_open, motion_delta_norm]`
- **9 lớp hành động chiến thuật (`STUDENT_ACTION_CLASSES`)**:
  `wait`, `combat_spender_r`, `combat_generator_l`, `combat_skill`, `loot_pickup`, `nav_minimap`, `nav_patrol`, `anti_stuck`, `modal_recover`.
- **An toàn tuyệt đối**: Sinh tồn khẩn cấp (`hp_evade`, `hp_potion`) và khóa cứng `CAPTCHA_HOLD` luôn chạy **trước** Student để mô hình học máy không bao giờ ghi đè luật an toàn.

## 3. Động cơ Hành vi Tự nhiên (Believable AI Motion & Session Pacing)
- **Độ trễ sinh học Log-Normal (`MouseHumanizer.humanize_delay_ms`, `humanize_reaction_ms`)**: Mô phỏng phân phối lệch phải giống phản xạ thần kinh thật (`180–340ms` khi gặp sự kiện mới) thay vì khoảng đều cứng nhắc.
- **Micro-Overshoot & Settle có kiểm soát (`cubic_bezier_path(..., allow_overshoot=True)`)**: Trên quỹ đạo dài `> 140px`, xác suất nhỏ (`~18%`) lướt nhẹ qua đích `3–7px` rồi chỉnh mượt về tâm mục tiêu như cổ tay người thật.
- **Nhịp độ phiên chơi (`SessionPacingMonitor`)**: Tự chèn khoảng nghỉ ngắn tự nhiên giữa các ải/bài viết và phát tín hiệu khuyến nghị nghỉ giải lao khi vượt thời lượng phiên cấu hình.
- **Ranh giới tuân thủ**: Chỉ phục vụ chuyển động tự nhiên cho game offline/sandbox, nghiên cứu AI và kiểm thử tự động; **tuyệt đối không** vượt anti-cheat, không che giấu tiến trình, không giải CAPTCHA.

## 4. Đồng bộ Backend API (`Backend/server/`)
- `GET /api/v1/agent/playbooks`: Trả về danh sách sổ tay tri thức đã kiểm định cho từng hồ sơ game/ứng dụng.
- `GET /api/v1/agent/playbooks/:profileId`: Trả về chi tiết `verified_rules`, `errors_to_avoid`, `stage_tactics`, và `candidates`.
- `POST /api/v1/agent/playbooks/:profileId/lessons`: Tiếp nhận bài học chưng cất mới, chạy **Safety Critic Gate** (từ chối mọi nội dung liên quan vượt CAPTCHA/anti-cheat), lưu vào hàng đợi `candidates` hoặc thăng hạng `verified` khi có bằng chứng (`evidence_frames >= 3` & `verified: true`).
- `POST /api/v1/agent/decide`: Tự động đính kèm tóm tắt Top-K `verified_rules` và `errors_to_avoid` của hồ sơ tương ứng vào ngữ cảnh gọi Cloud VLM.
