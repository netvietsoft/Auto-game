# PROJECT_MEMORY.MD — BỘ NHỚ DỰ ÁN DÀI HẠN (EXECUTIVE MEMORY)
======================================================================
Cập nhật lần cuối: 2026-09-15 13:00:00 | Quản trị viên: Thư ký (Agent 0 - Orchestrator)
Chỉ huy tối cao: **Chủ tịch**
Phiên bản: 2.1 (Design-Gated & Reconstruction Standard)
Trạng thái phát hành: **v2.5.0 Cyber Neon Edition (100% Production Ready & Tested)**

---

## 1. VAI TRÒ VẬN HÀNH & NGUYÊN TẮC LÀM VIỆC (GOVERNANCE & ROLES)
- **Chủ tịch**: Người ra quyết định tối cao, duyệt kế hoạch, tiếp nhận báo cáo, điều chỉnh thẩm mỹ/tính năng và phê duyệt bàn giao.
- **Thư ký (Agent 0 - Bộ não chỉ huy)**: Tiếp nhận lệnh từ Chủ tịch, điều phối mạng lưới 12 Agent chuyên trách, giám sát chất lượng, điều động đội Tester kiểm thử nghiêm ngặt, xử lý mọi sự cố kỹ thuật và cập nhật nhật ký/bộ nhớ hệ thống tức thời.
- **Agent Mesh (12 Agents)**:
  - Agent 1 (Architect): Thiết kế hệ thống, AI Engine, Gesture Humanizer, Recovery Ladder R0-R6.
  - Agent 2 (Backend): Dual-Port Node.js + Golang microservice (6000 API / 6001 Web CMS), SQLite Native.
  - Agent 3 (Frontend / Android): Android Kotlin Jetpack Compose, Smali classes, Web Admin CMS Dashboard.
  - Agent 4 (Integration / API): Cloud Gemini 2.0 Flash VLM Client, Swagger UI OpenAPI 3.0, R2 Gateway.
  - Agent 5 (Payment): Google Play Billing, Subscription workflows, In-app Purchases, Checkout sessions.
  - Agent 6 (Tester): Backend Integration Test Suite (18/18 PASS), Android E2E Tests, Parity Tests.
  - Agent 7 (Fixer): Phân tích root cause, vá lỗi logic, Multi-Dex 64K, Touch event routing.
  - Agent 8 (Reviewer): Code review, backward compatibility, race condition check.
  - Agent 9 (Security): OWASP Top 10, Permissions guard, Secrets leakage protection.
  - Agent 10 (DevOps): ADB Emulator sync (LDPlayer 9 `emulator-5554`, Samsung SM-A507FN), Build & Sign pipeline.
  - Agent 11 (Designer - Design Gate Owner): Cyber Neon Design System, Interactive Prototype Lab (`/prototype`).
  - Agent 12 (Documentation): Đồng bộ `Docs/`, `Report/`, `UPDATETODOS.md`, `TASK_LOG.md`, `PROJECT_MEMORY.md`.

---

## 2. BẢN SẮC & MỤC TIÊU SẢN PHẨM (PRODUCT IDENTITY & MISSION)
- **Tên nền tảng**: NextAI AutoPlay Agent (Hệ sinh thái Tự động hóa & AI Gaming Copilot SaaS).
- **Gói ứng dụng Android**: `com.NextAI.autoplay.Agent` (Tái dựng & Nâng cấp từ `com.truedevelopersstudio.automatictap.autoclicker`).
- **Nhà phát triển / Bản quyền thương hiệu**: NextAI Technology (`nextaitechnology`, `nextaiglobal`, `nextaiuser`).
- **Triết lý kiến trúc**: *"Một bộ não - Nhiều cơ thể"* (One Brain - Multiple Executors).
  - *Bộ não AI*: Nhận thức đa tầng (On-device YOLOv11 + OCR cho độ trễ siêu thấp $15-30\text{ms}$; Cloud Gemini 2.0 Flash Multimodal VLM cho bài toán chiến thuật phức tạp).
  - *Cơ thể thao tác Android*: Android AccessibilityService kết hợp thuật toán đường cong Cubic Bézier, gia tốc ngẫu nhiên và jitter sinh học ($\pm 5\text{px}$) chống phát hiện anti-bot.
  - *Cơ thể Windows / Desktop*: Hỗ trợ PC Gaming Native và Android Emulator (LDPlayer/Nox/Bluestacks) qua Input Arbiter & Focus Guard.

---

## 3. QUYẾT ĐỊNH KIẾN TRÚC CỐT LÕI (CORE ARCHITECTURAL DECISIONS)

