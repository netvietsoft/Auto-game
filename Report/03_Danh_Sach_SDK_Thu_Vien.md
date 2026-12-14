# BÁO CÁO 03: DANH SÁCH SDK, THƯ VIỆN & VỊ TRÍ THAY THẾ / XÓA
**App Target:** Auto Clicker (`com.truedevelopersstudio.automatictap.autoclicker`)

---

## 1. Bảng Thống Kê Các SDK / Thư Viện Bên Ngoài

| **Google Play Billing Client** | `9.1.0` (18/06/2026) | Xử lý mua hàng In-App Purchase gói `premium_upgrade`, hỗ trợ Billing Choice API, Pending Purchases, ProductDetails | `com.android.billingclient.*`<br>`r2.C5518e.java` | **Cập nhật lên 9.1.0**: Bổ sung hỗ trợ Billing Choice (`getBillingChoiceInfoAsync`, `showBillingProgramInformationDialog`) & xử lý mã `BILLING_UNAVAILABLE`. |
| **Google Mobile Ads (AdMob + ADX)** | `23.x+` (Play Services Ads) | Hiển thị Banner Ads, Interstitial Ads, Adaptive Banner | `com.google.android.gms.ads.*`<br>`q2.AbstractC5491a.java` | **Thay thế** bằng Ad Unit ID của bạn hoặc **Xóa bỏ** để có bản Mod hoàn toàn sạch không quảng cáo. |
| **Firebase RemoteConfig** | `21.x+` | Quản lý cờ cấu hình động từ xa (Feature Flags, URL update) | `com.google.firebase.remoteconfig.*`<br>`MainActivity.java` (`f27053O`) | **Xóa bỏ** hoặc thay bằng cấu hình tĩnh nội bộ (Hardcode / Room). |
| **Firebase Analytics & Crashlytics** | `21.x+` | Báo cáo lỗi sập app và hành vi người dùng | `com.google.firebase.analytics.*`<br>`com.google.firebase.crashlytics.*`<br>`s2.AbstractC5531e.java` | **Xóa bỏ** hoặc thay bằng Sentry/Firebase của bạn. |
| **Google Gson** | `2.9.x / 2.10.x` | Chuyển đổi đối tượng `Configuration` & `TargetModel` sang JSON string và ngược lại | `g2.C5305d.java` (Obfuscated Gson)<br>`t2.C5549a.java`<br>`t2.C5558j.java` | **Giữ lại** hoặc thay thế bằng `kotlinx.serialization` hoặc `Moshi`. |
| **AndroidX Core & AppCompat** | `1.6.x` | Cung cấp các View tương thích ngược (`c`, `Toolbar`, `DialogInterfaceC0378b`) | `androidx.appcompat.*`<br>`androidx.core.*` | **Giữ lại** (Cốt lõi Android Native). |
| **AndroidX WorkManager** | `2.9.x` | Quản lý tác vụ chạy nền định kỳ / System Alarm | `androidx.work.*` | **Có thể lược bỏ** nếu không dùng background sync. |
| **AndroidX Startup** | `1.1.x` | Khởi tạo tự động các component khi app khởi động (`InitializationProvider`) | `androidx.startup.*` | **Giữ lại** hoặc khởi tạo thủ công trong `Application.onCreate()`. |
| **AndroidX ProfileInstaller** | `1.3.x` | Tối ưu hóa DEX Ahead-of-Time compilation (AOT / Baseline Profiles) | `androidx.profileinstaller.*` | **Giữ lại** để tăng tốc độ khởi động app. |
| **Google Play Transport (CCT)** | `3.x` | Giao vận log cho Firebase/Google Play Core | `com.google.android.datatransport.*` | Đi kèm Firebase. Xóa cùng Firebase. |

---

## 2. Hướng Dẫn Chi Tiết Vị Trí & Cách Xóa / Thay Thế Từng Khối Mã

### A. Vị Trí Xóa / Bẻ Khóa Quảng Cáo (Remove Ads Completely)
1. **File `r2/AbstractC5519f.java`:**
   - Thay đổi logic hàm `a(Context context)` luôn trả về `true`:
   ```java
   public static boolean a(Context context) {
       f29146a = true;
       return true; // Luôn coi là Pro User
   }
   ```
2. **File `q2/AbstractC5491a.java`:**
   - Xóa bỏ logic khởi tạo `AdView` trong hàm `e(Activity activity, ...)` và thay bằng hàm rỗng.
3. **File `AndroidManifest.xml`:**
   - Xóa `com.google.android.gms.ads.MobileAdsInitProvider` (Dòng 96).
   - Xóa `com.google.android.gms.ads.AdActivity` (Dòng 95).
   - Xóa `meta-data` `com.google.android.gms.ads.APPLICATION_ID` (Dòng 64).

### B. Vị Trí Thay Thế ID Quảng Cáo (Replace Ads Unit IDs)
Nếu bạn muốn tái sử dụng app để kiếm tiền từ tài khoản AdMob của bạn:
1. Mở file `decompiled_apktool/res/values/strings.xml`:
   - Thay `ad_app_id` (Dòng 31): `ca-app-pub-5918952227228226~1928354990` → `ca-app-pub-YOUR_ADMOB_APP_ID`.
   - Thay `adaptive_banner_ad_id` (Dòng 32): `ca-app-pub-5918952227228226/7593441374` → `ca-app-pub-YOUR_BANNER_ID`.
   - Thay `inter_ad_id` (Dòng 156): `ca-app-pub-5918952227228226/6147470096` → `ca-app-pub-YOUR_INTER_ID`.
2. Mở file `decompiled_apktool/res/xml/remote_config_defaults.xml`:
   - Cập nhật các default value tương ứng cho `adaptive_banner_ad_id` và `inter_ad_id`.

### C. Vị Trí Xóa Bỏ Kiểm Tra Bản Quyền / Anti-Piracy Check
1. **File `s2/AbstractC5528b.java`:**
   - App kiểm tra installer:
   ```java
   public static void a(Context context) {
       f29169b = true; // Hardcode true để bỏ qua mọi check package & installer
   }
   ```
