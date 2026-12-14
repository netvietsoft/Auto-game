# BÁO CÁO 02: DANH SÁCH API ENDPOINTS, MẠNG & DOMAIN NGOẠI VI
**App Target:** Auto Clicker (`com.truedevelopersstudio.automatictap.autoclicker`)

---

## 1. Phân Tích Bản Chất Mạng Của Ứng Dụng (Network Architecture)

Qua phân tích toàn bộ mã nguồn Java/Smali và `AndroidManifest.xml`:
> [!IMPORTANT]
> **Ứng dụng KHÔNG CÓ máy chủ Backend/API tùy biến riêng (No Custom REST/GraphQL Backend).**  
> Toàn bộ logic chạy 100% Offline trên thiết bị (Client-Side). Toàn bộ lưu lượng mạng phát sinh từ thiết bị chỉ nhằm mục đích:
> 1. Đồng bộ cờ tính năng & cấu hình quảng cáo từ **Firebase Remote Config**.
> 2. Gửi telemetry, nhật ký sự cố từ **Firebase Analytics & Crashlytics**.
> 3. Tải và phục vụ quảng cáo từ **Google AdMob / ADX Mediation**.
> 4. Xác thực giao dịch mua gói Pro qua **Google Play Billing Service**.
> 5. Điều hướng người dùng đến biểu mẫu đóng góp bản dịch (**Google Forms**) và chính sách quyền riêng tư (**Blogger/Website**).

---

## 2. Bảng Danh Sách Các Endpoint API / Cloud Services Được Gọi

| STT | Endpoint / URL | Giao thức / Port | Chức Năng & Nhiệm Vụ | Dữ Liệu Trao Đổi (Request / Response) | Dùng Sẵn Luôn Được Không? |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1** | `https://firebaseremoteconfig.googleapis.com/v1/projects/auto-clicker-3bb4b/namespaces/firebase:fetch` | HTTPS (Port 443) | **Fetch Remote Config:** Đồng bộ các biến cấu hình động (bật/tắt quảng cáo, ID banner mới, URL update app). | **Req:** Project ID, App Version, Device Locale.<br>**Res:** JSON chứa các key `should_show_banner_ads`, `adaptive_banner_ad_id`, `valid_installer_ids`,... | **Có thể gọi được** nếu dùng kèm Google API Key trong APK, tuy nhiên chỉ trả về cấu hình cờ của đối thủ. |
| **2** | `https://app-measurement.com/a`<br>`https://app-measurement.com/s/d` | HTTPS (Port 443) | **Firebase & Google Analytics Tracking:** Ghi nhận sự kiện người dùng (Bật/tắt chế độ, crash, mở app). | **Req:** Event Names (`SINGLE_MODE_ENABLE`, `MULTI_MODE_ENABLE`, `SERVICE_IS_KILLED`), Device Metrics.<br>**Res:** `204 No Content` / `200 OK`. | **Không có giá trị khai thác** (đây là endpoint gửi log vào tài khoản Google Analytics của đối thủ). |
| **3** | `https://googleads.g.doubleclick.net/pagead/...`<br>`https://pagead2.googlesyndication.com/...` | HTTPS (Port 443) | **Google AdMob Ad Request:** Tải banner quảng cáo và interstitial ads. | **Req:** Ad Unit ID (`ca-app-pub-5918952227228226/...`), Device GAID, Screen DPI.<br>**Res:** Creative HTML/JS, Image URL, Click Tracking URL. | **Chỉ dùng cho AdMob**, nếu đối thủ khóa Ad Unit ID thì sẽ trả về lỗi `No Fill` (Error 3). |
| **4** | `https://docs.google.com/forms/d/e/1FAIpQLSdhGXuE4vM9OkRTUm4iuK3DKuzsj4QwfDdIPeRAR66BkpEqxg/viewform` | HTTPS (Port 443) | **Translation Survey:** Mở Google Form để người dùng tham gia dịch app sang các ngôn ngữ khác. | **Req:** GET Request mở trang Web Google Docs Form.<br>**Res:** Trang HTML khảo sát dịch thuật. | **Truy cập tự do** qua trình duyệt. |
| **5** | `http://www.truedevstudio.com/2025/09/auto-clicker-privacy-policy.html` | HTTP (Port 80) | **Privacy Policy:** Trang chính sách bảo mật bắt buộc của Google Play Console. | **Req:** GET Request mở trang web Blogger.<br>**Res:** HTML trang chính sách quyền riêng tư. | **Truy cập tự do** qua trình duyệt. |
| **6** | `https://play.google.com/store/apps/details?id=com.truedevelopersstudio.automatictap.autoclicker` | HTTPS (Port 443) | **Play Store Deep Link:** Đánh giá ứng dụng hoặc tải bản cập nhật mới. | **Req:** Intent `ACTION_VIEW` gửi sang Play Store App.<br>**Res:** Trang hiển thị ứng dụng trên Google Play Store. | **Truy cập tự do**. |

---

## 3. Bảng Tổng Hợp Domain, IP và Cổng Client Kết Nối Ra Ngoài

| Nhóm Dịch Vụ | Tên Miền (Domain) | Địa chỉ IP (Resolved) | Cổng (Port) | Mục Đích Kết Nối |
| :--- | :--- | :--- | :--- | :--- |
| **Firebase Cloud** | `auto-clicker-3bb4b.firebaseio.com` | IP Dải Anycast Google (`142.250.x.x` / `172.217.x.x`) | `443` (HTTPS) | Firebase Realtime / Project Gateway |
| **Firebase Storage** | `auto-clicker-3bb4b.appspot.com` | Google Cloud Storage IPs | `443` (HTTPS) | Firebase Default Cloud Storage Bucket |
| **Firebase Config** | `firebaseremoteconfig.googleapis.com` | Google APIs IP Pool | `443` (HTTPS) | Lấy cấu hình tham số động |
| **App Measurement** | `app-measurement.com` | Google Analytics IP Pool | `443` (HTTPS) | Nhật ký hành vi người dùng |
| **Quảng Cáo AdMob** | `googleads.g.doubleclick.net`<br>`pagead2.googlesyndication.com` | Google Ads Edge Network | `443` (HTTPS) | Nạp và phân phối banner & interstitial ads |
| **Google Static** | `csi.gstatic.com`<br>`imasdk.googleapis.com` | Google CDN Cache | `443` (HTTPS) | Nạp SDK loader và file đo lường |
| **AppLovin / MAX** | `admob-gmats.uc.r.appspot.com` | Google App Engine | `443` (HTTPS) | Ad Inspector & Mediation Diagnostics |
| **Blogger/Dev Site** | `www.truedevstudio.com` | `216.239.32.21` (Google Blogger) | `80` (HTTP) | Trang tĩnh Privacy Policy của tác giả |
