# BÁO CÁO 06: BẢN THIẾT KẾ & KẾ HOẠCH TÁI DỰNG ỨNG DỤNG TƯƠNG ĐƯƠNG (CLONE & UPGRADE BLUEPRINT)
**Mục tiêu:** Xây dựng ứng dụng Auto Clicker thế hệ mới với hiệu năng cao hơn, bảo mật tốt hơn, giao diện Material 3 hiện đại.

---

## 1. Đánh Giá Khả Năng Tái Dựng (Recreation Feasibility)

| Tiêu Chí | Đánh Giá | Chi Tiết |
| :--- | :--- | :--- |
| **Độ phức tạp kỹ thuật** | **Trung Bình (Medium)** | Ứng dụng không có thuật toán AI/Machine Learning phức tạp; cốt lõi là `AccessibilityService.dispatchGesture()` kết hợp `WindowManager` Overlay. |
| **Thời gian phát triển ước tính** | **2 - 3 tuần (1 Developer)** | 1 tuần làm Core Overlay & Gesture Engine, 1 tuần làm UI & Room Database, 1 tuần làm Billing/Ads & Testing. |
| **Rào cản chính sách Play Store** | **Cần chú ý chính sách Accessibility** | Cần khai báo rõ video minh họa lý do sử dụng `AccessibilityService` và màn hình `Prominent Disclosure` (giải thích tại sao cần quyền) để tránh bị Google Play từ chối. |

---

## 2. So Sánh Kiến Trúc: Bản Gốc vs Bản Nâng Cấp Khuyến Nghị

```
┌──────────────────────────────────────┐          ┌──────────────────────────────────────┐
│       BẢN GỐC (DECOMPILED)           │          │    BẢN NÂNG CẤP ĐỀ XUẤT (MODERN)     │
├──────────────────────────────────────┤          ├──────────────────────────────────────┤
│ • Java 8 + Cũ kỹ (Android View XML)  │          │ • 100% Kotlin + Jetpack Compose M3   │
│ • SharedPreferences + Gson JSON String│          │ • Room Database (SQLite + TypeAdapters│
│ • Thread.sleep() & Handler cũ        │          │ • Kotlin Coroutines + Flow (Reactive)│
│ • Client-Side IAP Check (Dễ bị crack)│          │ • Server-Verified Play Billing v7+   │
│ • Không có Blacklist bảo vệ          │          │ • Banking/System App SafeGuard Guard │
│ • AdMob + RemoteConfig cơ bản        │          │ • MAX / AppLovin / AdMob Mediation   │
└──────────────────────────────────────┘          └──────────────────────────────────────┘
```

---

## 3. Kiến Trúc Mã Nguồn Chuẩn (Modern Architecture Blueprint)

### A. Cấu Trúc Module Dự Án (Project Package Layout)
```
app/src/main/java/com/yourcompany/autoclicker/
├── core/
│   ├── service/
│   │   ├── AutoClickAccessibilityService.kt      # Core Accessibility Service
│   │   └── GestureDispatcherEngine.kt            # Dispatcher xử lý Path & StrokeDescription
│   ├── overlay/
│   │   ├── FloatingWindowController.kt           # Quản lý WindowManager Overlay
│   │   ├── TargetPointOverlayView.kt             # Vẽ vòng tròn chỉ mục tiêu (Canvas Compose/View)
│   │   └── SwipePathOverlayView.kt               # Vẽ đường cong vuốt (Bézier / Linear)
│   └── safeguard/
│       └── BankingAppDetector.kt                 # Tự động dừng click trên app tài chính
├── data/
│   ├── local/
│   │   ├── AppDatabase.kt                        # Room Database
│   │   ├── dao/
│   │   │   ├── ConfigurationDao.kt
│   │   │   └── TargetDao.kt
│   │   └── entities/
│   │       ├── ConfigurationEntity.kt
│   │       └── TargetEntity.kt
│   └── repository/
│       └── AutoClickRepositoryImpl.kt
├── domain/
│   ├── model/
│   │   ├── ScriptConfig.kt
│   │   └── TargetAction.kt
│   └── usecase/
│       ├── RunScriptUseCase.kt
│       └── ExportImportScriptUseCase.kt
└── ui/
    ├── theme/ (Color, Type, Theme M3)
    ├── dashboard/ (DashboardScreen.kt)
    ├── settings/ (SingleModeSettingsScreen.kt, MultiModeSettingsScreen.kt)
    ├── configs/ (ManageConfigsScreen.kt)
    └── purchase/ (PremiumUpgradeScreen.kt)
```

---

## 4. Đoạn Mã Cốt Lõi Tái Dựng Gesture Dispatcher (Core Engine Snippet)

```kotlin
// GestureDispatcherEngine.kt
class GestureDispatcherEngine(private val service: AccessibilityService) {

    fun dispatchTap(x: Float, y: Float, antiDetection: Boolean = false) {
        val finalX = if (antiDetection) x + (-5..5).random() else x
        val finalY = if (antiDetection) y + (-5..5).random() else y
        
        val path = Path().apply { moveTo(finalX, finalY) }
        val stroke = GestureDescription.StrokeDescription(path, 0L, 10L) // 10ms tap duration
        val gesture = GestureDescription.Builder().addStroke(stroke).build()
        
        service.dispatchGesture(gesture, null, null)
    }

    fun dispatchSwipe(startX: Float, startY: Float, endX: Float, endY: Float, durationMs: Long) {
        val path = Path().apply {
            moveTo(startX, startY)
            lineTo(endX, endY)
        }
        val stroke = GestureDescription.StrokeDescription(path, 0L, durationMs.coerceAtLeast(300L))
        val gesture = GestureDescription.Builder().addStroke(stroke).build()
        
        service.dispatchGesture(gesture, null, null)
    }
}
```

---

## 5. Lộ Trình Triển Khai 4 Giai Đoạn (Implementation Roadmap)

1. **Sprint 1: Core Service & Overlay (Tuần 1)**
   - Tạo `AccessibilityService` và file `res/xml/accessibility.xml`.
   - Xây dựng `FloatingWindowController` với `WindowManager` cho phép kéo thả thanh điều khiển.
   - Viết cơ chế `dispatchGesture` cho Single Tap và Multi Tap.

2. **Sprint 2: Data Persistence & Multi Mode (Tuần 2)**
   - Triển khai Room Database lưu trữ `Configuration` và `TargetEntity`.
   - Xây dựng chức năng Import / Export file JSON kịch bản qua Storage Access Framework (SAF).
   - Thêm tính năng Swipe Gesture và Paging Bar khi vượt quá 12 điểm.

3. **Sprint 3: UI Redesign & Safety Guard (Tuần 3)**
   - Áp dụng giao diện Jetpack Compose Material 3 (Theme Dark/Light, Micro-interactions).
   - Tích hợp `BankingAppDetector` để bảo vệ người dùng khỏi nguy cơ gian lận.
   - Thêm Anti-Detection Jitter ngẫu nhiên tọa độ.

4. **Sprint 4: Monetization & Store Release (Tuần 4)**
   - Tích hợp Google Play Billing Client v7.1.1 (SKU `premium_upgrade`).
   - Tích hợp Google Mobile Ads SDK (Banner, Interstitial).
   - Chuẩn bị Video Prominent Disclosure giải thích Accessibility Service để submit Google Play Store.
