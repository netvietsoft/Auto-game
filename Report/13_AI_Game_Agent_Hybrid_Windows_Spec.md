# BÁO CÁO 13: THIẾT KẾ & KẾ HOẠCH TRIỂN KHAI AI AUTO-GAME AGENT LAI 2 TẦNG (WINDOWS + BACKEND VISION GATEWAY + ANDROID SYNC)

- **Task ID**: `TASK-046`
- **Branch**: `feat/ai-game-agent-hybrid`
- **Ngày thiết kế**: `2026-12-14`
- **Nguồn phân tích thực tế**: `D:\Auto Game\File x\VIDEO_AUTOMATION_ANALYSIS.md` (video livestream 3:00:35 *Groktimus Diablo IV* từ X)
- **Triết lý kiến trúc**: *"Một bộ não — Nhiều cơ thể"* (One Brain — Multiple Executors) mở rộng chuẩn **NextAI AutoPlay Agent v2.5.1** từ Auto-Click tọa độ cố định sang **AI Gaming Agent điều khiển chuột & bàn phím động theo thị giác thời gian thực**.

---

## 1. Mục tiêu & Phạm vi

### Mục tiêu (Goals)
1. Thay thế hoàn toàn mô hình "cắm chuột nằm im 1 tọa độ" bằng AI Agent quan sát màn hình game thời gian thực và điều khiển cả **chuột mượt (Cubic Bézier + L/R click/hold)** lẫn **bàn phím (Win32 hardware scancodes)** để di chuyển, farm quái, uống máu, xoay kỹ năng, nhặt đồ và xử lý UI trong game.
2. Vận hành mượt trên cấu hình thực tế của máy `DEV3` (**CPU + Intel UHD Graphics 630, không cần GPU NVIDIA CUDA**).
3. Hợp nhất bộ não AI thông qua **Backend Vision Gateway** (`POST /api/v1/agent/decide` trên Port `6000`) để cả **Windows Agent (`apps/windows-agent/`)** lẫn **Android App (`apps/android/`)** dùng chung hạ tầng API Key (`api_keys`).
4. Giữ nguyên tương thích ngược với chế độ **Auto-Click cổ điển** và không làm hỏng bất kỳ test nào trong 18 integration tests sẵn có của Backend.
5. Cung cấp bảng **`Actions` Telemetry UI** trực quan giống Groktimus (hiển thị trạng thái `AI Controlling` ↔ `Human Control`, bàn phím sáng phím thực tế, quỹ đạo chuột cong, nút `L`/`R`) cùng cơ chế **Kill-Switch (`F8`/`F9`) & Tự nhường quyền khi người dùng di chuột**.
6. Cho phép kiểm chứng thực tế trên chính video Diablo IV 3 giờ đã tải (`Dry-Run Video Replay Mode`) trước khi cắm vào game thật.

### Giới hạn & Tuân thủ (Non-Goals & Safety Guardrails)
- **KHÔNG** đọc/ghi bộ nhớ tiến trình game (no memory reading/injection/hooking).
- **KHÔNG** vượt cơ chế anti-cheat hay giải/vượt CAPTCHA: khi phát hiện CAPTCHA / xác minh người dùng, Agent **bắt buộc chuyển ngay về `HUMAN_CONTROL`** và cảnh báo người vận hành.
- **KHÔNG** sửa file đang bị khóa trong `.ai/locks.json` (`Docs/**`, `.ai/**`).
- **KHÔNG** hardcode API Key hoặc secrets trong mã nguồn hay commit.

---

## 2. Kiến trúc hệ thống Lai 2 Tầng (Hybrid 2-Tier Architecture)

```mermaid
flowchart LR
    subgraph CAPTURE ["1. Frame Source & Guard"]
        LiveWin["Live Game Window (FocusGuard)"]
        Replay["MP4 / Frame Burst Replay (Dry-Run)"]
    end

    subgraph TIER1 ["2. Tier 1: Fast Reflex CV (15-30 Hz, CPU <15ms)"]
        HUD["HUD Telemetry: HP Orb, Resource Orb, Skill Slots 1-4"]
        Targets["Playfield CV: Enemy Healthbars, Boss Bar, Loot Labels"]
        Nav["Minimap Path Vector & Anti-Stuck Motion Delta"]
        ReflexFSM["Reflex Policy FSM (Potion Q, Evade Space, L/R Combat, Loot)"]
    end

    subgraph TIER2 ["3. Tier 2: Tactical Brain (0.5-1 Hz / Event-Driven)"]
        BackendAPI["Backend POST /api/v1/agent/decide (:6000)"]
        CloudVLM["Real VLM API (Gemini / OpenAI / xAI Grok) via api_keys"]
        Fallback["Deterministic Tactical Planner (Offline-First)"]
    end

    subgraph ACTUATE ["4. Humanized Actuation & Telemetry"]
        Bezier["Cubic Bézier Mouse Path + Biological Delay"]
        Win32["Win32 SendInput (Hardware Scancodes + L/R Hold) / Dry-Run"]
        Takeover["Human Takeover Guard (F8/F9 + Mouse Override + CAPTCHA Hold)"]
        ActionsUI["Actions Telemetry UI (Cyber Neon Keyboard + Mouse Trail)"]
    end

    LiveWin --> HUD
    Replay --> HUD
    LiveWin --> Targets
    Replay --> Targets
    LiveWin --> Nav
    Replay --> Nav
    HUD --> ReflexFSM
    Targets --> ReflexFSM
    Nav --> ReflexFSM
    ReflexFSM -->|Urgent Combat/Heal| Bezier
    ReflexFSM -->|State Change / Stuck / Town UI| BackendAPI
    BackendAPI --> CloudVLM
    BackendAPI --> Fallback
    BackendAPI --> Bezier
    Takeover --> Win32
    Bezier --> Win32
    Win32 --> ActionsUI
```

