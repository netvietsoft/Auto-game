# BÁO CÁO 09: PHÂN TÍCH PAYMENT WALL, IN-APP PURCHASE & HỆ THỐNG QUẢNG CÁO
**App Target:** Auto Clicker (`com.truedevelopersstudio.automatictap.autoclicker`)

---

## 1. Kịch Bản Kiếm Tiền (Monetization Strategy)

Ứng dụng áp dụng mô hình kiếm tiền kết hợp **Freemium Hybrid (Quảng cáo + Mua gói gỡ quảng cáo vĩnh viễn)**:

```mermaid
graph TD
    User[Người Dùng Mới Mở App] --> CheckPro{Đã Mua Pro Chưa?}
    CheckPro -->|Chưa - Free User| LoadAds[Nạp Banner Ads & Interstitial Ads]
    LoadAds --> ShowRemoveBtn[Hiện Nút 'Remove Ads' Nổi Bật]
    ShowRemoveBtn --> OpenPaywall[Mở PurchaseActivity]
    OpenPaywall --> BuySKU[Thanh toán SKU: premium_upgrade]
    BuySKU -->|Thành công| SetPro[Lưu paid_premium_upgrade=true]
    SetPro --> RemoveAds[Ẩn vĩnh viễn Banner, Interstitial & Hiện Badge Pro]
    CheckPro -->|Đã mua - Pro User| RemoveAds
```

---

## 2. Chi Tiết Gói Mua In-App Purchase (Payment Wall Map)

| Thuộc tính | Chi Tiết Kỹ Thuật |
| :--- | :--- |
| **Loại gói (Product Type)** | `inapp` & `subs` (Hỗ trợ cả In-App Purchase vĩnh viễn và Subscription định kỳ tuần / tháng) |
| **Mã sản phẩm (SKU / Product ID)** | `premium_upgrade`, `weekly_pro_sub`, `monthly_vip_sub`, `lifetime_pro_ai` |
| **Giá niêm yết trên Play Store** | Weekly: **$2.99/tuần**, Monthly: **$9.99/tháng**, Lifetime: **$39.99** một lần |
| **Quyền lợi mở khóa (Entitlements)** | 1. Gỡ bỏ 100% Banner Ads dưới chân màn hình.<br>2. Gỡ bỏ Interstitial Ads khi bấm thoát/bật chế độ.<br>3. Mở khóa toàn bộ AI Perception YOLOv11 & Gemini 2.0 Flash VLM.<br>4. Đồng bộ cấu hình đám mây không giới hạn. |
| **Phiên bản Billing Library** | **Google Play Billing Library v9.1.0 (Phát hành: 18/06/2026)** |
| **Tính năng Billing 9.1.0** | Hỗ trợ **Billing Choice API** (`BillingChoiceInfo`, `getBillingChoiceInfoAsync`, `showBillingProgramInformationDialog`), `PendingPurchasesParams` bắt buộc, `ProductDetails` API, mã lỗi chuẩn `BILLING_UNAVAILABLE` khi Kids mode/offline. |
| **Lớp xử lý thanh toán** | `r2/C5518e.java`, `TabNavigationHelper.java` (Modal Google Play 1-Tap Checkout & Billing Choice Information Dialog). |
| **Lớp lưu trạng thái** | `r2/AbstractC5519f.java` (Lưu `paid_premium_upgrade = true` trong SharedPreferences `share_prefs.xml`). |

---

## 3. Hệ Thống Quảng Cáo & Danh Sách Vị Trí File Cài Đặt

### A. Danh Sách Mã Quảng Cáo (Ad Unit IDs)
- **AdMob App ID:** `ca-app-pub-5918952227228226~1928354990`
- **Adaptive Banner Ad Unit:** `ca-app-pub-5918952227228226/7593441374`
- **Legacy Banner Ad Unit:** `ca-app-pub-5918952227228226/2810191827`
- **Interstitial Ad Unit:** `ca-app-pub-5918952227228226/6147470096`
- **ADX Banner Path:** `/21617015150/25120620/21813350107`
- **ADX Interstitial Path:** `/21617015150/25120620/21813350332`
- **AppLovin MAX Interstitial ID:** `eeb8bd5497d1f2e7`

### B. Danh Sách Tệp Mã Nguồn Cài Đặt & Điều Khiển Quảng Cáo
1. **`decompiled_apktool/res/values/strings.xml`:**
   - Dòng 31: Khai báo `ad_app_id`
   - Dòng 32: Khai báo `adaptive_banner_ad_id`
   - Dòng 45: Khai báo `banner_ad_id`
   - Dòng 156: Khai báo `inter_ad_id`
2. **`decompiled_apktool/res/xml/remote_config_defaults.xml`:**
   - Khai báo các cờ RemoteConfig: `should_show_banner_ads`, `should_show_inter_ads`, `should_reload_ads`, `using_native_ads`.
3. **`decompiled_jadx/sources/q2/AbstractC5491a.java`:**
   - Hàm `e()`: Tính toán kích thước `Adaptive Banner` theo chiều rộng màn hình thiết bị và nhúng vào `FrameLayout adViewContainer`.
   - Hàm `f()`: Gỡ bỏ `adViewContainer` khỏi View hierarchy khi người dùng đã mua Pro hoặc khi activity bị hủy.
4. **`decompiled_jadx/sources/com/truedevelopersstudio/autoclicker/activities/MainActivity.java`:**
   - Dòng 488 - 502: Kiểm tra điều kiện `!AbstractC5519f.a(this) && AbstractC5528b.f29169b` trước khi gọi `AbstractC5491a.e()`.
