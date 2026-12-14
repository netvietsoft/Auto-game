# BÁO CÁO 07: DANH SÁCH KHÓA BẢO MẬT (KEYS, IDENTIFIERS) & MỨC ĐỘ NHẠY CẢM
**App Target:** Auto Clicker (`com.truedevelopersstudio.automatictap.autoclicker`)

---

## 1. Bảng Kiểm Kê Toàn Bộ Khóa, ID & Token Tìm Thấy Trong Ứng Dụng

| STT | Tên Khóa / Định Danh | Giá Trị Thực Tế Tìm Thấy Trong Code | Vị Trí Lưu Trữ | Mức Độ Nhạy Cảm | Đánh Giá Rủi Ro & Khả Năng Khai Thác |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1** | `google_api_key` | `AIzaSyAMx04ZnDpyJRpoCjShQf__cjGk5hK31VU` | `res/values/strings.xml` | <span style="color:orange; font-weight:bold;">MEDIUM</span> | Khóa định danh ứng dụng Android với Google Cloud / Firebase. Cho phép gọi Firebase Analytics, Crashlytics, RemoteConfig. Nếu không giới hạn SHA-1, có thể bị dùng ké quota. |
| **2** | `google_crash_reporting_api_key` | `AIzaSyAMx04ZnDpyJRpoCjShQf__cjGk5hK31VU` | `res/values/strings.xml` | <span style="color:blue; font-weight:bold;">LOW</span> | Trùng với google_api_key, dùng cho dịch vụ Crash Reporting cũ. |
| **3** | `google_app_id` | `1:350437335410:android:b79bf55f0fdad0d6` | `res/values/strings.xml` | <span style="color:blue; font-weight:bold;">LOW</span> | Định danh duy nhất của Android Client trong Firebase Project. Công khai theo chuẩn Firebase. |
| **4** | `gcm_defaultSenderId` / Project Number | `350437335410` | `res/values/strings.xml` | <span style="color:blue; font-weight:bold;">LOW</span> | Google Cloud Project Number của nhà phát triển. |
| **5** | `default_web_client_id` (OAuth Client ID) | `350437335410-7sdvdbs2vs4oihrd7iiia02bgcej8k0u.apps.googleusercontent.com` | `res/values/strings.xml` | <span style="color:orange; font-weight:bold;">MEDIUM</span> | Client ID OAuth 2.0 Google Sign-In. Không chứa Client Secret. |
| **6** | `firebase_database_url` | `https://auto-clicker-3bb4b.firebaseio.com` | `res/values/strings.xml` | <span style="color:orange; font-weight:bold;">MEDIUM</span> | URL Firebase Realtime Database. Cần kiểm tra Security Rules (nếu rules là `.read: true, .write: true` thì có thể bị đọc/ghi trộm). |
| **7** | `google_storage_bucket` | `auto-clicker-3bb4b.appspot.com` | `res/values/strings.xml` | <span style="color:blue; font-weight:bold;">LOW</span> | Tên bucket Google Cloud Storage mặc định của Firebase. |
| **8** | `ad_app_id` (AdMob App ID) | `ca-app-pub-5918952227228226~1928354990` | `res/values/strings.xml` | <span style="color:blue; font-weight:bold;">LOW</span> | ID tài khoản AdMob của đối thủ. |
| **9** | `banner_ad_id` / `adaptive_banner_ad_id` | `ca-app-pub-5918952227228226/2810191827`<br>`ca-app-pub-5918952227228226/7593441374` | `res/values/strings.xml` | <span style="color:blue; font-weight:bold;">LOW</span> | Ad Unit ID cho Banner quảng cáo. |
| **10** | `inter_ad_id` (Interstitial Ad ID) | `ca-app-pub-5918952227228226/6147470096` | `res/values/strings.xml` | <span style="color:blue; font-weight:bold;">LOW</span> | Ad Unit ID cho Quảng cáo toàn màn hình. |
| **11** | `adx_banner_ad_id` / `adx_inter_ad_id` | `/21617015150/25120620/21813350107`<br>`/21617015150/25120620/21813350332` | `res/values/strings.xml` | <span style="color:blue; font-weight:bold;">LOW</span> | Google Ad Manager (ADX) Ad Unit Paths. |
| **12** | `max_inter_ad_id` | `eeb8bd5497d1f2e7` | `res/xml/remote_config_defaults.xml` | <span style="color:blue; font-weight:bold;">LOW</span> | AppLovin MAX Ad Unit ID. |
| **13** | In-App Purchase Product SKU | `premium_upgrade` | `r2/C5518e.java` (Line 132) | <span style="color:orange; font-weight:bold;">MEDIUM</span> | Mã sản phẩm Google Play Billing để mua gói gỡ quảng cáo Pro. |
| **14** | SharedPreferences Pro State Key | `paid_premium_upgrade` | `r2/AbstractC5519f.java` (Line 14) | <span style="color:red; font-weight:bold;">HIGH</span> | Key lưu trạng thái đã mua Pro trong SharedPreferences. Dễ bị sửa đổi để crack app. |
| **15** | Developer Contact Email | `truedevelopersstudio@gmail.com` | `res/values/strings.xml` | <span style="color:green; font-weight:bold;">PUBLIC</span> | Email nhận feedback người dùng của đối thủ. |

---

## 2. Kết Luận Kiểm Tra Rò Rỉ Private Keys / Secrets

> [!NOTE]
> Trong gói APK decompiled:
> - **KHÔNG tìm thấy** Private Keystore Signing Key (`.jks` / `.keystore`).
> - **KHÔNG tìm thấy** Google Play Service Account JSON (`credentials.json`).
> - **KHÔNG tìm thấy** OpenAI / Claude / Gemini API Secret Key (Do ứng dụng không tích hợp AI).
> - Các API Key tìm thấy thuộc về Firebase Client-side SDK và AdMob Ad Units (các định danh này vốn được thiết kế để nhúng vào client Android).
