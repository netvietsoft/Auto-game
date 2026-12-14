# BÁO CÁO 10: CẤU TRÚC FLOW MÀN HÌNH, HỆ THỐNG MENU & BẢNG PHÂN TÍCH MÀN HÌNH
**App Target:** Auto Clicker (`com.truedevelopersstudio.automatictap.autoclicker`)

---

## 1. Biểu Đồ Luồng Màn Hình Ứng Dụng (App Screen Flowchart)

```mermaid
flowchart TD
    Start([Khởi Động App]) --> Splash[SplashActivity]
    Splash --> CheckAccess{Đã Bật Quyền<br>Accessibility Service?}
    
    CheckAccess -->|Chưa Bật| DialogAccess[Hộp thoại Yêu cầu Quyền Accessibility<br>dialog_enable_accessibility_service.xml]
    DialogAccess -->|Bấm Xem Hướng Dẫn| TutorialAct[AccessibilityServiceTutorialActivity]
    DialogAccess -->|Bấm OK| AndroidSettings[Mở Cài đặt Accessibility Hệ thống]
    DialogAccess -->|Bấm Cancel| ExitApp([Thoát App])
    
    CheckAccess -->|Đã Bật| Main[MainActivity Dashboard]
    
    Main -->|Bật Single Mode| FloatingSingle[Hiện Overlay Single Target Bar<br>PointView Circle]
    Main -->|Cài đặt Single Mode| SingleSettings[SingleModeSettingsActivity]
    
    Main -->|Bật Multi Mode| ConfigSelect[Hộp thoại Chọn Cấu Hình<br>dialog_configuration_selection.xml]
    ConfigSelect -->|Chọn Cấu hình có sẵn / Tạo mới| FloatingMulti[Hiện Overlay Multi Target Controller Bar<br>Các điểm Target + Swipe Path + Paging Bar]
    
    Main -->|Cài đặt Multi Mode| MultiSettings[MultiModeSettingsActivity]
    Main -->|Hướng dẫn Multi Mode| MultiGuide[MultiModeInstructionsActivity]
    Main -->|Quản lý cấu hình| ManageConfig[ManageConfigurationsActivity]
    
    ManageConfig -->|Thêm / Đổi tên| ConfigDialog[dialog_multi_mode_configuration.xml]
    ManageConfig -->|Import/Export SAF| JSONFile[(File JSON Kịch bản)]
    
    Main -->|Cài đặt chung| CommonSettings[CommonSettingsActivity]
    Main -->|Khắc phục sự cố| Troubleshoot[TroubleshootingActivity]
    Main -->|Gỡ quảng cáo| Purchase[PurchaseActivity - IAP]
    
    Main -->|Overflow Menu ⋮| MenuActions{Menu Tùy Chọn}
    MenuActions -->|Settings| CommonSettings
    MenuActions -->|Feedback| EmailClient[Gửi Email Feedback]
    MenuActions -->|Privacy Policy| BrowserPrivacy[Mở Web Chính Sách Bảo Mật]
    MenuActions -->|Rate App| PlayStoreRate[Mở Trang Đánh Giá Play Store]
    MenuActions -->|Share App| ShareIntent[Chia sẻ Link Cài Đặt]
    MenuActions -->|Credits| CreditsDialog[Hộp thoại Tác Giả & Dịch Giả]
```

---

## 2. Danh Sách Cấu Trúc Menu & Tab (Từ Cha Xuống Con)

