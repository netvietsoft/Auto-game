# TASK-062 · Chuyển quyền AutoGame và Skydive

Bộ điều phối nằm trong `apps/macos-agent/nextai_macos/poe2_handoff.py`. Mặc định giới hạn 720 phút, mỗi lượt tối đa 30 phút. Bộ điều phối có thể chuyển sớm khi giếng quá thời gian chờ hoặc khi số lệnh không tăng qua nhiều lần cập nhật. AutoGame kết thúc qua luồng lưu và đồng bộ kinh nghiệm hiện có trước khi chuyển. Khi quay lại, tiến trình Skydive phải đã thoát. Lỗi xác nhận khiến bộ điều phối dừng.

## Kết nối Skydive

Cần một chương trình cầu nối đáng tin cậy, được Skydive hỗ trợ, nhận đối số `status`, `start` hoặc `stop`. Chương trình đọc một đối tượng JSON từ stdin và trả một đối tượng JSON qua stdout. Trường `active` phải là boolean phản ánh quyền điều khiển thực tế. Lệnh start nhận `protocol` và `briefing` chứa bài học đã lưu. Lệnh stop phải nhả quyền và thoát ứng dụng Skydive trước khi trả `active=false`. Có thể trả thêm `observations`, một danh sách bản ghi có `state`, `hp_pct` và các cờ `is_dead`, `is_loading`, `is_modal_open`, `is_stuck`. Bộ điều phối lọc trạng thái rồi chưng cất vào sổ tay chung và đồng bộ theo cấu hình Git hiện có.

Trên máy đã kiểm tra, chưa tìm thấy giao diện dòng lệnh hoặc từ điển AppleScript của Skydive. Mở ứng dụng chưa xác nhận được khả năng nhận nhiệm vụ. Chưa có cầu nối Skydive hoạt động được xác minh. Cần triển khai cầu nối qua giao diện chính thức có trên bản cài trước khi chạy toàn bộ.

## Chạy khi đã có cầu nối

```sh
cd apps/macos-agent
.venv/bin/python -B -m nextai_macos.poe2_handoff --sky-bridge /absolute/path/to/bridge --minutes 720 --turn-minutes 30
```

Kiểm thử ngoại tuyến `python -B -m unittest discover -s tests -p test_poe2_handoff.py` không phát phím. Chưa xác minh chuyển lượt trực tiếp với Skydive.
