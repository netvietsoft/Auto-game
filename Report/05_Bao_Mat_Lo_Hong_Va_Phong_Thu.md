# BÁO CÁO 05: PHÂN TÍCH LỖ HỔNG BẢO MẬT, VECTOR TẤN CÔNG & GIẢI PHÁP PHÒNG THỦ
**App Target:** Auto Clicker (`com.truedevelopersstudio.automatictap.autoclicker`)

---

## 1. Bảng Tổng Hợp Lỗ Hổng Bảo Mật Được Phát Hiện

| ID Lỗ Hổng | Tên Lỗ Hổng & Mức Độ | Vị Trí Trong Mã Nguồn | Phương Thức Tấn Công (Attack Vector) | Phương Pháp Phòng Thủ & Khắc Phục |
| :--- | :--- | :--- | :--- | :--- |
| **VULN-01** | **Xác thực Mua hàng Cục bộ Lỏng lẻo (Client-Side IAP Verification)**<br><span style="color:red; font-weight:bold;">CRITICAL</span> | `r2/AbstractC5519f.java`<br>`r2/C5518e.java` | **Tấn công:** Kẻ tấn công can thiệp vào `share_prefs.xml` đổi `paid_premium_upgrade=true` hoặc dùng công cụ như Lucky Patcher / Frida hook trả về kết quả mua thành công mà không cần server xác thực Play Billing token. | **Khắc phục:** Không lưu trạng thái Pro bằng biến Boolean đơn giản trong SharedPreferences. Xác thực `purchaseToken` thông qua **Google Play Developer API trên Backend Server** của riêng bạn và cấp JWT signed license. |
| **VULN-02** | **Lưu trữ Cấu hình Không Mã hóa (Plaintext Storage)**<br><span style="color:orange; font-weight:bold;">HIGH</span> | `o2/C5462g.java`<br>`share_prefs.xml` | **Tấn công:** Dữ liệu kịch bản auto, danh sách tọa độ và cài đặt lưu dưới dạng chuỗi JSON thô trong file XML. Bất kỳ thiết bị root hoặc backup nào cũng có thể trích xuất, sao chép hoặc sửa đổi kịch bản. | **Khắc phục:** Sử dụng `EncryptedSharedPreferences` (thuộc AndroidX Security Library) hoặc mã hóa cơ sở dữ liệu `Room Database` với **SQLCipher (AES-256)**. |
| **VULN-03** | **Kiểm tra Chống Vi phạm Bản quyền Dễ Bị Vượt Qua (Trivial Anti-Piracy Check)**<br><span style="color:orange; font-weight:bold;">HIGH</span> | `s2/AbstractC5528b.java` | **Tấn công:** App chỉ kiểm tra chuỗi `getInstallerPackageName()` và `getPackageName()`. Kẻ bẻ khóa chỉ cần sửa 1 opcode trong Smali (`const/4 v0, 0x1` -> `return-void`) là có thể repackage APK phát tán trên các chợ ứng dụng lậu. | **Khắc phục:** Áp dụng **Play Integrity API** (Google Play Licensing v2) để kiểm tra chứng chỉ chữ ký APK (App Signing Key) và tính toàn vẹn phần cứng thiết bị. |
| **VULN-04** | **Nguy Cơ Lạm Dụng Accessibility Service & Tapjacking**<br><span style="color:red; font-weight:bold;">CRITICAL</span> | `WorkerService.java`<br>`AndroidManifest.xml` | **Tấn công:** Ứng dụng có quyền `BIND_ACCESSIBILITY_SERVICE` cho phép click vào bất kỳ ứng dụng nào khác. Nếu bị malware hoặc mã độc can thiệp, kẻ tấn công có thể lợi dụng service để tự động click chuyển tiền ngân hàng, xác nhận OTP hoặc cấp quyền ngầm. | **Khắc phục:**<br>1. Thêm cơ chế **Safe Zone / Whitelist & Blacklist**: Tự động tạm dừng Accessibility Click khi phát hiện màn hình ứng dụng ngân hàng / ví điện tử / cài đặt hệ thống.<br>2. Bật cờ `FLAG_SECURE` trên các Activity nhạy cảm. |
| **VULN-05** | **Giao thức Mạng Không Mã hóa (Cleartext HTTP Traffic Allowed)**<br><span style="color:gold; font-weight:bold;">MEDIUM</span> | `AndroidManifest.xml`<br>`AbstractC5533g.java` | **Tấn công:** Link chính sách quyền riêng tư sử dụng `http://www.truedevstudio.com` (Port 80 không mã hóa), dễ bị tấn công nghe lén Man-In-The-Middle (MITM) chèn mã độc vào WebView. | **Khắc phục:** Cấu hình `android:cleartextTrafficPermitted="false"` trong `network_security_config.xml` và chuyển toàn bộ liên kết sang HTTPS chuẩn TLS 1.3. |
| **VULN-06** | **Rò rỉ Thông Tin Dự Án Firebase & Khóa API trong strings.xml**<br><span style="color:blue; font-weight:bold;">LOW</span> | `res/values/strings.xml` | **Tấn công:** Toàn bộ `google_api_key`, `google_app_id`, `project_id`, `firebase_database_url` đều để mở trong `strings.xml`. Kẻ xấu có thể spam event làm cạn quota Firebase hoặc làm bẩn dữ liệu Analytics. | **Khắc phục:** Thiết lập chính sách bảo mật **Firebase App Check** (SafetyNet / Play Integrity token) và giới hạn API Key trên Google Cloud Console theo SHA-1 Fingerprint của ứng dụng. |

---

## 2. Kiến Trúc Bảo Mật Khuyến Nghị Cho Phiên Bản Tương Đương (Best-Practice Security Architecture)

```mermaid
graph TD
    UserApp[Ứng dụng Auto Clicker của Bạn] --> EncryptedDB[(Room DB + SQLCipher AES-256)]
    UserApp --> PlayIntegrity[Google Play Integrity API]
    PlayIntegrity --> Server[Backend Verification Server]
    UserApp --> PlayBilling[Google Play Billing v7.1+]
    PlayBilling --> Server
    Server -->|Xác thực Token & Ký License JWT| UserApp
    UserApp --> SafeGuard[Accessibility SafeGuard Engine]
    SafeGuard -->|Phát hiện App Ngân hàng/Cài đặt| AutoPause[Tự động Khóa / Tạm Dừng Gesture]
```
