# BÁO CÁO 12: THIẾT KẾ KIẾN TRÚC AI AGENT TỰ ĐỘNG CHƠI GAME TRÊN ANDROID
**Chủ đề:** Tích hợp Trí tuệ nhân tạo (AI Agent / Computer Vision / VLM) vào Auto Clicker thế hệ mới  
**Mục tiêu:** Nâng cấp từ Auto Clicker tọa độ cố định thành **AI Gaming Copilot** tự nhận diện màn hình, ra quyết định và tự động chơi game thông minh.

---

## 1. So Sánh: Auto Clicker Truyền Thống vs AI Agent Auto Clicker

| Tiêu Chí So Sánh | Auto Clicker Truyền Thống (Bản Gốc) | AI Agent Auto Clicker (Bản Cải Tiến) |
| :--- | :--- | :--- |
| **Cơ chế xác định vị trí** | **Tọa độ cứng (X, Y cố định)** do người dùng chấm tay trước. | **Thị giác máy tính (AI Computer Vision)** tự quét và tìm mục tiêu theo thời gian thực (Real-time). |
| **Khả năng thích ứng** | **Kém / Bị gãy chuỗi:** Nếu game bị lag, xuất hiện popup quảng cáo, hoặc quái vật di chuyển sang chỗ khác -> Click trượt vào khoảng trống. | **Tự thích ứng 100%:** AI nhận diện được trạng thái game (Đang đánh, Chiến thắng, Bị hạ gục, Nhận quà, Popup) để đổi hành động tương ứng. |
| **Chống Ban / Khóa tài khoản** | Ngẫu nhiên tọa độ sơ sài (±5px) nhưng nhịp điệu click vẫn đều đặn như máy. | **Human-like Behavior AI:** Mô phỏng cử chỉ ngón tay người (đường vuốt cong Bézier, gia tốc tự nhiên, độ trễ biến thiên sinh học). |
| **Khả năng chơi game phức tạp** | Chỉ chơi được game tap đơn giản (Tap Tap, Idle). | Chơi được **Turn-based RPG, Game Nông trại, Match-3 (Candy Crush), Game Thẻ bài, Mini-game Telegram/Web3**. |

---

## 2. Kiến Trúc Hệ Thống AI Agent Auto Clicker (Architecture Blueprint)

```mermaid
flowchart TD
    subgraph PERCEPTION ["1. TẦNG CẢM NHẬN (Perception Layer)"]
        Screen[Màn hình Game Android] --> MediaProj[Android MediaProjection API / ImageReader]
        MediaProj --> FrameBuffer[Frame Buffer 30-60 FPS / Keyframe]
    end

    subgraph COGNITION ["2. TẦNG XỬ LÝ & NÃO BỘ AI (Cognition & Decision Engine)"]
        FrameBuffer --> FastVision[On-Device YOLOv11 / TFLite Vision]
        FrameBuffer --> OCR[Google ML Kit OCR - Đọc Text/Số/HP]
        FastVision --> GameState[Game State Machine: Lobby / Combat / Victory / Popup]
        OCR --> GameState
        
        GameState --> DecisionTree{Độ Phức Tạp Game?}
        DecisionTree -->|Game Tốc Độ Nhanh| FastRule[Rule-based AI Policy / On-device Logic]
        DecisionTree -->|Game Chiến Thuật / Giải Đố| CloudLLM[Gemini 2.0 Flash / Claude 3.5 VLM Agent]
    end

    subgraph ACTUATION ["3. TẦNG HÀNH ĐỘNG (Actuation Layer)"]
        FastRule --> ActionGenerator[Action Generator: Tap / Swipe / Hold]
        CloudLLM --> ActionGenerator
        ActionGenerator --> Humanizer[Humanize Gesture Engine: Bézier Curve + Jitter]
        Humanizer --> AccessService[AccessibilityService.dispatchGesture / Shizuku ADB]
        AccessService --> GameAction[Tác động ngược lại Game]
    end

    GameAction --> Screen
```

