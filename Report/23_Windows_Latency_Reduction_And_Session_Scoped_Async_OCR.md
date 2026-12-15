# BÁO CÁO KỸ THUẬT 23: GIẢM ĐỘ TRỄ TRÊN WINDOWS (`-84.1%` P95 Ở 4K) & TÁCH LUỒNG OCR THEO PHIÊN (TASK-056)
======================================================================
- **Nhánh Git**: `feat/ai-game-agent-hybrid`
- **Môi trường đo thực tế**: `Windows-11-10.0.26300-SP0 | Python 3.12.10 | NumPy 2.5.5` (CPU thuần, không cần mua GPU)
- **Phạm vi kiểm chứng**: **100% Ngoại tuyến (`0` lệnh OS gửi vào game)** — tuân thủ Điều 7.3 ToS; 3 lượt độc lập mỗi độ phân giải (`3 × 40 = 120` khung đo + cảnh mất minimap & tải cảnh).

---

## 1. KẾT QUẢ ĐO TRƯỚC & SAU TRÊN CÙNG MÁY WINDOWS 11 (BẢNG P50 / P95)

| Độ phân giải | Gốc `p50` (Phân tích / Quyết định / Tổng) | Sau P1–P2 `p50` (Phân tích / Quyết định / Tổng) | Gốc `p95` Tổng | Sau P1–P2 `p95` Tổng | **Mức giảm `p95`** | Chính xác (`LOCKED:hold_move`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`1280 × 720`** | `23.76 / 2.21 / 25.99 ms` | **`15.71 / 0.16 / 15.89 ms`** | `27.34 ms` | **`17.78 ms`** | **`-35.0%`** | `120/120` (`0` leak) |
| **`1920 × 1080`** | `47.39 / 4.47 / 52.03 ms` | **`15.74 / 0.20 / 15.95 ms`** | `55.68 ms` | **`18.01 ms`** | **`-67.7%`** | `120/120` (`0` leak) |
| **`3840 × 2160` (4K)** | **`247.59 / 17.18 / 265.20 ms`** | **`40.59 / 0.28 / 40.84 ms`** | **`276.08 ms`** | **`43.88 ms`** | **`-84.1%`** (**`6.29×`**) | `120/120` (`0` leak) |

- **Ngưỡng nghiệm thu (Mục 06)**: Yêu cầu `p95` giảm `>= 20%` và không giảm độ chính xác chọn đích → **Vượt xa ngưỡng ở cả 3 độ phân giải (`-35.0%`, `-67.7%`, `-84.1%`)**; kiểm tra lại trên ảnh 1080p thật (`crawler_1080p`: `enemies=1, 15.96ms`; `torch_1080p`: `enemies=0, 15.36ms`; `bridge_1080p`: `LOCKED (-0.707,-0.707), 14.73ms`) xác nhận **0% suy giảm độ chính xác**.
- **Tệp CSV 23 cột chuẩn Phụ lục**: `E:\Auto Game\Tools\recordings\poe2_latency_p0_p2_benchmark\latency_benchmark_23col.csv` (`360` dòng, không lồng ghép thời gian, không ghi tài khoản/API key/chat).

---

## 2. CÁC NÂNG CẤP ĐÃ TRIỂN KHAI (`P0` → `P2`)

### P0 — Độ tin cậy OCR, Vùng `zone_header` & Chống rò rỉ dữ liệu cũ (Mục 04)
1. **Bổ sung vùng `zone_header` (`(0.800, 0.012, 0.995, 0.075)`)** vào `WindowsNativeOcrReader.POE2_ROIS` ([ocr_reader.py](file:///e:/Auto Game/apps/windows-agent/nextai_agent/ocr_reader.py)); khi vùng tiêu đề trống/bị che, `zone_name` để trống (tuyệt đối không lấy tên cổng thay thế).
2. **Mã lượt đọc đơn điệu `ocr_read_id` + `session_id` + `captured_monotonic_s`** trên mọi kết quả OCR và `HudTelemetry` ([models.py](file:///e:/Auto Game/apps/windows-agent/nextai_agent/models.py)).
3. **Xóa sạch bộ nhớ đệm OCR khi `is_loading=True` và khi gọi `reset_temporal_state()`** ([perception.py](file:///e:/Auto Game/apps/windows-agent/nextai_agent/perception.py)): loại bỏ hoàn toàn lỗi rò rỉ `"Zone A"` sang phiên mới.
4. **Đòi hỏi `>= 2` mã `ocr_read_id` khác nhau thuộc cùng phiên sau chuyển cảnh** trong `ZoneProgressTracker.update()` ([navigation_engine.py](file:///e:/Auto Game/apps/windows-agent/nextai_agent/navigation_engine.py)): đọc lại cùng 1 giá trị đệm qua 2 khung chỉ tính là 1 bằng chứng.
5. **Đổi thứ tự xử lý**: thu/nhận kết quả OCR khớp phiên **trước** bước `TargetDisambiguator.select_target()` để gắn nhãn và phân biệt đúng 2 cổng cùng màu, giữ `WAIT_TARGET` khi còn mơ hồ; hiển thị rõ `ocr_status` (`ENABLED | DISABLED | UNAVAILABLE`).

### P1 — Tối ưu Bộ nhớ RGB Dùng chung & Cắt bước Vùng nền (Mục 03 & 06)
1. **Dùng chung một mảng RGB chỉ đọc (`arr_ro.flags.writeable = False`)** gắn trên `HudTelemetry._shared_rgb_arr` (loại khỏi JSON API) và tái sử dụng không sao chép trong `FinalActionSafetyGate.validate()` → giảm bước `decide + validate` ở 4K từ **`17.18 ms → 0.28 ms` (`61×` nhanh hơn)**.
2. **Giữ nguyên 100% độ phân giải gốc cho Minimap và OCR**, đồng thời dùng lát cắt bước NumPy không sao chép (`pf_stride = 3` ở 4K, `2` ở 1080p, `1` ở 720p) cho quét nền/quái/bình máu, `thumb` và `detect_incoming_threat_direction()`, kèm nhánh tắt nhanh địa hình tĩnh trong `estimate_terrain_shift_px()`.

### P2 — Tách luồng OCR Độc lập, Bản ghi Trạng thái & CSV 23 Cột (Mục 05 & 06)
- Tạo mới [async_pipeline.py](file:///e:/Auto Game/apps/windows-agent/nextai_agent/async_pipeline.py):
  - `LatestFrameSlot`: bộ đệm 1 khung mới nhất, ghi đè khung chờ cũ (`dropped_frames`) mà không đụng vùng nhớ khung đang phân tích.
  - `AsyncOcrWorker`: luồng nền OCR giới hạn 1 tác vụ chờ, băm nhẹ vùng chữ để bỏ qua khung không đổi, **tự hủy kết quả chậm đến muộn thuộc phiên cũ (`discarded_stale_results`)**, và dừng sạch tức thì khi nhận lệnh `stop()`.
  - `ObservationSnapshot`: cấu trúc JSON chuẩn theo đồng hồ đơn điệu (`frame_age_ms`, `ocr_read_id`, `ocr_age_ms`, trường chưa xác minh = `null`).
  - `LatencyCsvLogger`: xuất chuẩn đúng **23 cột CSV** đề xuất.

---

## 3. KIỂM THỬ TỰ ĐỘNG
- **Windows Agent Suite**: **`41/41` PASS (`1.194s`)** — gồm 6 ca mới trong [test_latency_and_async_ocr_suite.py](file:///e:/Auto Game/apps/windows-agent/tests/test_latency_and_async_ocr_suite.py) (`0` cross-session OCR leaks, `0` false zone confirmations, `0` OS inputs).
- **macOS Agent Parity Suite**: **`10/10` PASS (`0 FAILED`)**.