```
[MAIN MENU / OVERFLOW MENU]
├── 1. Common Settings (Cài đặt chung)
│   ├── Target Size (Kích thước con trỏ mục tiêu: Seekbar dp)
│   └── Control Bar Size (Kích thước thanh điều khiển: Small / Medium / Large)
├── 2. Help Translate (Đóng góp bản dịch)
│   └── Mở Google Form khảo sát dịch thuật
├── 3. Feedback (Phản hồi & Báo lỗi)
│   └── Gửi email tới truedevelopersstudio@gmail.com (Kèm log phiên bản OS/App)
├── 4. Privacy Policy (Chính sách bảo mật)
│   └── Mở trang Web http://www.truedevstudio.com/...
├── 5. Rate App (Đánh giá ứng dụng)
│   └── Điều hướng tới market://details?id=...
├── 6. Share App (Chia sẻ ứng dụng)
│   └── Mở Android Sharesheet chia sẻ liên kết Play Store
└── 7. Credits (Lời cảm ơn)
    ├── Danh sách tác giả icon (Freepik, Flaticon)
    └── Danh sách cộng tác viên dịch thuật 30+ quốc gia

[DASHBOARD SECTIONS / CARDS]
├── Card 1: Single Target Mode (Chế độ 1 điểm chạm)
│   ├── Toggle Button: ENABLE / DISABLE (Bật/Tắt con trỏ đơn trên màn hình)
│   └── Action Button: SETTINGS -> Mở SingleModeSettingsActivity
│       ├── Click Interval (Khoảng cách giữa mỗi lần click: Số + ms/s/min)
│       ├── Stop Condition (Điều kiện dừng: Vô hạn / Thời gian / Số vòng lặp)
│       └── Anti-Detection (Bật/Tắt ngẫu nhiên tọa độ ±5px)
│
├── Card 2: Multi Target Mode (Chế độ nhiều điểm & vuốt cử chỉ)
│   ├── Toggle Button: ENABLE / DISABLE (Mở hộp thoại chọn cấu hình kịch bản)
│   ├── Action Button: SETTINGS -> Mở MultiModeSettingsActivity
│   │   ├── Default Delay (Độ trễ mặc định cho target mới)
│   │   └── Default Swipe Duration (Thời gian thực hiện vuốt mặc định: ms)
│   ├── Action Button: HOW TO USE -> Mở MultiModeInstructionsActivity
│   └── Action Button: MANAGE CONFIGURATIONS -> Mở ManageConfigurationsActivity
│       ├── Action: Import Configurations (Nạp kịch bản từ file JSON)
│       ├── Action: Export Configurations (Xuất kịch bản ra file JSON)
│       ├── Action: New Configuration (Tạo kịch bản mới)
│       └── List item: Edit Name / Duplicate / Delete kịch bản
│
└── Footer Actions:
    ├── Remove Ads (Mở PurchaseActivity mua gói Pro vĩnh viễn)
    ├── Common Settings (Mở CommonSettingsActivity)
    └── Troubleshooting (Mở TroubleshootingActivity hướng dẫn cấp quyền Autostart)
```

---

## 3. Bảng Chi Tiết Toàn Bộ Màn Hình Ứng Dụng (Screen Specification Matrix)

| Tên Màn Hình | Tên File Activity / View | Layout XML Tương Ứng | Chức Năng Chính & Cấu Trúc | Thành Phần Giao Diện Nổi Bật |
| :--- | :--- | :--- | :--- | :--- |
| **Splash Screen** | `SplashActivity.java` | `@style/SplashTheme` | Khởi tạo app, kiểm tra installer ID | Logo ứng dụng chính giữa nền trắng |
| **Dashboard** | `MainActivity.java` | `activity_main.xml`<br>`content_main.xml` | Trung tâm điều khiển chính | 2 Card điều khiển Mode, Banner Ads, Toolbar |
| **Cài đặt Single Mode** | `SingleModeSettingsActivity.java` | `activity_single_mode_settings.xml` | Cài đặt độ trễ và điều kiện dừng Single | `number_edit_text`, `TimeUnitSpinner`, `StopConditionPanel` |
| **Cài đặt Multi Mode** | `MultiModeSettingsActivity.java` | `activity_multi_mode_settings.xml` | Cài đặt tham số mặc định cho Multi | Delay edit, Duration edit |
| **Hướng Dẫn Multi** | `MultiModeInstructionsActivity.java` | `activity_multi_mode_instructions.xml` | Hướng dẫn thao tác kéo thả và thêm điểm | Hình minh họa + Text từng bước |
| **Quản Lý Cấu Hình** | `ManageConfigurationsActivity.java` | `activity_configuration_manager.xml`<br>`item_configuration.xml` | Quản lý danh sách script, Import/Export | `ListView`, nút Import/Export, Popup menu đổi tên |
| **Cài Đặt Chung** | `CommonSettingsActivity.java` | `activity_common_settings.xml` | Cài đặt kích thước target và floating bar | RadioGroup chọn size (Small, Med, Large), Target Size Slider |
| **Gỡ Quảng Cáo (IAP)** | `PurchaseActivity.java` | `activity_purchase.xml` | Bán gói Remove Ads qua Google Play Billing | Nút One-Time Payment, biểu tượng Pro Badge |
| **Hướng Dẫn Quyền** | `AccessibilityServiceTutorialActivity.java` | `activity_accessibility_service_tutorial.xml` | Hướng dẫn từng bước kích hoạt Accessibility | Ảnh GIF / Step hướng dẫn vào Cài đặt máy |
| **Khắc Phục Sự Cố** | `TroubleshootingActivity.java` | `activity_troubleshooting.xml` | Hướng dẫn cấp quyền chạy ngầm (MIUI, Samsung) | Cảnh báo tối ưu pin, nút cấp quyền Autostart |
| **Thanh Điều Khiển Nổi** | `ViewOnClickListenerC5584n.java` | `controller_bar_small/medium/large.xml` | Thanh menu nổi trên màn hình khi đang auto | Play/Pause, Add (+), Swipe (↔), Remove (-), Settings (⚙), Close (✕), Move (✥) |
| **Thanh Phân Trang** | `C5586p.java` | `paging_bar_small/medium/large.xml` | Phân trang khi có > 12 điểm chạm | Prev (<), Số trang hiện tại (1/2), Next (>) |
