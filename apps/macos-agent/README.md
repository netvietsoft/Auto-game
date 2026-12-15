# NextAI macOS Hybrid AI Game & Desktop Agent (`apps/macos-agent/`)

**Task ID**: `TASK-047` · **Nền tảng**: macOS 13 Ventura / 14 Sonoma / 15 Sequoia (**Apple Silicon M1–M4 & Intel x86_64**)  
**Kiến trúc**: *"Một bộ não — Nhiều cơ thể"* — dùng **Quartz CoreGraphics (`CGEvent`)** thuần (không cần biên dịch C / PyObjC), chuẩn hóa tự động màn hình **Retina 2x**, dùng chung động cơ Thị giác Tầng 1, Bộ não Chiến thuật Lai 2 Tầng, Bảng `Actions` Cyber Neon và Backend Vision Gateway (`POST /api/v1/agent/decide`).

## 1. Tính năng native dành riêng cho macOS
- **Quartz `CGEvent` Input Driver (`nextai_macos/macos_input.py`)**:
  - Di chuột cong mượt **Cubic Bézier** (`CGEventCreateMouseEvent` + `CGEventPost(kCGHIDEventTap)`).
  - Cuộn con lăn mượt nhiều bước (`CGEventCreateScrollWheelEvent`).
  - Mã phím phần cứng chuẩn Apple Carbon ANSI (`MACOS_KEYCODE_MAP`) + cờ tổ hợp chuẩn macOS (`CGEventSetFlags`: **`Cmd + Left`** quay lại trên Safari/Chrome/Arc, `Option`, `Control`, `Shift`).
- **Chuẩn hóa màn hình Retina 2x (`nextai_macos/macos_capture.py`)**:
  - Dùng `/usr/sbin/screencapture -x -R` chụp im lặng đúng cửa sổ mục tiêu, tự động quy đổi ảnh Retina (`2880×1800`) về đúng hệ tọa độ logical points (`1440×900`) để click chuẩn xác 1:1.
- **Bảo vệ quyền & An toàn tuyệt đối (`macos_permissions.py`, `MacOSFocusGuard`, `MacOSHumanTakeoverMonitor`)**:
  - Tự kiểm tra quyền **Accessibility (`AXIsProcessTrusted`)** & **Screen Recording (`CGPreflightScreenCaptureAccess`)** và mở đúng trang cài đặt System Settings khi thiếu.
  - Tự bỏ qua hộp thoại popup thông báo nhỏ `< 500×350`; tự khóa đúng cặp ứng dụng + tiêu đề khi đọc báo.
  - Phím nóng toàn cục **`F8`** (bật/tạm dừng AI), **`F9`** (dừng khẩn cấp), **di chuột bằng tay** lập tức nhường quyền về `HUMAN_CONTROL`, và **dừng ngay khi gặp CAPTCHA**.

## 2. Cài đặt & Chạy nhanh trên máy Mac

```bash
cd apps/macos-agent
chmod +x install_macos.sh run_agent.sh build_macos_app.sh

# 1. Cài đặt môi trường Python (.venv + Pillow + NumPy) & kiểm tra quyền macOS
./install_macos.sh

# 2. Mở nhanh cài đặt quyền Accessibility & Screen Recording trên macOS (nếu thiếu)
./run_agent.sh --mode check-permissions --open-settings

# 3. Xem danh sách hồ sơ macOS
./run_agent.sh --mode list-profiles

# 4. Chạy thử Live đọc báo trên Safari / Chrome / Arc (mở VnExpress/Tuổi Trẻ, bấm F8 để bật/tắt AI)
./run_agent.sh --mode live --profile macos_web_news_reader --fps 0.65 --ui --no-backend

# 5. Chạy Live tự động farm game ARPG (WoW / Path of Exile / CrossOver / Whisky / GeForce NOW)
./run_agent.sh --mode live --profile macos_arpg_farm --ui

# 6. Chạy Dry-Run kiểm thử trên video MP4 (0 thao tác thật)
./run_agent.sh --mode replay --profile macos_diablo4_replay --video "/path/to/gameplay.mp4" --fps 2 --max-frames 40

# 7. Đóng gói file bấm chạy trực tiếp `dist/NextAI AutoPlay Agent.app`
./build_macos_app.sh
```

> **Lưu ý trên MacBook**: Nếu thanh phím trên cùng bật chế độ Media Keys mặc định, bấm **`Fn + F8`** / **`Fn + F9`** hoặc bật *Use F1, F2, etc. keys as standard function keys* trong *System Settings → Keyboard*.

## 3. Chạy bộ kiểm thử tự động (chạy được trên cả macOS & CI/Windows)
```bash
python3 -B -m unittest discover -s apps/macos-agent/tests -p "test_*.py" -v
```
