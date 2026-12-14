# BÁO CÁO 08: BLUEPRINT SERVER / BACKEND / CMS & DATABASE SCHEMA (100% ACCURACY)
**Mục tiêu:** Xây dựng hệ thống Backend Cloud & CMS quản trị hoàn chỉnh để nâng cấp Auto Clicker từ ứng dụng chạy Offline thành hệ sinh thái Cloud-Sync, quản lý kịch bản cộng đồng và bảo vệ bản quyền Pro.

---

## 1. Database Schema Chi Tiết (100% Khớp Với Cấu Trúc Bản Gốc)

Dưới đây là lược đồ cơ sở dữ liệu quan hệ (PostgreSQL / MySQL / SQLite Room) tái hiện chính xác 100% các thực thể trong mã nguồn đối thủ:

```mermaid
erDiagram
    CONFIGURATIONS ||--o{ TARGETS : contains
    USERS ||--o{ CONFIGURATIONS : owns
    USERS ||--o{ BILLING_PURCHASES : makes
    
    USERS {
        string user_id PK
        string email
        string display_name
        timestamp created_at
    }

    CONFIGURATIONS {
        int id PK
        string user_id FK
        string name
        int stop_condition_checked "0: Infinite, 1: Time, 2: Cycles"
        int time_value "Seconds"
        int number_of_cycles "Loop count"
        boolean anti_detection "Jitter offset"
        timestamp created_at
        timestamp updated_at
    }

    TARGETS {
        int id PK
        int configuration_id FK
        int target_order "Sequence index 1..N"
        int type "0: Tap, 1: Swipe"
        int x_pos "Start X px"
        int y_pos "Start Y px"
        int x_pos1 "End X px (-1 if Tap)"
        int y_pos1 "End Y px (-1 if Tap)"
        int delay_value "Delay amount"
        int delay_unit "0: ms, 1: s, 2: min"
        int duration "Swipe stroke duration ms"
    }

    APP_SETTINGS {
        string setting_key PK
        text setting_value
        string data_type
        text description
        timestamp updated_at
    }

    BILLING_PURCHASES {
        string order_id PK
        string user_id FK
        string package_name
        string product_id "premium_upgrade"
        bigint purchase_time
        int purchase_state "1: Purchased"
        text purchase_token
        boolean acknowledged
        boolean is_active
        timestamp created_at
    }
```

---

## 2. Bảng Mô Tả Chi Tiết Các Trường Dữ Liệu (Field Dictionary)

### Bảng 1: `configurations` (Kịch bản Multi-Target)
| Tên Trường | Kiểu Dữ Liệu | Khóa | Ràng Buộc (Constraints) | Ý Nghĩa Trong App Gốc |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | PK | `NOT NULL` | ID kịch bản (0, 1, 2,...) |
| `name` | `VARCHAR(255)` | - | `NOT NULL` | Tên cấu hình do người dùng đặt (mặc định "Config 0", "Config 1") |
| `stop_condition_checked` | `INTEGER` | - | `DEFAULT 0` | **0:** Chạy vô hạn (Run indefinitely)<br>**1:** Dừng theo thời gian (Stop after time)<br>**2:** Dừng theo số vòng lặp (Stop after cycles) |
| `time_value` | `INTEGER` | - | `DEFAULT 300` | Số giây chạy nếu chọn dừng theo thời gian (Mặc định: 300s = 5 phút) |
| `number_of_cycles` | `INTEGER` | - | `DEFAULT 10` | Số vòng lặp thực hiện nếu chọn dừng theo vòng |
| `anti_detection` | `BOOLEAN` | - | `DEFAULT FALSE` | Cờ chống phát hiện (Tạo ngẫu nhiên tọa độ ±5px) |

