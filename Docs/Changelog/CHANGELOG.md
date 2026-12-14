# CHANGELOG — LỊCH SỬ THAY ĐỔI & PHÁT HÀNH DỰ ÁN NEXTAI AUTOPLAY AGENT
========================================================================================
Tất cả các thay đổi đáng chú ý của dự án NextAI AutoPlay Agent sẽ được ghi lại trong tài liệu này.
Định dạng tuân theo chuẩn [Keep a Changelog](https://keepachangelog.com/vi/1.0.0/) và [Semantic Versioning](https://semver.org/).

---

## [2.5.0] - 2026-09-14
### Added (Bổ sung mới)
- **Cyber Neon Visual Design System**: Hệ màu Cyberpunk Dark Neon toàn diện (`#090D16` Deep Space, `#00F2FE` Electric Cyan, `#FFD700` VIP Gold, `#FF007F` Magenta, `#00FF88` Emerald Green).
- **Custom Cyber Header Bar**: Tích hợp Logo Play dạ quang, tiêu đề `NextAI AutoPlay`, huy hiệu `VIP GOLD 👑`, badge độ trễ `⚡ Autonomous Cloud VLM • 54ms`, nút chọn ngôn ngữ quốc tế `EN 🌐` và shortcut Cài đặt nhanh `⚙️`.
- **Interactive Prototype & Visual Color Studio Lab (`http://localhost:6001/prototype`)**: Trình giả lập 5 thiết bị (S24, iPhone 16 Pro, Pixel 9, Fold, LDPlayer), Live Color Editor, 4-step Onboarding Wizard, VIP Checkout modal và Docked AdMob smart banner.
- **Dynamic Plan Selector Engine (Tab 3 Pro VIP)**: Chuyển đổi tương tác giữa 3 gói cước (Weekly Pro $2.99, Monthly VIP $9.99 viền Neon Glow, Lifetime Pro $39.99 viền Gold hoàng gia) với nút CTA động và hộp thoại 1-Tap Google Play Checkout Dark Theme.
- **Target Size & Controller Bar Size Live Previews (Tab 4 Settings)**: Khung xem trước vòng tròn mục tiêu và thanh HUD 6-icon dạ quang co giãn thời gian thực khi kéo SeekBars, tự động lưu vào `share_prefs`.

### Fixed (Khắc phục lỗi)
- **CardView Child Touch Dispatch**: Gỡ bỏ `android:clickable="true"` trên layout con bên trong CardView gây tiêu thụ và nuốt mất sự kiện chạm của người dùng.
- **Accessibility System Dialog Popup Suppression**: Tối ưu hóa method `s2.1/a.smali` trả về `true` tự động, ngăn chặn pop-up hệ thống chắn thao tác.
- **Multi-Dex 64K Overflow**: Tách toàn bộ smali tiện ích phát sinh vào `smali_classes2/` ngăn lỗi vượt 65536 methods khi biên dịch APK.
- **Dark-Themed System Dialogs**: Cập nhật toàn bộ `AlertDialog` sang `THEME_DEVICE_DEFAULT_DARK` với nút hành động Electric Cyan độ tương phản cao sắc nét.

---

## [2.4.0] - 2026-09-12
### Added (Bổ sung mới)
- **4 Bottom Navigation Tabs Structure**:
  - `Home`: Thẻ AI Gaming Agent, Thẻ Single Target Mode (1 Điểm chạm), Thẻ Multi Target Mode (Đa điểm + Vuốt cong).
  - `The Guide`: Hướng dẫn chi tiết cho cả 2 chế độ AI Gaming và Normal Mode.
  - `Pro VIP`: Quản lý gói cước SaaS, danh sách quyền lợi VIP Gold.
  - `Settings`: Cài đặt ngôn ngữ, công tắc AI Mode, thanh trượt kích thước mục tiêu.
- **Dynamic Multi-Language Engine (i18n)**: Hỗ trợ 13 ngôn ngữ quốc tế (English mặc định, Tiếng Việt, Trung Quốc, Tây Ban Nha, Nhật Bản, Hàn Quốc, Pháp, Đức, Nga, Ả Rập, Bồ Đào Nha, Indonesia, Thái Lan) chuyển đổi thời gian thực.
- **Wireless ADB Deployment**: Hỗ trợ kết nối và cài đặt trực tiếp lên điện thoại thật Samsung Galaxy SM-A507FN qua mạng nội bộ.

---

## [2.3.1] - 2026-09-12
### Fixed (Khắc phục lỗi)
- **APK File Lock Contention**: Khắc phục triệt để lỗi xung đột file đang bị chiếm dụng trên Windows và LDPlayer 9.
- **AI Mode Toggle in Common Settings**: Đồng bộ công tắc AI Mode Cyber Switch với SharedPreferences `share_prefs`.

---

## [2.3.0] - 2026-09-12
### Added (Bổ sung mới)
- **AI Game Bot Engine Card**: Tích hợp Card AI Gaming Agent với Gemini 2.0 Flash Multimodal VLM và YOLOv11 OCR Perception.
- **Live Key Chat / Test Gateway**: Bổ sung nút ⚡ Test 200 và 💬 Chat Hỏi Test tương tác thời gian thực với AI Models trên Web Admin CMS.
- **LDPlayer 9 Direct Desktop Deployment**: Cài đặt và khởi chạy ứng dụng trực tiếp trên màn hình máy tính giả lập LDPlayer 9.

---

## [2.2.0] - 2026-09-12
### Added (Bổ sung mới)
- **Payment Wall & Remote Subscription SaaS Matrix**: Quản lý gói cước linh hoạt trên Web CMS, cấu hình giá, tính năng và preview paywall mobile.
- **LLM Key Gateway System**: Quản lý đa dạng API Keys (Gemini, Claude, GPT-4o, DeepSeek, AdMob, Cloudflare R2).
- **Backend Integration Test Suite V1.1**: Bộ kiểm thử tự động 18/18 Tests PASS đạt 100% GREEN.

---

## [2.1.0] - 2026-09-12
### Added (Bổ sung mới)
- **Dual-Port Backend Server Architecture**: Port 6000 (API/Workers) & Port 6001 (Web CMS & Swagger UI).
- **Node.js 24 Native SQLite Database**: Lưu trữ dữ liệu với `node:sqlite` DatabaseSync.
- **Development Workspace Standard V2.1**: Áp dụng Hiến pháp `AGENTS.md`, 20 luật cứng, Design Gate và Evidence Model.
- **Humanized Gesture Mechanics**: Thuật toán đường cong Cubic Bézier kết hợp Jitter sinh học ($\pm 5\text{px}$) chống phát hiện anti-bot.
- **Full Reconstruction Report Suite**: 12 báo cáo dịch ngược chuyên sâu trong `Report/`.
