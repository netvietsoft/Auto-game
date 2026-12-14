# BÁO CÁO 04: CẤU TRÚC THƯ MỤC CODE & DANH MỤC TÀI NGUYÊN
**App Target:** Auto Clicker (`com.truedevelopersstudio.automatictap.autoclicker`)

---

## 1. Cây Cấu Trúc Thư Mục Mã Nguồn & Chức Năng Từng Package

```
decompiled_jadx/sources/
├── com/
│   ├── truedevelopersstudio/
│   │   └── autoclicker/
│   │       ├── WorkerService.java                    # [CORE ENGINE] AccessibilityService dispatching click/swipe gestures
│   │       ├── activities/                           # [UI SCREENS] Toàn bộ màn hình Activity của ứng dụng
│   │       │   ├── SplashActivity.java               # Màn hình Splash & khởi tạo app/anti-piracy
│   │       │   ├── MainActivity.java                 # Dashboard chính (Single/Multi mode toggle, ads, menu)
│   │       │   ├── SingleModeSettingsActivity.java   # Cài đặt tốc độ click & điều kiện dừng Single Target
│   │       │   ├── MultiModeSettingsActivity.java    # Cài đặt mặc định cho Multi Target (delay, swipe duration)
│   │       │   ├── MultiModeInstructionsActivity.java# Hướng dẫn thao tác cử chỉ Multi Target
│   │       │   ├── ManageConfigurationsActivity.java # Quản lý danh sách script cấu hình (Import/Export/Edit)
│   │       │   ├── CommonSettingsActivity.java       # Cài đặt kích thước con trỏ (Target size) & thanh điều khiển
│   │       │   ├── PurchaseActivity.java             # Màn hình mua gói Remove Ads (IAP)
│   │       │   ├── AccessibilityServiceTutorialActivity.java # Hướng dẫn bật quyền Accessibility Service
│   │       │   └── TroubleshootingActivity.java      # Hướng dẫn khắc phục lỗi sập nền & cấp quyền Autostart
│   │       ├── models/                               # [DATA MODELS] Các thực thể dữ liệu
│   │       │   ├── Configuration.java                # Model cấu hình kịch bản Multi-Mode
│   │       │   ├── SaveConfiguration.java            # Model kịch bản kèm danh sách Targets (dùng import/export)
│   │       │   ├── TargetModel.java                  # Model điểm click / đường vuốt (X, Y, delay, duration)
│   │       │   ├── TargetEntity.java                 # Entity chuyển đổi tọa độ điểm click
│   │       │   ├── Config.java & SaveConfig.java     # Model cấu hình phụ trợ
│   │       └── views/                                # [CUSTOM UI VIEWS] Giao diện nổi & con trỏ
│   │           ├── PointView.java                    # View vẽ hình tròn con trỏ mục tiêu (số thứ tự + vòng tròn)
│   │           ├── StopConditionPanel.java           # Component lựa chọn điều kiện dừng (Vô hạn/Thời gian/Vòng)
│   │           └── TimeUnitSpinner.java              # Dropdown chọn đơn vị (ms, s, min)
│   ├── android/billingclient/                        # Google Play Billing Client SDK
│   └── google/android/gms/ & firebase/               # Google Play Services, AdMob, Firebase SDKs
│
├── u2/ (Obfuscated Overlay Engine)                   # [OVERLAY CONTROLLER] Điều khiển Floating Window
│   ├── ViewOnClickListenerC5584n.java                # Controller Bar nổi trên màn hình (Play, Add, Remove, Settings)
│   ├── AbstractViewOnTouchListenerC5568A.java        # Lớp cơ sở xử lý cảm ứng & kéo thả con trỏ mục tiêu
│   ├── ViewOnTouchListenerC5571a.java                # Lớp xử lý điểm Click (Tap point)
│   ├── y.java                                        # Lớp xử lý điểm Vuốt (Swipe gesture: Start point -> End point)
│   ├── C5586p.java                                   # Thanh phân trang Paging Bar cho kịch bản > 12 điểm
│   └── w.java                                        # Hộp thoại điều khiển nhanh cấu hình trên overlay
│
├── t2/ (Obfuscated Gesture Execution & Storage)      # [RUNNER & REPOSITORY] Vòng lặp bắn Gesture & Quản lý Script
│   ├── RunnableC5559k.java                           # Thread vòng lặp thực thi bắn dispatchGesture liên tục
│   ├── C5558j.java                                   # Quản lý danh sách Targets đang hiển thị trên WindowManager
│   └── C5549a.java                                   # Repository đọc/ghi danh sách Configuration với SharedPreferences
│
├── o2/ (Obfuscated Preferences Helper)               # [STORAGE HELPERS]
│   ├── C5461f.java                                   # Quản lý các biến cài đặt toàn cục (Interval, Size, AntiDetection)
│   └── C5462g.java                                   # Wrapper SharedPreferences (share_prefs.xml)
│
├── r2/ (Obfuscated Billing Logic)                    # [IN-APP PURCHASE]
│   ├── C5518e.java                                   # Xử lý kết nối BillingClient & mua gói `premium_upgrade`
│   └── AbstractC5519f.java                           # Quản lý cờ trạng thái `paid_premium_upgrade` (Pro/Free)
│
├── q2/ (Obfuscated Ads Logic)                        # [ADS CONTROLLER]
│   └── AbstractC5491a.java                           # Nạp và hiển thị AdMob Adaptive Banner
│
└── s2/ (Obfuscated Utilities)                        # [UTILITY HELPERS]
    ├── AbstractC5527a.java                           # Kiểm tra trạng thái kích hoạt Accessibility Service
    ├── AbstractC5528b.java                           # Kiểm tra tính toàn vẹn bản quyền / Anti-Piracy
    ├── AbstractC5529c.java                           # Tiện ích phiên bản app & nhận diện OEM (Xiaomi/MIUI)
    ├── AbstractC5531e.java                           # Ghi log nội bộ & báo cáo Crashlytics
    ├── AbstractC5533g.java                           # Điều hướng Intent (Email, Rating, Share, Privacy)
    ├── AbstractC5537k.java                           # Tiện ích giao diện, enable/disable views
    └── AbstractC5538l.java                           # WindowManager LayoutParams builder cho Floating Window
```