### Bảng 2: `targets` (Danh sách điểm chạm / cử chỉ vuốt)
| Tên Trường | Kiểu Dữ Liệu | Khóa | Ràng Buộc (Constraints) | Ý Nghĩa Trong App Gốc |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | PK | `AUTOINCREMENT` | ID tự tăng của điểm |
| `configuration_id` | `INTEGER` | FK | `REFERENCES configurations(id)` | Khóa ngoại trỏ về kịch bản cha |
| `target_order` | `INTEGER` | - | `NOT NULL` | Số thứ tự hiển thị (1, 2, 3...) tương ứng với số in trên `PointView` |
| `type` | `INTEGER` | - | `DEFAULT 0` | **0:** Điểm click đơn (`ViewOnTouchListenerC5571a`)<br>**1:** Đường vuốt cử chỉ (`y.java`) |
| `x_pos` | `INTEGER` | - | `NOT NULL` | Tọa độ X trên màn hình (hoặc điểm bắt đầu của vuốt) |
| `y_pos` | `INTEGER` | - | `NOT NULL` | Tọa độ Y trên màn hình (hoặc điểm bắt đầu của vuốt) |
| `x_pos1` | `INTEGER` | - | `DEFAULT -1` | Tọa độ X kết thúc của cử chỉ vuốt (-1 nếu là click) |
| `y_pos1` | `INTEGER` | - | `DEFAULT -1` | Tọa độ Y kết thúc của cử chỉ vuốt (-1 nếu là click) |
| `delay_value` | `INTEGER` | - | `DEFAULT 300` | Giá trị độ trễ trước khi thực hiện hành động tiếp theo |
| `delay_unit` | `INTEGER` | - | `DEFAULT 0` | **0:** Milliseconds (ms)<br>**1:** Seconds (s)<br>**2:** Minutes (min) |
| `duration` | `INTEGER` | - | `DEFAULT 0` | Thời gian vuốt cử chỉ tính bằng ms (Mặc định 500ms; đối với click là 0) |

---

## 3. Bản Thiết Kế Server / Backend & CMS Quản Trị (Port: 6000)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│             NEXTAI GAMING AGENT CLOUD BACKEND SERVICE (PORT: 6000)          │
├─────────────────────────────────────────────────────────────────────────────┤
│  Core Engine: Golang (Gin/Fiber) + WebSocket Hub + SQLite/PostgreSQL        │
│  Web Admin CMS: TypeScript + React / Vite (Responsive, Light/Dark Theme)    │
│  File & Media Storage: Cloudflare R2 (Clean deletion, no orphaned files)    │
│  API Documentation: OpenAPI / Swagger at http://localhost:6000/swagger      │
├─────────────────────────────────────────────────────────────────────────────┤
│  REST API Endpoints:                                                        │
│  • POST /api/v1/auth/admin/login          : Đăng nhập quản trị viên CMS     │
│  • POST /api/v1/auth/sync-device          : Định danh thiết bị & sync license│
│  • GET  /api/v1/users                     : Quản lý danh sách User / Devices│
│  • GET  /api/v1/scripts                   : Tải danh sách kịch bản cộng đồng│
│  • POST /api/v1/scripts                   : Upload/Share kịch bản lên Cloud │
│  • POST /api/v1/billing/verify-purchase   : Xác thực Google Play IAP Token  │
│  • GET  /api/v1/billing/quota             : Kiểm tra hạn mức AI VLM Credits │
│  • GET  /api/v1/config/remote-flags       : Cung cấp Feature Flags & Ads ID │
│  • POST /api/v1/storage/upload            : Upload asset qua Cloudflare R2  │
│  • DELETE /api/v1/storage/file/:id        : Xóa file triệt để trên R2       │
├─────────────────────────────────────────────────────────────────────────────┤
│                             ADMIN CMS PORTAL (PORT 6000)                    │
├─────────────────────────────────────────────────────────────────────────────┤
│  • Dashboard: Thống kê Active Users, Thiết bị, Gestures & Doanh thu         │
│  • Quản lý User & Device: Thêm / Sửa / Xóa / Khóa thiết bị vi phạm          │
│  • Quản lý Subscription & Credits: Cấp phát hạn mức Gemini VLM theo gói     │
│  • Quản lý Kịch bản / Skill Marketplace: Duyệt & Ký số kịch bản an toàn     │
│  • Quản lý Media (Ảnh/Video/Sound): Tích hợp trực tiếp Cloudflare R2        │
│  • Remote Config: Bật/tắt quảng cáo, đổi AdMob ID, điều chỉnh Feature Flags │
└─────────────────────────────────────────────────────────────────────────────┘
```