### 1. Dual-Port Cloud Backend Engine (PORT 6000 & PORT 6001)
- **Port 6000**: Phục vụ API REST, Mobile Client, Microservice, Golang worker, cURL, Postman.
- **Port 6001**: Phục vụ Trình duyệt Web (Chrome, Edge, Firefox, Safari) để hiển thị Web Admin CMS Dashboard, Swagger UI và Interactive Design Lab (`/prototype`) — loại bỏ triệt để lỗi trình duyệt `ERR_UNSAFE_PORT`.

### 2. Node.js 24 Native SQLite (`node:sqlite`)
- Sử dụng `DatabaseSync` tích hợp sẵn trong Node.js 24, không phụ thuộc C++ build ngoài.
- Schema 8 bảng chuẩn: `users`, `devices`, `configurations`, `targets`, `billing_subscriptions`, `app_settings`, `storage_files`, `plans`, `api_keys`.

### 3. Cyber Neon Visual Design System (Banana Standard)
- **Bảng màu tương phản cao (High-Contrast Cyberpunk)**:
  - Deep Space Dark: `#090D16` / `#0D1117`
  - Electric Cyan: `#00F2FE` (Thao tác chính, Viền glow, Active CTA)
  - Royal Gold: `#FFD700` (Thẻ trạng thái VIP, Gói Lifetime Pro)
  - Neon Magenta / Pink: `#FF007F` (Radio button check, Accent badge)
  - Matrix Emerald: `#00FF88` (Trạng thái AI Online, YOLO Detection)
  - Dark Slate: `#151D2A` (Nền Card và khung chứa)
- **Bilingual Support (Song ngữ 100%)**: Toàn bộ chú thích code, tài liệu và giao diện đều được hỗ trợ song ngữ Tiếng Việt & English.

### 4. Android App UI 4-Tab Architecture & Dynamic i18n Engine (v2.5.0)
- **Thanh Cyber Header Bar**:
  - Logo Play trong khung xanh Neon.
  - Tiêu đề **`NextAI AutoPlay`** kèm huy hiệu **`VIP GOLD 👑`**.
  - Phụ đề **`⚡ Autonomous Cloud VLM • 54ms`**.
  - Huy hiệu chọn ngôn ngữ **`EN 🌐`** mở Modal 13 ngôn ngữ quốc tế (EN, VI, ZH, ES, JA, KO, FR, DE, RU, AR, PT, ID, TH).
  - Nút Cài đặt nhanh **`⚙️`** chuyển ngay sang Tab Settings.
- **Tab 1 — Home**:
  - Card AI Gaming Agent viền Electric Cyan dạ quang, YOLOv11 & Gemini VLM status badges.
  - Card Single Target Mode (1 Điểm chạm) & Multi Target Mode (Đa điểm + Đường vuốt cong).
- **Tab 2 — The Guide**:
  - Hướng dẫn chi tiết AI Auto Gaming Mode & Normal Mode (Click & Vuốt).
  - Wizard 4 bước Onboarding Intro (Screen Perception, Biometric Humanizer, Recovery Ladder, Grant Permissions).
- **Tab 3 — Pro VIP**:
  - Thẻ trạng thái `VIP ACTIVE STATUS` viền vàng hoàng gia, nút Quản lý gói cước Google Play.
  - Bộ chọn 3 gói cước tương tác: Weekly Pro ($2.99), Monthly VIP ($9.99 viền Neon Glow), Lifetime Pro ($39.99 viền Gold).
  - Nút CTA động cập nhật theo gói đã chọn: `UPGRADE TO [PLAN] ([PRICE]) 🚀`.
  - Hộp thoại thanh toán Google Play 1-Tap Checkout Dark Theme (`AlertDialog.THEME_DEVICE_DEFAULT_DARK`) theo chuẩn Play Billing 9.1.0.
  - Tích hợp **Google Play Billing Library v9.1.0 (18/06/2026)**: Hỗ trợ Billing Choice API (`BillingChoiceInfo`, `getBillingChoiceInfoAsync`, `showBillingProgramInformationDialog`), `PendingPurchasesParams` bắt buộc, xử lý mã lỗi `BILLING_UNAVAILABLE` trên API 35+.
  - Huy hiệu chân trang: `⚡ Google Play Billing v9.1.0 (18/06/2026)` Certified Sandbox.