---

## 3. Ba Mô Hình Triển Khai AI Agent Thực Chiến

### Mô Hình 1: On-Device Vision Agent (Chạy Offline 100%, 0ms Latency, Miễn Phí)
- **Công nghệ:** **YOLOv8/v11 Nano (TFLite / ONNX Runtime Mobile)** + **Google ML Kit Text Recognition**.
- **Cách hoạt động:**
  1. `MediaProjection` chụp ảnh màn hình mỗi 100ms - 200ms.
  2. Model YOLO chạy trực tiếp trên chip NPU/GPU của điện thoại nhận diện các bounding box (Nút "Chơi Lại", "Kỹ năng 1", "Máu quái", "Rương báu").
  3. ML Kit đọc chữ ("Victory", "Defeat", "Claim", "Confirm").
  4. Lấy tâm của Bounding Box (`centerX, centerY`) và gọi `dispatchGesture()`.
- **Ưu điểm:** Cực nhanh (15-30ms/frame), không tốn tiền API, bảo mật tuyệt đối, hoạt động không cần mạng.

### Mô Hình 2: VLM Cloud Reasoning Agent (Dành cho Game Giải Đố & Chiến Thuật Sâu)
- **Công nghệ:** **Google Gemini 2.0 Flash Multimodal Live API** hoặc **GPT-4o Mini Vision**.
- **Cách hoạt động:**
  1. Khi gặp bàn cờ khó (Candy Crush, Cờ caro, Game thẻ bài Hearthstone/TFT), app gửi ảnh chụp màn hình lên Gemini Flash kèm Prompt:
     ```json
     {
       "role": "system",
       "content": "Bạn là Game AI Agent. Phân tích ảnh bàn cờ và trả về nước đi tối ưu nhất dưới dạng JSON: { action: 'swipe', start: [x1, y1], end: [x2, y2], reason: 'tạo combo 5 viên kẹo' }"
     }
     ```
  2. Ứng dụng nhận phản hồi JSON (trong ~300-500ms) và thực thi cử chỉ vuốt chính xác.
- **Ưu điểm:** Khả năng tư duy chiến thuật đỉnh cao, giải được mọi thế cờ hóc búa.

### Mô Hình 3: State Machine Automation Agent (Tự Động Vượt Màn & Né Quảng Cáo)
- Tự động nhận diện chu kỳ game:
  - **Trạng thái 1: Sảnh chờ (Lobby):** Tìm nút "Start / Battle" -> Click.
  - **Trạng thái 2: Trong trận (Combat):** Tự động spam kỹ năng khi hết hồi chiêu (Cooldown).
  - **Trạng thái 3: Kết thúc trận (End Game):** Nhận diện chữ "Victory" -> Click "Claim Reward" -> Click "Replay".
  - **Trạng thái 4: Popup quảng cáo / Sự kiện:** Nhận diện dấu "✕" (Close icon) ở 4 góc màn hình -> Click tắt popup.

---

## 4. Đoạn Mã Mẫu Triển Khai AI Auto-Game Bằng Kotlin

```kotlin
// AIAgentGameController.kt
class AIAgentGameController(
    private val accessibilityService: AccessibilityService,
    private val yoloDetector: YoloV11Detector
) {

    fun processGameFrame(bitmap: Bitmap) {
        // 1. Nhận diện các vật thể trên màn hình bằng AI Vision
        val detections: List<DetectedObject> = yoloDetector.detect(bitmap)

        // 2. Tìm popup quảng cáo hoặc nút đóng để ưu tiên xử lý
        val closeButton = detections.find { it.label == "close_btn" || it.label == "dialog_x" }
        if (closeButton != null) {
            clickAt(closeButton.boundingBox.centerX(), closeButton.boundingBox.centerY())
            return
        }

        // 3. Xử lý trạng thái chiến thắng / nhận thưởng
        val claimRewardBtn = detections.find { it.label == "claim_reward" || it.label == "victory_replay" }
        if (claimRewardBtn != null) {
            clickAt(claimRewardBtn.boundingBox.centerX(), claimRewardBtn.boundingBox.centerY())
            return
        }

        // 4. Tự động tấn công quái vật gần nhất
        val targetMonster = detections.filter { it.label == "monster" }
            .minByOrNull { it.distanceToPlayer() }
        
        targetMonster?.let {
            clickAt(it.boundingBox.centerX(), it.boundingBox.centerY())
        }
    }

    private fun clickAt(x: Float, y: Float) {
        val path = Path().apply { moveTo(x, y) }
        val stroke = GestureDescription.StrokeDescription(path, 0L, 15L)
        val gesture = GestureDescription.Builder().addStroke(stroke).build()
        accessibilityService.dispatchGesture(gesture, null, null)
    }
}
```

