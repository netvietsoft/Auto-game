# NextAI Autoplay Agent — Enterprise Auto Clicker & AI Game Bot Platform
========================================================================================

Phiên bản: 2.1.0 | Workspace Standard: Design-Gated V2.1 | Package: `com.NextAI.autoplay.Agent`

---

## 1. TỔNG QUAN DỰ ÁN (PROJECT OVERVIEW)
**NextAI Autoplay Agent** là nền tảng tự động hóa thao tác (Auto Clicker / Gesture Automation) và AI Gaming Agent thông minh thế hệ mới, được tái dựng và nâng cấp toàn diện từ kiến trúc decompile sang chuẩn Full-Stack hiện đại:
- **Android App**: Kotlin 1.9+, Jetpack Compose, Material 3, AccessibilityService API, Bézier curve humanized gesture mechanics, On-Device YOLOv11 + OCR perception, Cloud Gemini 2.0 Flash VLM.
- **Cloud Backend API**: Chạy song song Node.js 24 + Golang Microservices trên Port 6000 (App API) và Port 6001 (Web Browser CMS).
- **Web Admin CMS Dashboard**: Giao diện Quản trị tương tác hiện đại (Light/Dark Theme, thẻ Card view, responsive mobile, Quản lý User/Device, Script Marketplace, Cloudflare R2 Media Storage, Swagger API Documentation).
- **Trí nhớ & Chuẩn vận hành**: Tuân thủ chuẩn [Development Workspace Standard V2.1](file:///e:/DECOMPILER/APP/Auto/com.truedevelopersstudio.automatictap.autoclicker/Docs/Specifications/Development_Workspace_Standard_V2.1_Design_Gated.txt) với cơ chế Design Gate và AI Mesh Memory.

---

## 2. TECH STACK CHI TIẾT
| Phân hệ | Công nghệ sử dụng | Mục đích / Vai trò |
| :--- | :--- | :--- |
| **Android Client** | Kotlin, Jetpack Compose, Room DB, Coroutines | Ứng dụng native, giao diện hiện đại, tối ưu hiệu năng |
| **Automation Engine** | Android AccessibilityService, GestureDescription | Chạm, vuốt, lặp chu kỳ, trajectory humanization |
| **Humanizer Math** | Cubic Bézier Curves, Gaussian Jitter ($\pm 5\text{px}$) | Tránh cơ chế chống auto/cheat của game |
| **AI Perception** | ML Kit Text Recognition, YOLOv11 Object Detection | Nhận diện đối tượng, nút bấm, chữ số in-game |
| **Cloud AI Agent** | Gemini 2.0 Flash Multimodal VLM Client | Phân tích chiến thuật game thời gian thực |
| **Backend API** | Node.js 24 (`node:sqlite`), Golang (Gorilla/Mux) | Quản lý User, Device, Config, Script Hub, Billing |
| **Web Admin CMS** | TypeScript, React, Vanilla CSS Tokens, Font Inter | Dashboard điều khiển, kiểm tra trạng thái hệ thống |
| **API Documentation** | OpenAPI 3.0 / Swagger UI | Tài liệu API chuẩn hóa tại `http://localhost:6001/swagger/` |
| **Media Storage** | Cloudflare R2 Object Storage | Lưu trữ audio, icon, template, script snapshot |

---

## 3. CÁCH KHỞI ĐỘNG VÀ CHẠY DỰ ÁN (SETUP & RUN)

### A. Khởi động Backend & Admin CMS
Server được trang bị cơ chế **Dual-Port Listener** an toàn:
- **Port 6000**: API dành cho Android App, Script, cURL, Postman.
- **Port 6001**: Web Admin CMS dành cho trình duyệt (Chrome, Edge, Firefox).

```powershell
# Chạy Node.js Server (Port 6000 & 6001)
cd Backend/server
node src/index.js

# Truy cập Web CMS:
http://localhost:6001/

# Truy cập Swagger Documentation:
http://localhost:6001/swagger/

# Kiểm tra Health Check:
http://localhost:6000/api/v1/health
```

### B. Mở và Build Android Studio
```powershell
# Mở thư mục Android Project:
apps/android/

# Build Debug APK:
./gradlew assembleDebug

# Chạy Unit Test:
./gradlew test
```

### C. Chạy nhanh khi kéo repo sang máy Mac (`apps/macos-agent/`)
Xem ghi chú đầy đủ tại [MACOS_NOTE.md](MACOS_NOTE.md) và [apps/macos-agent/README.md](apps/macos-agent/README.md):

```bash
cd apps/macos-agent
chmod +x install_macos.sh run_agent.sh build_macos_app.sh
./install_macos.sh

# 1. Mở nhanh System Settings để cấp quyền Accessibility & Screen Recording
./run_agent.sh --mode check-permissions --open-settings

# 2. Chạy thử Live đọc báo trên Safari / Chrome / Arc (F8 bật/tạm dừng, F9 dừng hẳn)
./run_agent.sh --mode live --profile macos_web_news_reader --fps 0.65 --ui --no-backend

# 3. Đóng gói app bấm chạy trực tiếp (.app)
./build_macos_app.sh
```

---

## 4. BẢN ĐỒ TÀI LIỆU QUAN TRỌNG (DOCUMENTATION MAP)
- 📜 **Hiến pháp AI Agent**: [AGENTS.md](file:///e:/DECOMPILER/APP/Auto/com.truedevelopersstudio.automatictap.autoclicker/AGENTS.md)
- 🧠 **Bộ nhớ dự án (Project Memory)**: [PROJECT_MEMORY.md](file:///e:/DECOMPILER/APP/Auto/com.truedevelopersstudio.automatictap.autoclicker/PROJECT_MEMORY.md)
- 📝 **Nhật ký tiến độ (Task Log)**: [TASK_LOG.md](file:///e:/DECOMPILER/APP/Auto/com.truedevelopersstudio.automatictap.autoclicker/TASK_LOG.md)
- 📋 **Trạng thái & Việc cần làm (Todos)**: [UPDATETODOS.md](file:///e:/DECOMPILER/APP/Auto/com.truedevelopersstudio.automatictap.autoclicker/UPDATETODOS.md)
- 🔑 **Yêu cầu cung cấp Keys/Secrets**: [Tasksrequiring.md](file:///e:/DECOMPILER/APP/Auto/com.truedevelopersstudio.automatictap.autoclicker/Tasksrequiring.md)
- 📐 **Quy tắc Code & Naming**: [Docs/rules.md](file:///e:/DECOMPILER/APP/Auto/com.truedevelopersstudio.automatictap.autoclicker/Docs/rules.md)
- 📂 **Cấu trúc thư mục chuẩn**: [Docs/CAU_TRUC_THU_MUC.md](file:///e:/DECOMPILER/APP/Auto/com.truedevelopersstudio.automatictap.autoclicker/Docs/CAU_TRUC_THU_MUC.md)
- 🏗️ **Kiến trúc hệ thống**: [Docs/Architecture/overview.md](file:///e:/DECOMPILER/APP/Auto/com.truedevelopersstudio.automatictap.autoclicker/Docs/Architecture/overview.md)
- 📊 **Báo cáo Dịch ngược & Phân tích**: Thư mục [Report/](file:///e:/DECOMPILER/APP/Auto/com.truedevelopersstudio.automatictap.autoclicker/Report/)
- 🎨 **Hệ thống Thiết kế (Design System)**: [Docs/Design/DESIGN_SYSTEM.md](file:///e:/DECOMPILER/APP/Auto/com.truedevelopersstudio.automatictap.autoclicker/Docs/Design/DESIGN_SYSTEM.md)
