# DOCS/RULES.MD — QUY TẮC PHÁT TRIỂN & CHUẨN MỰC MÃ NGUỒN
======================================================================
Phiên bản: 2.1 | Phạm vi: Toàn bộ dự án NextAI Autoplay Agent

---

## 1. NGUYÊN TẮC CỐT LÕI (CORE PRINCIPLES)
1. **Comment Song Ngữ (Bilingual Code Comments)**:
   - Mọi hàm, phương thức, class, interface, module BẮT BUỘC có chú thích bằng cả tiếng Anh và tiếng Việt (English + Tiếng Việt).
2. **Quy tắc Naming & Brand Identity**:
   - Tên biến, hàm: `camelCase`.
   - Tên class, component, interface: `PascalCase`.
   - Tên file Kotlin: `PascalCase.kt`.
   - Tên file JavaScript/TypeScript: `camelCase.js` / `camelCase.ts`.
   - Thay thế toàn bộ tên gói, class cũ bằng các định danh thương hiệu mới: `NextAI`, `NextAIGlobal`, `NextAIUser`, `NextAITechnology`.
   - Package Name Android: `com.NextAI.autoplay.Agent`.
3. **Thư viện bị cấm (Forbidden / Deprecated Libraries)**:
   - CẤM dùng `moment.js` -> Dùng `dayjs` hoặc `Intl` / `java.time.*`.
   - CẤM dùng `AsyncTask` trong Android -> Dùng Kotlin Coroutines + Flow.
   - CẤM dùng `findViewById` / XML Layouts cũ cho màn hình mới -> Dùng Jetpack Compose 100%.
   - CẤM hardcode credentials, secrets, token trong mã nguồn.

---

## 2. CHUẨN BACKEND & API (NODE.JS & GOLANG)
1. **Framework & Runtimes**:
   - Backend Master: Node.js 24.x LTS sử dụng native `node:sqlite` (`DatabaseSync`).
   - Microservices: Golang (Gorilla/Mux hoặc Gin).
2. **Cấu hình Cổng (Dual-Port Policy)**:
   - Port 6000: Endpoint API, Mobile App, Microservices, cURL.
   - Port 6001: Web Admin CMS Dashboard và Swagger Documentation.
3. **API Contract**:
   - Mọi API trả về response theo chuẩn:
     ```json
     {
       "success": true,
       "data": { ... },
       "message": "Human readable message",
       "timestamp": "ISO-8601"
     }
     ```
   - Error Response:
     ```json
     {
       "success": false,
       "error": {
         "code": "INVALID_PARAMS",
         "message": "Chi tiết lỗi",
         "details": []
       },
       "timestamp": "ISO-8601"
     }
     ```

---

## 3. CHUẨN ANDROID KOTLIN & JETPACK COMPOSE
1. **Clean Architecture**:
   - `data/`: Entity, Room DB, DAO, Repository.
   - `domain/`: UseCase, Math Humanizer, Policy.
   - `service/`: `NextAIAccessibilityService`, `FloatingOverlayService`.
   - `ai/`: `VisionPerceptionEngine`, `GeminiVlmClient`.
   - `ui/`: Compose Components, Screens, Theme (`Color.kt`, `Theme.kt`).
2. **Humanized Gesture Rules**:
   - Mọi thao tác vuốt / click phải qua `GestureHumanizer.kt`.
   - Jitter ngẫu nhiên: $\pm 3\text{px}$ đến $\pm 5\text{px}$.
   - Độ trễ sinh học: Thêm độ lệch ngẫu nhiên $10-30\text{ms}$ giữa các chu kỳ.

---

## 4. QUY TRÌNH DESIGN GATE & HUMAN APPROVAL
- Khi phát hiện thay đổi UI/UX -> Bắt buộc kích hoạt Design Gate.
- CẤM Frontend Agent triển khai code khi chưa có file chấp thuận trong `.ai/design/approved/`.