---

## 5. Các Thể Loại Game Tiềm Năng Nhất Để Triển Khai
1. **Game Tap-to-Earn & Mini Apps Telegram (Hamster Kombat, Blum, Notcoin):** Tự động né bom, tự ăn coin, tự nhận combo hàng ngày.
2. **Game Gacha & RPG Auto Farm (Genshin, Raid Shadow Legends, Honkai Star Rail):** Tự động farm phụ bản lặp lại cả đêm, tự dọn kho đồ khi đầy.
3. **Game Match-3 & Puzzle (Candy Crush, Royal Match):** Tự tính toán chuỗi nổ combo dài nhất để vượt màn 3 sao.
4. **Game Mô Phỏng Nông Trại (Hay Day, Township):** Nhận diện chu kỳ lúa/cây chín để tự thu hoạch và gieo hạt lại.

---

## 6. Các Tinh Chỉnh Thực Chiến Cho Bản Sản Phẩm Thương Mại (Production-Ready Refinements)

1. **Quyền Chụp Màn Hình & Chống Nhận Diện (Android Permissions & Anti-Detection):**
   - Tích hợp hỗ trợ **Shizuku / ADB Wireless**: Tự động cấp quyền chụp màn hình `MediaProjection` ngầm mà không làm hiện popup cảnh báo hệ thống làm phiền người dùng.
   - **Anti-Cheat Jitter:** Tạo đường vuốt cong Bézier và độ lệch ngẫu nhiên mô phỏng ngón tay người để game không thể phát hiện bot.

2. **Kiến Trúc Backend Cổng 6000 (Golang API + TypeScript CMS):**
   - **Golang (Port 6000):** Đảm nhiệm Core API Server, WebSocket Session Hub, Sync License và Token Quota.
   - **TypeScript + React/Vite:** Đảm nhiệm Web Admin CMS Dashboard, quản lý người dùng, thiết bị, duyệt kịch bản và tệp đa phương tiện Cloudflare R2.

3. **Hạn Mức AI VLM Cloud (Token Quota & Subscription Tiers):**
   - **Free Tier:** 100% On-Device Vision (YOLO/OCR) + 10 lượt gọi Gemini VLM/ngày.
   - **Pro Tier ($4.99/tháng):** Không giới hạn On-Device + 500 lượt gọi Gemini VLM/tháng.
   - **VIP Gaming Tier ($9.99/tháng):** Không giới hạn On-Device + 2,000 lượt gọi Gemini VLM + Multi-instance PC.

4. **Bảo Mật Kịch Bản Cộng Đồng (Skill Sandbox & Digital Signatures):**
   - Mọi kịch bản (Skill DSL) chỉ được hoạt động trong phạm vi Package Name của Game đã đăng ký.
   - Hệ thống ký số xác thực nguồn gốc kịch bản để ngăn chặn mã độc.

5. **Cơ Chế Hoạt Động Ngoại Tuyến (Offline-First):**
   - Lưu trữ toàn bộ State Machine và Rule Engine vào SQLite/Room DB nội bộ. Khi mất kết nối Internet, AI Agent vẫn tự động chơi game bình thường và đồng bộ log sau khi có mạng trở lại.