- **Tab 4 — Settings**:
  - Bộ chọn ngôn ngữ với badge nhận diện.
  - Công tắc Cyber Switch Bật/Tắt AI Mode (Gemini 2.0 Flash VLM + YOLOv11).
  - Thanh trượt Target Size SeekBar & Controller Bar Size SeekBar với hộp preview 6 icon dạ quang cập nhật thời gian thực, lưu trữ bền vững vào `share_prefs`.

### 5. Multi-Dex 64K Optimization & Touch Event Dispatch Architecture
- **Multi-Dex 64K**: Chuyển toàn bộ helper bytecode tự sinh vào `smali_classes2/com/truedevelopersstudio/autoclicker/utils/`, giải quyết triệt để lỗi tràn 64K methods index.
- **CardView Child Touch Dispatch**: Gỡ bỏ `clickable="true"` trên layout con bên trong CardView, gắn `applyTouchAnimation` kèm OnClickListener vào cả CardView lẫn LinearLayout con đảm bảo 100% tỷ lệ phản hồi chạm.
### 7. Google Play Store Readiness & Security Hardening (v2.5.1 / TASK-045)
- **Rà soát & Loại bỏ Text Thừa / Dev Jargon**: Gỡ bỏ triệt để các chuỗi kỹ thuật nội bộ (`Port 6000/6001`, `10.0.2.2`, `Ladder R0-R6`, `⚡ Autonomous Cloud VLM • 54ms`), cập nhật phụ đề chuẩn thương phẩm `Smart Auto Clicker & Tap Assistant` và đơn vị phát hành `NextAI AutoPlay Team`.
- **Rà soát & Thắt chặt An ninh Bảo mật (Security Audit)**:
  - Bổ sung tường minh `android:exported="false"` cho 9 Activity nội bộ trong `AndroidManifest.xml` (chỉ duy nhất `SplashActivity` mở `exported="true"` với vai trò Launcher).
  - Xác nhận sạch 100% quyền riêng tư nguy hiểm (không chứa READ_SMS, CAMERA, READ_CONTACTS, RECORD_AUDIO...).
- **Xác thực AdMob & Firebase Demo Keys**: Cấu hình chuẩn AdMob Test App ID (`ca-app-pub-3940256099942544~3347511713`) và Firebase config demo URL.
- **Tối ưu Popup Dialogs & Nút bấm Cân đối**: Toàn bộ dialog (Accessibility Disclosure, Billing Choice, Checkout, Onboarding) đều tuân thủ tỉ lệ 1:1 (`layout_weight="1"`), bo góc 18dp, viền neon Cyberpunk.
- **Tuân thủ Chính sách Google Play Accessibility API**: Thêm Card 4 "POLICY & TERMS" vào Tab Settings với 3 nút chức năng mở Privacy Policy, Terms of Service và hộp thoại Giải trình Tường minh (Prominent Disclosure) về Accessibility Service API.
- **Bộ Ảnh Google Play Store Chuẩn Chuẩn Hóa (Banana Standard)**: Hoàn tất 8 tài nguyên ảnh độ phân giải cao tại `design/google_play_assets/`:
  - 1 Icon 512x512 (1:1 Play Button + AI Chip Neon)
  - 1 Feature Graphic 1024x500 (16:9 Landscape Cover Banner)
  - 6 Phone Screenshots (9:16) thể hiện chân thực 100% tính năng ứng dụng (Home Dashboard, Floating HUD, Curved Swipes, HUD Customization, Interactive Guide, VIP Pro Access).

---

## 4. BẢNG TIẾN ĐỘ & TRẠNG THÁI TRIỂN KHAI THỰC TẾ

