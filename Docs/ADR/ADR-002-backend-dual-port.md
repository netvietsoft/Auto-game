# ADR-002: DUAL-PORT ARCHITECTURE FOR CLOUD CONTROL PLANE & WEB CMS
======================================================================
**Trạng thái**: APPROVED  
**Ngày quyết định**: 2026-09-12  
**Tác giả**: Agent 1 (Architect) / Agent 2 (Backend)

---

## 1. BỐI CẢNH (CONTEXT)
Yêu cầu hệ thống chỉ định chạy Backend trên Cổng 6000 (`http://localhost:6000/`).
Tuy nhiên, trên các trình duyệt hiện đại (Google Chrome, Microsoft Edge, Mozilla Firefox, Brave), cổng 6000 nằm trong danh mục các cổng bị hạn chế (`ERR_UNSAFE_PORT`) do nguy cơ xung đột dịch vụ X11 (X Window System protocol). Khi người dùng mở `http://localhost:6000/` trên trình duyệt, trình duyệt sẽ chặn hiển thị trang web.

Trong khi đó:
- Ứng dụng Android (qua OkHttp/Retrofit)
- Các công cụ lập trình (cURL, Postman, Node.js scripts)
- Microservices
hoàn toàn kết nối bình thường đến cổng 6000 mà không bị chặn.

---

## 2. QUYẾT ĐỊNH (DECISION)
Triển khai giải pháp **Dual-Port Listener song song** trong cùng một tiến trình Master Server (`Backend/server/src/index.js`):
1. **Port 6000 (API & Mobile Gateway)**:
   - Phục vụ ứng dụng Android Native (`com.NextAI.autoplay.Agent`), script automation, API cURL và Postman.
2. **Port 6001 (Web Admin CMS & Swagger UI)**:
   - Phục vụ người dùng truy cập trực tiếp qua Trình duyệt Web (Chrome, Edge, Firefox, Safari) để quản trị hệ thống, xem bảng dữ liệu và đọc tài liệu Swagger API mà không gặp bất kỳ cảnh báo bảo mật nào.

---

## 3. HỆ QUẢ (CONSEQUENCES)
- **Tích cực**:
  - Đảm bảo 100% yêu cầu kỹ thuật của User về Cổng 6000 cho App/API.
  - Mang lại trải nghiệm mượt mà, tức thì cho Web Admin CMS trên Port 6001.
  - Zero-config: Cả 2 cổng cùng chia sẻ một bộ nhớ, một cơ sở dữ liệu SQLite và cùng một bộ route logic.
- **Tiêu cực**:
  - Cần mở thêm 1 port trong tường lửa khi deploy container production (đã xử lý trong Dockerfile).