---

## 2. Danh Mục Tài Nguyên Có Thể Tái Sử Dụng (Extractable Assets)

| Loại Tài Nguyên | Đường dẫn trong APK | Số lượng | Giá trị tái sử dụng |
| :--- | :--- | :--- | :--- |
| **Bản dịch Đa ngôn ngữ (i18n)** | `decompiled_apktool/res/values-*/strings.xml` | **30+ ngôn ngữ** (Anh, Việt, Pháp, Nga, Tây Ban Nha, Trung, Hàn, Nhật, Đức, Ả Rập, Bồ Đào Nha...) | **Rất cao (100%):** Tiết kiệm hàng ngàn USD chi phí dịch thuật chuyên nghiệp, toàn bộ từ khóa và thuật ngữ chuyên ngành auto clicker đã được bản địa hóa chuẩn xác. |
| **Biểu tượng & Icon Giao diện** | `decompiled_apktool/res/drawable-*/` & `mipmap-*/` | **50+ assets** (`ic_play`, `ic_pause`, `ic_add`, `ic_swipe`, `ic_remove`, `ic_settings`, `ic_launcher`) | **Cao:** Có thể lấy các vector SVG / PNG biểu tượng con trỏ, thanh floating bar, mũi tên cử chỉ. |
| **Layout XMLs** | `decompiled_apktool/res/layout/` | **23 layouts chính** | **Cao:** Đã trích xuất sẵn vào thư mục `Redesign/layouts/` làm bộ khung chuẩn xây dựng UI Android. |
| **Hệ thống Màu & Style** | `decompiled_apktool/res/values/colors.xml` & `styles.xml` | Toàn bộ mã màu Teal/Magenta/Dark Overlay | **Cao:** Đã xuất thành token `Redesign/design_tokens.json`. |
| **Cấu hình Accessibility XML** | `decompiled_apktool/res/xml/accessibility.xml` | 1 file cấu hình | **Rất cao:** File khai báo quyền và cờ `accessibilityEventTypes="typeAllMask"`, `accessibilityFeedbackType="feedbackGeneric"`, `canPerformGestures="true"`. |
