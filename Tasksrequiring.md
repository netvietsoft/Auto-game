# TASKSREQUIRING.MD — DANH SÁCH THÔNG TIN & SECRET USER CẦN BỔ SUNG
======================================================================
Phiên bản: 2.1 | Quản lý: Agent 0 (Orchestrator)

> [!NOTE]
> Hệ thống hiện tại đã được cấu hình với các **Giá trị Mẫu (Mock / Placeholder Defaults)** an toàn để có thể chạy thử nghiệm, kiểm thử tự động và debug đầy đủ mà không làm gián đoạn tiến độ.
> Khi triển khai Production, User vui lòng cung cấp các giá trị thực tế theo bảng dưới đây.

---

## BẢNG THỐNG KÊ CÁC TÀI NGUYÊN & KEYS CẦN CUNG CẤP

| STT | Phân hệ / Dịch vụ | Tên biến / Khóa cấu hình | Giá trị Demo / Mock hiện tại | Mục đích sử dụng | Mức độ ưu tiên | Trạng thái |
| :---: | :--- | :--- | :--- | :--- | :---: | :---: |
| **1** | **Google Gemini AI** | `GEMINI_API_KEY` | `AIzaSy_MOCK_DEV_KEY_FOR_LOCAL_TESTING` | Gọi Gemini 2.0 Flash VLM phân tích hình ảnh và ra quyết định tự chơi game | `CAO (CRITICAL)` | `Chờ User cấp` |
| **2** | **Firebase** | `google-services.json` / `FIREBASE_API_KEY` | `demo-nextai-autoplay.firebaseapp.com` | Quản lý Crashlytics, Remote Config, Push Notification, User Analytics | `TRUNG BÌNH` | `Chờ User cấp` |
| **3** | **Google AdMob** | `ADMOB_APP_ID` | `ca-app-pub-3940256099942544~3347511713` (Google Test ID) | Hiển thị Banner Ads, Interstitial Ads, Rewarded Ads | `CAO` | `Đang dùng Test ID` |
| **4** | **Google AdMob** | `ADMOB_BANNER_UNIT_ID` | `ca-app-pub-3940256099942544/6300978111` (Google Test ID) | Hiển thị Banner ở đáy màn hình chính | `CAO` | `Đang dùng Test ID` |
| **5** | **Google AdMob** | `ADMOB_INTERSTITIAL_UNIT_ID` | `ca-app-pub-3940256099942544/1033173712` (Google Test ID) | Quảng cáo toàn màn hình khi lưu kịch bản lớn | `TRUNG BÌNH` | `Đang dùng Test ID` |
| **6** | **Google AdMob** | `ADMOB_REWARDED_UNIT_ID` | `ca-app-pub-3940256099942544/5224354917` (Google Test ID) | Mở khóa 30 phút sử dụng AI Agent tự chơi miễn phí | `CAO` | `Đang dùng Test ID` |
| **7** | **Cloudflare R2** | `R2_ACCOUNT_ID` | `demo_r2_acc_id_8719238` | Lưu trữ file media, video replay, backup kịch bản, âm thanh click | `TRUNG BÌNH` | `Chờ User cấp` |
| **8** | **Cloudflare R2** | `R2_ACCESS_KEY_ID` | `demo_r2_key_nextai_user` | Xác thực API ghi và đọc bucket Cloudflare R2 | `TRUNG BÌNH` | `Chờ User cấp` |
| **9** | **Cloudflare R2** | `R2_SECRET_ACCESS_KEY` | `demo_r2_secret_nextaitechnology_secure` | Khóa bí mật Cloudflare S3-compatible | `TRUNG BÌNH` | `Chờ User cấp` |
| **10** | **Cloudflare R2** | `R2_BUCKET_NAME` | `nextai-autoplay-storage` | Tên Bucket lưu trữ tài nguyên | `TRUNG BÌNH` | `Đã đặt chuẩn` |
| **11** | **Google Play Billing** | `GOOGLE_PLAY_LICENSE_KEY` | `MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQ...MOCK` | Xác thực chữ ký in-app purchase trên thiết bị Android | `CAO` | `Chờ User cấp` |
| **12** | **Pricing & Sub** | `PRICE_VIP_MONTHLY` | `$4.99 / tháng` | Gói đăng ký VIP không quảng cáo, mở rộng đa mục tiêu | `HOÀN THÀNH` | `Đã cấu hình` |
| **13** | **Pricing & Sub** | `PRICE_AI_PRO_MONTHLY` | `$14.99 / tháng` | Gói AI Game Agent không giới hạn token VLM | `HOÀN THÀNH` | `Đã cấu hình` |
| **14** | **Pricing & Sub** | `PRICE_LIFETIME` | `$39.99 trọn đời` | Mở khóa vĩnh viễn toàn bộ tính năng | `HOÀN THÀNH` | `Đã cấu hình` |
| **15** | **App Signature** | `release.keystore` / `KEYSTORE_PASSWORD` | `debug.keystore` (Android Standard Debug Key) | Ký ứng dụng APK/AAB để xuất bản lên Google Play Store | `CAO` | `Chờ User cấp khi release` |

---

## HƯỚNG DẪN CẬP NHẬT KEY CHO USER
Khi có các key chính thức, bạn chỉ cần cập nhật vào file:
- **Backend**: `Backend/server/.env` (hoặc cấu hình trực tiếp trên Web CMS tab App Settings).
- **Android**: `apps/android/app/src/main/res/values/strings.xml` hoặc file `local.properties`.