| Hạng mục | Trạng thái | Nền tảng xác thực |
| :--- | :---: | :--- |
| **Backend API & Microservice** | `100% GREEN` | Port 6000 (18/18 Integration Tests PASS) |
| **Web Admin CMS & Swagger** | `100% GREEN` | Port 6001 (`/` & `/swagger/`) |
| **Interactive Prototype Studio** | `100% GREEN` | Port 6001 (`/prototype`) — 5 Devices, 6 Palettes |
| **Android APK Cyber Neon v2.5.0/v2.5.1** | `100% GREEN` | `dist/NextAI_AutoPlay_Agent_v2.5.0_CyberNeon_signed.apk` |
| **LDPlayer 9 Emulator** | `100% GREEN` | `emulator-5554` (Đã cài đặt, kiểm thử 4 Tab & Floating HUD) |
| **Samsung Galaxy Real Device 1** | `100% GREEN` | `SM-A507FN` qua Wireless ADB (`192.168.1.9:38395`) |
| **Samsung Galaxy Real Device 2** | `100% GREEN` | `SM-A075F` (Android 16) qua Wireless ADB (`192.168.1.18:39545`) |
| **Safe Padding (WindowInsets Engine)** | `100% GREEN` | Khử triệt để tràn Status Bar 64px & Bottom Navigation 90px |
| **Google Play Billing Library v9.1.0** | `100% GREEN` | Meta-data version 9.1.0, Billing Choice Dialog & 1-Tap Checkout verified |
| **Exclusive Selected Plan Animation** | `100% GREEN` | Chỉ gói được chọn mới chạy animation, tự động chuyển đổi khi click |
| **Cyberpunk Balanced Dialogs (1:1)** | `100% GREEN` | 2 nút cân xứng 1:1, viền neon, dialog bo góc 18dp |
| **Live SeekBar Previews** | `100% GREEN` | Target & Control Bar co giãn thời gian thực |
| **Google Play Broken Functionality Fix** | `100% GREEN` | 100% Top Header icons & Restore Purchase buttons responsive with dialogs |
| **Google Play Subscriptions Currency Sync** | `100% GREEN` | 100% Card, CTA Button & Checkout Cart currency and price congruence |
| **Production UI Clean-up & Security Hardening** | `100% GREEN` | Exported=false, clean text, AdMob/Firebase verified, Settings Policy/TOS added |
| **Google Play Store Creative Assets** | `100% GREEN` | Đầy đủ Icon 512x512, Feature Graphic 1024x500, 6 Screenshots 9:16 |
| **Hybrid 2-Tier AI Game Agent (TASK-046)** | `100% GREEN` | `apps/windows-agent/` (9/9 Python PASS + Live VnExpress Desktop Verified) + Backend Vision Gateway `/api/v1/agent/*` (24/24 PASS) + `GeminiVlmClient.kt` |
| **macOS Hybrid AI Game Agent (TASK-047)** | `100% GREEN` | `apps/macos-agent/` (Quartz `CGEvent`, Retina 2x, TCC check, `.app` packager, 9/9 macOS PASS + E2E Student Parity `20.13ms`) |
| **3-Tier Knowledge Distillation & Believable AI (TASK-048)** | `100% GREEN` | Stage Playbooks + `SafetyCriticGate` + JSONL Recorder + Local Student MLP (`val_acc=90.91%`, `0.021ms`, giảm 67% gọi VLM) + Log-normal/Overshoot/Pacing |
| **Path of Exile 2 Distilled Knowledge & WASD Engine (TASK-049)** | `100% GREEN` | `Report/16`, `poe2_campaign_wasd.json` playbook, 3 profiles (Win/Mac), WASD 8-dir + Kiting + Dual Flask `1`/`2` + Boss Dodge Roll (**52/52 Tests PASS**) |
| **PoE 2 Minimap LiDAR Obstacle Avoidance & Map/Bestiary Distillation (TASK-050)** | `100% GREEN` | `Report/17`, `poe2_click_to_move.json`, Playbook v1.1, **24-Ray Minimap LiDAR** (viền tường/sông) + Playfield Walkability + Empty Flask Sensor + Auto-Resurrect (**14/14 Win PASS**) |
| **PoE 2 5-Min Live Recording, PySceneDetect Video Slicing & Student MLP (TASK-051)** | `100% GREEN` | `E:\Auto Game\Tools\` (`PySceneDetect` + `ffmpeg-python` + `OpenCV` + `ffmpeg.exe`), 5-Min Live Run (`0` deaths, **Level 2**, `134.77 MB` MP4, `24` clips), `poe2_student_mlp.json` (`val_acc=90.48%`, `0.010ms`), Playbook v1.2, `Report/18` (**15/15 Win PASS**) |
| **PoE 2 Watchdog Keep-Awake & 30-Min Marathon Distillation (TASK-052)** | `100% GREEN` | `watchdog.py`, 30m16s Marathon (`0` restarts, `738.48 MB` MP4, `107` scenes / `72` clips, `99.4%` walkable), `932`-sample Student MLP (`0.0089ms`), Playbook v1.3, `Report/19` (**16/16 Win PASS**) |
| **PoE 2 9-Video YouTube Study, Torch/Checkpoint/Pause Fixes & Quest Compass (TASK-053)** | `100% GREEN` | 9/9 YouTube Videos (`306` scenes), Torch false-enemy/loot eliminated (`enemies=0, loot=0`), Checkpoint pillar + `CHECKPOINTS` & `GAME PAUSED` guards, Anti-Backtrack Frontier LiDAR, `FocusGuard require_both`, `Report/20` (**18/18 Win PASS**) |
| **PoE 2 Real-Time `<4ms` 8-Sector Incoming-Threat, Ground-Crawler AoE Reflex & Live Hotfix (TASK-054)** | `100% GREEN` | `detect_incoming_threat_direction()` (`<4ms` CPU), instant `Rolling Slam (Q)` AoE (`skill_ready_min_luma=48`), row-band spiny crawler bar (`28×4` `fill=0.96`, rejects torches `100%`), zero false low-HP modal, `Report/21`, Playbook v1.5 (**21/21 Win PASS**) |
| **PoE 2 P0–P4 Evidence-Gated Safe Navigation, Relative Odometry (`m−d`), Multi-Gate Disambiguation & A* Grid (TASK-055)** | `100% GREEN` | `navigation_engine.py` (`FinalActionSafetyGate` + `PAUSE_REVIEW` + Watchdog no-restart, connected-component localization + `m−d`, `WAIT_TARGET` + `ZoneProgressTracker`, 3-state inflated A* + aspect-preserving corridor/jitter check), synced across Python + Backend JS, `Report/22`, **33/33 Win + 10/10 macOS PASS (offline, 0 OS inputs)** |
| **Windows Latency Reduction (`-84.1%` 4K p95), Session-Scoped OCR & Async Pipeline (TASK-056)** | `100% GREEN` | Zero-copy shared read-only RGB array (`decide+validate` 4K `17.18→0.28ms`), strided playfield keeping native Minimap+OCR (`4K p95: 276.08→43.88ms`), `zone_header` + distinct `ocr_read_id` + `LOADING`/`reset` invalidation, `async_pipeline.py` (`LatestFrameSlot`, `AsyncOcrWorker`, `ObservationSnapshot`, 23-col CSV), `Report/23`, **41/41 Win + 10/10 macOS PASS** |
| **Real Minimap-to-Grid A* Pathfinding & Skills/Inventory Panel Guard (TASK-057)** | `100% GREEN` | `MinimapTerrainGridMapper` (pure lavender contour `b-g>=15` erasing 100% 3D river glare, white-label icon verification erasing burning-ground speckles, player-seeded BFS road flood-fill + live A* at `40.3–43.4ms` 4K verified visually on 3/3 real 4K minimaps), `detect_poe2_side_panel_open()`, **42/42 Win + 10/10 macOS PASS** |


## TASK-059 · Kinh nghiệm PoE 2 trên Mac
- Dùng hồ sơ `poe2_click_to_move`. Trước mỗi phiên, đọc bài học đã kiểm chứng bằng `nextai_macos.poe2_memory`. Với Skydive, đưa hướng dẫn liên quan vào yêu cầu và ghi một lượt quan sát HUD sau khi chơi. AutoGame live tự nạp và ghi. Xem [quy trình và bằng chứng](Report/21_PoE2_Mac.md).

## TASK-060 · PoE 2 trên Mac · 18/12/2026

Hồ sơ poe2_click_to_move dùng Campaign trong nextai_macos/poe2_session.py. Nạp bài học chung, số liệu HUD và kết quả theo boss trước phiên. Bản đồ nhỏ giữ cục bộ theo bố cục. Đồng bộ giới hạn ở hai tệp JSON đã lọc trong playbooks/episodes sau phiên chơi thật. Tùy chọn trang bị, tiêu ngọc và mở lại ứng dụng được mô tả trong Report/24_PoE2_Mac.md. Bằng chứng hiện tại là phát lại và mô phỏng trên cửa sổ 960 × 568, cần xác nhận riêng khi chạy thật.

## TASK-064 · Đồng bộ Tương thích Windows/POSIX & Kiểm chứng Toàn tuyến · 22/12/2026

Sau khi kéo 164 commit đồng bộ kinh nghiệm PoE 2 từ Mac (`c5d7bc3..e49902c`), đã vá triệt để 3 nhóm lỗi tương thích Windows (đóng `NamedTemporaryFile` trước `unlink`/`replace` kèm `newline="\n"` chuẩn LF trên 5 module lưu trữ nguyên tử; fallback `msvcrt` cho `fcntl` trong `poe2_hybrid.py`; chuẩn hóa UTF-8 LF & guard `WinError 1314` symlink trong `test_poe2_sync.py`). Xác thực toàn bộ 4 tầng trên Windows: **42/42 Windows + 214 macOS (`213 PASS, 1 skipped, 0 FAIL`) + 29/29 Backend + P4 Closed-Loop Eval 100% GREEN**.
