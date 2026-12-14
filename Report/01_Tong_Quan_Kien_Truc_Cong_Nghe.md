# BÁO CÁO 01: TỔNG QUAN CÔNG NGHỆ & KIẾN TRÚC ỨNG DỤNG
**Tên Ứng Dụng:** Auto Clicker - Automatic tap (Phiên bản: `2.3.0`)  
**Package Name:** `com.truedevelopersstudio.automatictap.autoclicker`  
**Target SDK:** Android 36 (Android 16 preview/API 34-36) | **Min SDK:** Android 7.0 (API 24)

---

## 1. Công Nghệ & Nền Tảng Phát Triển

| Hạng mục | Công nghệ áp dụng | Chi tiết kỹ thuật |
| :--- | :--- | :--- |
| **Ngôn ngữ lập trình** | Java / Kotlin kết hợp | Biên dịch sang bytecode DEX (D8/R8), ProGuard Obfuscation cấp độ cơ bản (giữ lại Activity names). |
| **UI Framework** | Android Native View Hierarchy | Sử dụng `AppCompat`, `ConstraintLayout`, `Toolbar`, `Custom Views` (`PointView`, `StopConditionPanel`, `TimeUnitSpinner`). |
| **Cơ chế mô phỏng Click/Swipe** | Android `AccessibilityService` API | Sử dụng `AccessibilityService.dispatchGesture()` kết hợp `GestureDescription` & `Path`. Hoạt động **KHÔNG CẦN ROOT**. |
| **Giao diện Nổi (Floating Window)** | Android `WindowManager` Overlay | Sử dụng `WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY` (API 26+) hoặc `TYPE_PHONE` (API <26). |
| **Lưu trữ dữ liệu (Database/Cache)** | `SharedPreferences` + `Google Gson` | Serialize các đối tượng `Configuration` và `TargetModel` thành chuỗi JSON lưu trong file XML SharedPreferences (`share_prefs.xml`). |
| **Quản lý đa luồng (Concurrency)** | Java Native `Thread` + `Handler` / `Looper` + `AtomicBoolean` | Vòng lặp bắn gesture độc lập trên Thread nền riêng, giao tiếp UI qua Main Looper Handler và BroadcastReceiver. |
| **Quảng cáo & Kiếm tiền** | Google Mobile Ads (AdMob) + Google ADX Mediation | Banner thích ứng (`Adaptive Banner`), Interstitial, RemoteConfig fallback. |
| **In-App Purchase (IAP)** | Google Play Billing Client SDK v7.1.1 | Gói mua vĩnh viễn (One-time purchase) SKU `premium_upgrade` (loại `inapp`). |
| **Cloud & Analytics** | Firebase Suite | Firebase RemoteConfig, Firebase Analytics, Firebase Crashlytics, Firebase Sessions, Firebase Installations. |

---

## 2. Điểm Khác Biệt & Kỹ Thuật Độc Đáo Của Ứng Dụng

1. **Cơ Chế Bắn Gesture Tốc Độ Cao Bằng `dispatchGesture`:**
   - Thay vì dùng cơ chế Accessibility Node Click (phụ thuộc vào AccessibilityNodeInfo của app bên dưới), app xây dựng đường đi tọa độ `Path` và đóng gói thành `GestureDescription.StrokeDescription(path, 0L, 10L)`.
   - Thời gian giữ click (`duration`) được tối ưu xuống **10ms**, cho phép tần số click cực đại đạt tới **50 - 100 clicks/giây** (phụ thuộc OS dispatch latency).
   - Tự động hiển thị cảnh báo nguy hiểm (`warning_time_too_small`) nếu người dùng đặt delay dưới `40ms` để tránh treo máy.

2. **Cơ Chế Chống Phát Hiện (Anti-Detection Jitter):**
   - Khi bật cờ `antiDetection = true`, hàm `getRandomX()` và `getRandomY()` trong `PointView.java` sẽ cộng trừ một khoảng nhiễu ngẫu nhiên (±5px) vào tọa độ click gốc.
   - Điều này giúp vượt qua các bộ lọc bot/auto của một số tựa game và ứng dụng mạng xã hội phát hiện click cùng 1 tọa độ lặp lại.

3. **Cơ Chế Quản Lý Phân Trang Cho Kịch Bản Lớn (Paging Bar):**
   - Khi một kịch bản có nhiều hơn 12 điểm click/swipe (`m() = Math.ceil(size / 12.0)`), thanh điều khiển `Paging Bar` (`C5586p.java`) tự động xuất hiện.
   - Mỗi trang hiển thị tối đa 12 target points, các điểm ngoài trang hiện tại sẽ được ẩn layout (`target.setVisibility(8)`) để giảm tải GPU Overdraw và tránh rối mắt người dùng.

4. **Kiểm Soát Vòng Lặp Bằng Atomic Loop & Thread Interruption:**
   - Vòng lặp bắn click nằm trong `RunnableC5559k.java` được điều khiển bằng `AtomicBoolean f29317o`. Khi người dùng bấm Pause hoặc Stop, luồng nền bị `interrupt()` ngay lập tức, triệt tiêu độ trễ dừng.

5. **Bộ Lọc Cài Đặt (Anti-Piracy Check):**
   - Lớp `AbstractC5528b.java` kiểm tra `getInstallerPackageName()` phải chứa `com.android.vending` hoặc `com.google.android.feedback` và package name phải khớp chính xác. Nếu không khớp (app bị repackage hoặc cài qua sideload lậu), app sẽ tắt tính năng hiển thị quảng cáo để tránh vi phạm chính sách AdMob.
