# Report 14 — Đặc tả Kiến trúc NextAI Hybrid AI Game Agent cho macOS (`apps/macos-agent/`)

**Task ID**: `TASK-047` · **Branch**: `feat/ai-game-agent-hybrid` · **Kiến trúc**: *"Một bộ não — Nhiều cơ thể"* (Windows + Android + **macOS**)  
**Nền tảng đích**: macOS 13 Ventura / 14 Sonoma / 15 Sequoia (Apple Silicon M1/M2/M3/M4 & Intel x86_64)

---

## 1. Kiến trúc tổng thể (Native Quartz CoreGraphics + Shared Hybrid Brain)

```text
+-------------------------------------------------------------------------+
|                   macOS Desktop / Game / Browser Window                 |
|  (Safari / Chrome / Arc / World of Warcraft / CrossOver / GeForce NOW)  |
+------------------------------+------------------------------------------+
                               |
     (1) Native Screen Capture |  screencapture -x -R x,y,w,h (Retina 2x -> Logical 1x)
                               v
+-------------------------------------------------------------------------+
|   apps/macos-agent/nextai_macos/                                        |
|   ├── macos_permissions.py  : AXIsProcessTrusted() + Screen Recording   |
|   ├── macos_capture.py      : MacOSWindowCapture (Retina normalizer)    |
|   ├── macos_input.py        : Quartz CGEvent (Bezier + Wheel + CGKey)   |
|   │                           MacOSFocusGuard (popup <500x350 filter)   |
|   │                           MacOSHumanTakeoverMonitor (F8/F9/Mouse)   |
|   ├── macos_runner.py       : Live / Replay / AutoClick / Check-Perms   |
|   └── core_loader.py        : Shared Tier-1 CV + Brain + Actions UI     |
+------------------------------+------------------------------------------+
                               |
     (2) Tier-2 Vision Gateway |  POST /api/v1/agent/decide (Port 6000)
                               v
+-------------------------------------------------------------------------+
|   Backend/server (Shared Control Plane — Port 6000 API / Port 6001 CMS) |
|   Gemini 2.0 Flash / OpenAI / xAI Grok + Offline Tactical Fallback      |
+-------------------------------------------------------------------------+
```

## 2. Khác biệt kỹ thuật cốt lõi giữa macOS và Windows

| Thành phần | Windows (`apps/windows-agent/`) | macOS (`apps/macos-agent/`) |
| :--- | :--- | :--- |
| **Gửi sự kiện Chuột** | Win32 `SendInput` (`MOUSEEVENTF_ABSOLUTE`) | Quartz `CGEventCreateMouseEvent` + `CGEventPost(kCGHIDEventTap)` |
| **Cuộn trang mượt** | Win32 `MOUSEEVENTF_WHEEL` | Quartz `CGEventCreateScrollWheelEvent(kCGScrollEventUnitLine)` |
| **Mã phím phần cứng** | DirectInput Scancodes (`SCANCODE_MAP`) | Apple Carbon ANSI `CGKeyCode` (`MACOS_KEYCODE_MAP`) + `CGEventSetFlags` (`Cmd/Opt/Ctrl/Shift`) |
| **Quay lại trang trình duyệt** | `Alt + Left` | **`Cmd + Left`** (`kCGEventFlagMaskCommand` + `0x7B`) |
| **Quản lý hiển thị HiDPI** | `SetProcessDpiAwareness(2)` (1:1 physical px) | **Retina 2x -> Logical Point Normalization** (`CGEvent` dùng logical points; `screencapture` trả 2x pixels → chuẩn hóa về logical `(w, h)`) |
| **Bảo vệ tiêu điểm (`FocusGuard`)** | `GetForegroundWindow` + `EnumWindows` + `AttachThreadInput` | AppleScript (`System Events`) / Quartz `CGWindowListCopyWindowInfo` + lọc popup `< 500x350` |
| **Phím nóng toàn cục (`F8`/`F9`)** | `GetAsyncKeyState(VK_F8/VK_F9)` | `CGEventSourceKeyState(kCGEventSourceStateHIDSystemState, 0x64/0x65)` |
| **Quyền hệ điều hành (TCC)** | Chạy chuẩn user-mode | Bắt buộc **Privacy & Security → Accessibility** (`AXIsProcessTrusted`) + **Screen Recording** (`CGPreflightScreenCaptureAccess`) |
| **Đóng gói chạy nhanh** | `run_agent.ps1` | `install_macos.sh`, `run_agent.sh`, `build_macos_app.sh` (`NextAI AutoPlay Agent.app` + `Info.plist`) |

## 3. Nguyên tắc an toàn & Tuân thủ trên macOS
1. **Không vượt quyền TCC / SIP**: Nếu thiếu quyền *Accessibility* hoặc *Screen Recording*, ứng dụng dừng ngay ở trạng thái an toàn và hiển thị hướng dẫn mở đúng mục trong *System Settings*.
2. **Không vượt CAPTCHA / anti-cheat**: Giữ nguyên cổng `safety_guard` dừng sang `HUMAN_CONTROL` ngay lập tức khi phát hiện CAPTCHA hoặc xác minh con người.
3. **Human Takeover tức thì**: Di chuột tay lệch quá ngưỡng, bấm **`F8`** (chuyển AI ↔ Human) hoặc bấm **`F9`** (dừng khẩn cấp) sẽ lập tức nhả toàn bộ nút chuột/phím (`release_all()`).
4. **Phạm vi kiểm thử**:
   - Đã kiểm thử tự động 100% logic Apple `CGKeyCode`, luồng gọi `CGEvent` (mock Quartz backend), chuẩn hóa Retina `2x -> 1x`, `FocusGuard` popup filter, `Cmd+Left` browser navigation, và Dry-Run Replay trên frame/video Diablo IV thật ngay trên CI/Windows.
   - Thực thi live `CGEventPost` + xin quyền TCC thật cần chạy trực tiếp trên máy Mac vật lý (macOS 13–15).
