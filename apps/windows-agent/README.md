# NextAI Windows Hybrid AI Game Agent (`apps/windows-agent/`)

**Task ID**: `TASK-046` · **Architecture**: Hybrid 2-Tier Vision + Reflex AI Agent (*"Một bộ não — Nhiều cơ thể"*)

Nâng cấp trực tiếp từ mô hình Auto-Click tọa độ cố định sang **AI Game Agent điều khiển chuột cong mượt (Cubic Bézier) & bàn phím phần cứng (Win32 DirectInput Scancodes)** theo thị giác màn hình thời gian thực — được hiệu chỉnh từ phân tích video livestream 3 giờ *Groktimus Diablo IV*.

## 1. Tính năng cốt lõi
- **Tầng 1 — Fast Reflex CV (`perception.py`, <15ms trên CPU, không cần GPU CUDA)**:
  - Đo % bình máu (HP Orb) và bình tài nguyên (Spirit/Mana Orb) theo chiều cao chất lỏng trong mặt nạ tròn.
  - Quét thanh máu đỏ quái vật & thanh máu Boss để đưa tâm chuột đuổi mục tiêu động.
  - Đọc độ sáng/bão hòa ô kỹ năng `1–4` để tự xoay chiêu khi hết hồi chiêu.
  - Đọc đường dẫn màu vàng trên Minimap để sinh vector hướng di chuyển `(vx, vy)` thay vì đi mù.
  - Phát hiện nhãn vật phẩm rơi trên mặt đất, phát hiện kẹt vật cản (anti-stuck) và nhận diện màn hình loading/Blacksmith/Inventory.
- **Tầng 2 — Tactical Brain & Vision Gateway (`tactical_brain.py` <-> `POST /api/v1/agent/decide`)**:
  - Kết nối tới Backend Port `6000` (dùng chung bảng `api_keys` Gemini/OpenAI/xAI Grok với Android App), tự động dự phòng về bộ lập kế hoạch chiến thuật ngoại tuyến khi chưa cấu hình API Key đám mây.
- **Điều khiển tự nhiên & An toàn tuyệt đối (`humanizer.py`, `win32_input.py`)**:
  - Đường di chuyển chuột **Cubic Bézier** (đồng bộ công thức từ `GestureHumanizer.kt`) + Win32 `SendInput` Hardware Scancodes.
  - **`FocusGuard`**: Chỉ gửi lệnh khi đúng cửa sổ game mục tiêu ở tiền cảnh.
  - **`HumanTakeoverMonitor`**: Phím nóng `F8` chuyển ngay `AI Controlling` ↔ `Human Control`, `F9` dừng khẩn cấp, **tự nhường quyền tức thì nếu người dùng tự di chuột**, và **tự dừng sang `Human Control` khi phát hiện CAPTCHA / xác minh người dùng** (tuyệt đối không vượt CAPTCHA/anti-cheat).
- **Bảng `Actions` Telemetry trực tiếp (`telemetry_ui.py`)**: Giao diện Cyber Neon hiển thị trạng thái điều khiển, bàn phím ảo sáng phím thật, quỹ đạo chuột cong + `(x, y)` + nút `L`/`R`.

## 2. Cách chạy nhanh

```powershell
# 1. Xem danh sách Game Profiles sẵn có
.\run_agent.ps1 -Mode list-profiles

# 2. Chạy Dry-Run kiểm thử trên chính video Diablo IV (0 input thật, xuất ảnh Actions preview)
cd "D:\Auto Game\Source\apps\windows-agent"
python -B -m nextai_agent --mode replay --profile diablo4_livestream_replay `
  --video "D:\Auto Game\File x\segments\part_009.mp4" --fps 2 --max-frames 40 `
  --report-out "replay_report.json" --preview-png-out "actions_preview.png"

# 3. Chạy Live trên game PC với bảng Actions UI (mặc định mở ở Human Control — nhấn F8 khi sẵn sàng giao quyền cho AI)
.\run_agent.ps1 -Mode live -Profile diablo4_arpg_farm -ShowUI
.\run_agent.ps1 -Mode live -Profile poe2_campaign_wasd -ShowUI      # Path of Exile 2 (WASD Kiter: Ranger/Merc/Sorc/Witch)
.\run_agent.ps1 -Mode live -Profile poe2_melee_slam -ShowUI         # Path of Exile 2 (Melee Slam: Warrior/Monk/Huntress)

# 4. Chế độ Auto-Click cổ điển (tương thích ngược, đã nâng cấp chuột mượt Bézier)
.\run_agent.ps1 -Mode autoclick -Profile classic_autoclick -ShowUI

# 5. Chế độ AI Đọc Báo Tự Động (an toàn để test chuột Bézier + cuộn trang + Alt+Left trên Edge/Chrome)
.\run_agent.ps1 -Mode live -Profile web_news_reader -Fps 0.65 -ShowUI -NoBackend

# 6. Chưng cất Tri thức: Ghi mẫu -> Huấn luyện Local Student MLP (<0.05ms) -> Chạy với Student + DAgger
python -B -m nextai_agent --mode replay --profile diablo4_livestream_replay --video "path\to\game.mp4" --record-demos "demos.jsonl"
python -B -m nextai_agent --mode train-student --profile diablo4_arpg_farm --demos "demos.jsonl" --model-out "models\diablo4_student_mlp.json"
python -B -m nextai_agent --mode live --profile diablo4_arpg_farm --student-model "models\diablo4_student_mlp.json" --ui
```

## 3. Chạy bộ kiểm thử
```powershell
python -B -m unittest discover -s "D:\Auto Game\Source\apps\windows-agent\tests" -p "test_*.py" -v
```
