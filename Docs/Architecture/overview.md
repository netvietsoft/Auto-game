# KIẾN TRÚC TỔNG THỂ HỆ THỐNG — NEXTAI AUTOPLAY AGENT
======================================================================
Phiên bản: 2.1 | Trạng thái: APPROVED | Quản trị: Agent 1 (Architect)

```mermaid
graph TD
    subgraph Client["Android Native Client (com.NextAI.autoplay.Agent)"]
        UI["Jetpack Compose UI (Theme Material 3)"]
        Room["Local Room Database (nextai_local.db)"]
        ACC["Accessibility Service (dispatchGesture)"]
        HUD["Draggable Floating Overlay HUD"]
        HUMAN["Gesture Humanizer (Bézier + Jitter)"]
        YOLO["Local YOLOv11 Nano + ML Kit OCR"]
        VLM["Gemini 2.0 Flash VLM Client"]
    end

    subgraph Cloud["NextAI Cloud Control Plane (Dual-Port Engine)"]
        P6000["Port 6000: REST API & Mobile Gateway"]
        P6001["Port 6001: Web Admin CMS & Swagger Docs"]
        AUTH["JWT Auth & Device Fingerprint"]
        DB["SQLite Database (node:sqlite Native)"]
        R2["Cloudflare R2 Object Storage"]
        CFG["Remote Config & Script Hub"]
    end

    UI --> Room
    UI --> HUD
    HUD --> ACC
    ACC --> HUMAN
    HUD --> YOLO
    HUD --> VLM
    
    Room <--> P6000
    VLM <--> P6000
    P6000 --> AUTH
    P6000 --> DB
    P6000 --> R2
    P6000 --> CFG
    P6001 --> DB
    P6001 --> R2
```

---

## 1. PHÂN TẦNG KIẾN TRÚC (ARCHITECTURAL LAYERING)
1. **Perception & Decision Layer**:
   - Tầng 1 (Local): YOLOv11 + OCR nhận diện $15-30\text{ms}$ không cần Internet.
   - Tầng 2 (Cloud): Gemini 2.0 Flash VLM phân tích ngữ cảnh chiến thuật toàn diện.
2. **Execution & Humanizer Layer**:
   - Chuyển đổi lệnh click/swipe thành đường cong Bézier 3 điểm, thêm độ lệch Gaussian $\pm 5\text{px}$ và biến thiên thời gian sinh học để chống Anti-Cheat 100%.
3. **Cloud Control Plane Layer**:
   - Quản lý đồng bộ kịch bản, cấp phát hạn mức Token, quản lý thiết bị và phân phối cấu hình bảo mật từ xa.