---

## 3. Ánh xạ trực tiếp từ Video Groktimus Diablo IV sang Module Code

| Quan sát từ Video Groktimus (3:00:35) | Module triển khai trong `apps/windows-agent/nextai_agent/` |
|---|---|
| Bình máu góc dưới-trái tụt -> tự nhấn `Q` (`#47 01:34:00`) | `perception.py` (`measure_orb_fill`) -> `tactical_brain.py` (`use_potion` ưu tiên cao nhất) |
| Quái có thanh máu đỏ -> chuột lượn cong tới địch, giữ `R` khi đủ Spirit, đổi sang `L` khi cạn Spirit (`t05400s f_001..f_011`) | `perception.py` (`detect_enemy_healthbars`) + `humanizer.py` (`cubic_bezier_path`) + `tactical_brain.py` (generator/spender rotation) |
| Kỹ năng `1–4` hết hồi chiêu -> nhấn kích hoạt (`#88 02:56:00`) | `perception.py` (`detect_ready_skills`) -> `tactical_brain.py` (cooldown-aware skill cast) |
| Đường vàng trên minimap góc trên-phải -> giữ `L` di chuyển theo vector (`#01`, `#05`, `#52`) | `perception.py` (`compute_minimap_heading`) -> `tactical_brain.py` (directional movement click/hold) |
| Nhãn vật phẩm / đối tượng tương tác trên mặt đất (`Crude Ruby`, `Aberrant Cinder`, `Damned Soul`) | `perception.py` (`detect_loot_labels`) -> `tactical_brain.py` (safe loot click) |
| Giao diện Blacksmith / Inventory (`#15`, `#26`, `#48`, `#82`) | `perception.py` (modal panel detector) + `Backend /api/v1/agent/decide` (tactical UI handling) |
| Bảng `Actions` bên phải (`Groktimus controlling` ↔ `Human control`, bàn phím ảo, quỹ đạo chuột + `L`/`R`) | `telemetry_ui.py` (Cyber Neon `tkinter` panel) + `win32_input.py` (`HumanTakeoverMonitor`) |

---

## 4. Hợp đồng API mới trên Backend (`Backend/server`)

1. **`POST /api/v1/agent/decide`**:
   - Input: `{ game_profile, frame_base64?, screen_width, screen_height, hud_state, recent_actions?, goal?, provider?, key_id?, mode? }`
   - Output: `{ success: true, data: { decision_source, provider, model, state, action, x, y, key, button, hold_ms, reason, confidence, safety_hold, latency_ms }, timestamp }`
   - Hard Guard: nếu `hud_state.captcha_detected === true` luôn trả `action: "pause_human"`, `safety_hold: true`.
2. **`GET /api/v1/agent/profiles`**: Danh sách Game Profile chuẩn (`diablo4_arpg_farm`, `generic_arpg_pc`, `classic_autoclick`).
3. **`POST /api/v1/agent/telemetry` & `GET /api/v1/agent/telemetry`**: Đồng bộ telemetry thời gian thực từ các Agent (Windows/Android) về Control Plane.

---

## 5. Kế hoạch triển khai & Nghiệm thu

1. **Backend Vision Gateway (`Backend/server`)**: Cài dependencies với `bun install`, thêm `agentController.js`, gắn route `api.js`, tăng JSON body limit (`10mb`), cập nhật `swagger.json`, mở rộng `tests/backend/api.test.js` -> xác minh `23/23 PASS`.
2. **Windows Hybrid AI Game Agent (`apps/windows-agent/`)**: Xây đủ 9 module song ngữ EN+VI (`models.py`, `profiles.py`, `humanizer.py`, `win32_input.py`, `capture.py`, `perception.py`, `tactical_brain.py`, `telemetry_ui.py`, `agent_runner.py`, `__main__.py`), 3 Game Profiles JSON, `run_agent.ps1` và `README.md`.
3. **Android VLM Client Sync (`apps/android/`)**: Nâng cấp `GeminiVlmClient.kt` gửi thật `POST /api/v1/agent/decide` thay cho stub `GET /billing/quota`.
4. **Kiểm thử toàn diện**:
   - Unit & Real-Frame CV Test Suite (`apps/windows-agent/tests/test_agent_suite.py`) kiểm chứng trực tiếp trên các khung hình thật từ video Diablo IV (`frame_001.jpg`, `frame_015.jpg`, `bursts/t05400s/*.jpg`).
   - Backend Integration Test Suite (`tests/backend/api.test.js`) chạy trực tiếp trên server thật (cổng `6000` & `6001`).
   - End-to-End Dry-Run Video Replay kết nối Backend thật trên các đoạn video `part_000.mp4` & `part_009.mp4` + xuất ảnh kiểm chứng bảng `Actions` Telemetry.
5. **Cập nhật bộ nhớ dự án & commit sạch trên nhánh feature `feat/ai-game-agent-hybrid`** (không chạm file bị khóa `.ai/**`, `Docs/**`, không commit lên `main`).
