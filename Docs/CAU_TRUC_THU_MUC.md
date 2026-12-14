# DOCS/CAU_TRUC_THU_MUC.MD — BẢN ĐỒ CẤU TRÚC THƯ MỤC DỰ ÁN
======================================================================
Phiên bản: 2.1 | Chuẩn: Development Workspace Standard V2.1 Design-Gated

```
PROJECT_ROOT/
│
├── .agents/                               # Antigravity Adapter Layer (Không phải luật độc lập)
│   ├── rules/                             # Ánh xạ rules AGENTS.md & design-gate.md
│   ├── agents/ui-designer/                # Ánh xạ Designer Role
│   └── skills/design-mode/                # Kích hoạt Design Gate Skill
│
├── .ai/                                   # Trí nhớ & Trạng thái Vận hành Machine-Readable
│   ├── project.yaml                       # Cấu hình dự án, stack, lệnh build & test
│   ├── agents.yaml                        # Phân quyền, scope ghi/đọc của từng Agent
│   ├── state.json                         # Trạng thái vận hành real-time của hệ thống
│   ├── locks.json                         # Quản lý khóa file ngăn chặn xung đột Agent
│   ├── schemas/                           # JSON Schemas (Task, Evidence, Design, Result...)
│   ├── tasks/                             # Hàng đợi Task (backlog, ready, running, review, done)
│   ├── bugs/                              # Báo cáo lỗi (open, fixed, rejected)
│   ├── handoffs/                          # Bàn giao ca làm việc giữa các Agent
│   ├── checkpoints/                       # Lưu vết checkpoint kiểm thử
│   ├── design/                            # Machine-readable Design state (active, review, approved)
│   └── reconstruction/                    # Sổ cái tiến độ tái dựng (ledger.json, evidence, parity)
│
├── Backend/                               # Cloud Control Plane & Microservices
│   ├── server/                            # Node.js 24 Master Server (Ports 6000 & 6001)
│   │   ├── src/
│   │   │   ├── index.js                   # Master Dual-Port Server & CMS Static Host
│   │   │   ├── database/db.js             # SQLite Engine (node:sqlite Native) & Seed Data
│   │   │   ├── routes/api.js              # REST API Router v1
│   │   │   ├── controllers/               # Auth, Users, Devices, Configs, Billing, Storage
│   │   │   ├── middleware/                # JWT Auth, Rate Limiting, Error Handler
│   │   │   ├── swagger.json               # OpenAPI 3.0 Contract
│   │   │   └── public/                    # Web Admin CMS Dashboard (HTML5/CSS3/JS)
│   │   └── package.json
│   └── golang/                            # Golang Microservice Engine (Port 6000 API)
│       ├── main.go
│       └── go.mod
│
├── apps/                                  # Ứng dụng Client Đa nền tảng
│   └── android/                           # Native Android App (Kotlin + Jetpack Compose)
│       └── app/
│           ├── build.gradle.kts           # SDK 34, Compose BOM, Room DB, ML Kit
│           └── src/main/
│               ├── AndroidManifest.xml    # AccessibilityService, Overlay, Foreground Service
│               ├── res/                   # XML Service config, drawables, strings
│               └── java/com/NextAI/autoplay/Agent/
│                   ├── data/              # Room Database, DAO, Entities (Config, Target, Settings)
│                   ├── domain/            # GestureHumanizer (Bézier curves, Gaussian jitter)
│                   ├── service/           # NextAIAccessibilityService, FloatingOverlayService
│                   ├── ai/                # VisionPerceptionEngine (YOLOv11+OCR), GeminiVlmClient
│                   └── ui/                # Theme, MainActivity, Home, MultiTarget, AIAgent screens
│
├── design/                                # Design Artifacts & Human-Approved Prototypes
│   ├── references/                        # Moodboards, visual references
│   ├── prototypes/                        # HTML/Compose interactive previews
│   ├── screenshots/                       # Visual QA evidence
│   └── approved/                          # Phiên bản thiết kế đã được Human Approved
│
├── Docs/                                  # Tài liệu Kiến trúc & Hướng dẫn (Dành cho con người)
│   ├── README.md                          # Mục lục tài liệu
│   ├── rules.md                           # Luật code chuẩn cho toàn dự án
│   ├── CAU_TRUC_THU_MUC.md                # Tài liệu cấu trúc thư mục (File này)
│   ├── Architecture/                      # Kiến trúc tổng thể, backend, frontend, ai, database...
│   ├── ADR/                               # Architecture Decision Records (ADR-001, ADR-002...)
│   ├── Contracts/                         # OpenAPI Contract, DB Schema, Event bus
│   ├── Agents/                            # Chi tiết vai trò 13 Agent trong hệ thống
│   ├── Workflows/                         # Quy trình Feature, Design Gate, Bugfix, Antigravity Loop
│   ├── Design/                            # DESIGN_SYSTEM.md, UI Principles, Accessibility
│   ├── Reconstruction/                    # Evidence model, behavior recovery, parity metrics
│   ├── Testing/                           # Chiến lược Test, Unit Test, Parity Test
│   ├── Security/                          # Quy tắc bảo mật, threat model, chống phát hiện
│   └── Changelog/                         # Lịch sử thay đổi sản phẩm & nhật ký Agent
│
├── Report/                                # Hồ sơ Báo cáo Dịch ngược & Phân tích Chi tiết
│   ├── 01_API_Endpoints_Analysis.md       # Bảng phân tích toàn bộ API endpoints
│   ├── 02_External_SDK_Libraries.md       # Bảng danh mục SDK/Library ngoài
│   ├── 03_Security_Threat_Mitigation.md   # Báo cáo lỗ hổng & phương án vá triệt để
│   ├── 04_Screen_Flow_Hierarchy.md        # Sơ đồ luồng màn hình & cấu trúc Menu/Tabs
│   ├── 05_Payment_Ads_Monetization.md     # Chiến lược thanh toán VIP, In-app purchase & Ads
│   └── 06_UI_Handoff_Design_Spec.md       # Bàn giao thiết kế giao diện (Tokens, XML mapping)
│
├── AGENTS.md                              # HIẾN PHÁP DỰ ÁN CHO TẤT CẢ AI AGENT
├── README.md                              # Giới thiệu dự án, setup, hướng dẫn khởi chạy
├── CLAUDE.md                              # Hướng dẫn riêng cho Claude Code
├── .clinerules                            # Hướng dẫn riêng cho Cline / Roo Code
├── PROJECT_MEMORY.md                      # Bộ nhớ dự án dài hạn (Long-term Memory)
├── TASK_LOG.md                            # Nhật ký tiến độ cập nhật 2 phút/lần
├── UPDATETODOS.md                         # Bảng việc cần làm & tiến độ từng Phase
└── Tasksrequiring.md                      # Danh mục keys/secrets chờ User cung cấp
```
