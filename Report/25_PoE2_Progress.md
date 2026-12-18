# TASK-061 · Học từ phiên chơi PoE 2 trên Mac

## Phạm vi và tiêu chí nghiệm thu

Theo yêu cầu nâng cấp toàn diện ngày 18/12/2026, phiên bản này tập trung vào hồ sơ poe2_click_to_move. Các tệp được phép thay đổi (files_allowed) gồm các mô-đun Python và kiểm thử trong apps/macos-agent, tactical_brain.py và kiểm thử liên quan trong apps/windows-agent, báo cáo này và ghi chú tiến độ TASK-061 trong TASK_LOG.md, UPDATETODOS.md, PROJECT_MEMORY.md. Tôn trọng khóa Docs và .ai. Không sửa các thay đổi có sẵn của chủ dự án.

- Dùng kết quả có bằng chứng để điều chỉnh kỹ năng, né đòn, chiến thuật từng boss. Ghi riêng trận chưa rõ kết quả và tránh dùng lệnh chưa thực thi làm bằng chứng.
- Nhớ đường nguy hiểm qua hồi sinh theo bố cục bản đồ, ưu tiên chuỗi nhiệm vụ và lối đi khác nếu gặp thất bại lặp.
- Xác nhận an toàn, về trại qua cổng, dùng Well, đối chiếu máu và xác minh đích quay lại. Dừng khi thiếu bằng chứng hoặc có người tiếp quản.
- Đối chiếu bản đồ, cấp và tử vong từ một nguồn nhật ký trên máy. Thống kê vàng, ngọc, XP và chiến lợi phẩm theo chứng cứ, phân biệt chưa biết, thay đổi ròng và nhặt được. Đánh giá trang bị và kỹ năng theo quyền sẵn có. Hiển thị tiến độ, tốc độ và kết quả trên bảng theo dõi cục bộ.
- Kiểm tra bằng dữ liệu phiên cũ và kiểm thử cách ly. Không gửi phím thật trong thử nghiệm, không mua bán hay tiêu vật phẩm. Chỉ đồng bộ mã, tài liệu và bộ đếm được phép. Kết quả phiên chơi thật tiếp theo phải được xác minh riêng.

## Kết quả đối chiếu ngày 18/12/2026

Đây là mốc so sánh trước nâng cấp. Trong khoảng 12:20:44–15:28:13, có bốn lượt điều khiển với tổng thời gian quan sát ước tính 03:00:06,48. Riêng hai lượt AutoGame cộng lại khoảng 4 phút 4 giây. [Báo cáo phiên trước](24_PoE2_Mac.md) giải thích các khoảng gián đoạn.

| Khu vực | Lượt tải | Lần bị hạ |
| --- | ---: | ---: |
| The Red Vale | 81 | 25 |
| Clearfell Encampment | 55 | 0 |
| The Grelwood | 6 | 1 |
| Clearfell | 5 | 0 |
| Mud Burrow | 1 | 0 |
| Tổng | 148 | 26 |

Nhật ký ghi nhận cấp 7 lên 8 và 4 khu chiến đấu. Cả 4 đã có trong lịch sử. Bộ đếm màn hình chỉ ghi 20 lần bị hạ. Có 130 mẫu ở trạng thái nhặt đồ, chưa đủ để kết luận đã nhận bao nhiêu vàng hay ngọc. Chưa có bằng chứng hạ boss. Khi đối chiếu riêng, hai tệp nhật ký cho cùng kết quả. Mỗi báo cáo chỉ dùng một tệp.

## Thay đổi của TASK-061

- **Chiến đấu.** Chỉ ghi một đòn khi kiểm tra đủ chuỗi sự kiện chuột và phím. Đo mức giảm máu trên thanh boss sau W, R, đánh thường hoặc E rồi đánh. Bỏ mẫu khi mục tiêu, kích thước, máu hoặc thời điểm thiếu nhất quán. Chỉ đổi thứ tự khi có đủ mẫu so sánh và chiêu hợp lệ ở cự ly hiện tại. Tách trận thắng, thua và trận chưa rõ kết quả. Mất thanh boss đơn thuần không xác nhận chiến thắng.
- **Né đòn.** So sánh máu nhân vật sau khi lăn. Khi lùi thẳng liên tiếp mất nhiều máu, có thể thử lăn chéo nếu hướng mới không có mục tiêu gần. Luôn ưu tiên thoát nguy hiểm tức thời. Đọc lại tên trên từng khung giữa các lần OCR toàn ảnh. Có nhận diện riêng Bloom Serpent và Ancient Ezomyte khi tên hiện rõ.
- **Đường đi.** Chỉ đánh dấu hướng dẫn đến tử vong khi khớp được bố cục và bước di chuyển thực đã gửi. Giữ tối đa 32 dấu trên mỗi sơ đồ, giảm hiệu lực theo bước đi. Khi không còn đường phù hợp, dừng để kiểm tra. Dùng bước nhiệm vụ hiện tại cho chuỗi Rune of Power, The Rust King và Kill the Devourer. Đối chiếu hai khung trước khi tương tác với trụ hoặc rune.
- **Hồi phục.** Khi còn dưới 65% máu, bình dưới 12% và đã an toàn ít nhất 3 giây, kiểm tra nút mở cổng, đích đến và Well. Kiểm tra lại máu, bình, cổng và khu ban đầu. Chỉ hỗ trợ giao diện tiếng Anh 960 × 568 đã đo cho The Red Vale, The Grelwood và Mud Burrow. Hai chuyến cách nhau ít nhất 120 giây. Cảnh cổng trong trại từng bị tính nhầm thành giao tranh đã được kiểm tra lại.
- **Kiểm túi.** Tại trại đã xác minh, kể cả sau khi dùng giếng, rê chuột xem XP, mở túi bằng I rồi xem tối đa 18 ô khả dụng. Chỉ đóng túi do chính luồng này mở. Hai lần cách nhau ít nhất 5 phút. Khi đi giếng, giới hạn kiểm túi 30 giây và yêu cầu hai lần xác minh lại cổng sau khi đóng. Tạm chờ nếu hiệu ứng bảng xuất hiện, dừng nếu vẫn có nguy hiểm. So sánh trang bị cùng vị trí, đọc chỉ số phòng thủ, hồi phục và gợi ý cấp kỹ năng khi đủ bằng chứng.
- **An toàn.** Khi phát hiện tiến trình Skydive, kể cả đang ẩn, AutoGame nhường điều khiển. Kiểm tra tiêu điểm, cửa sổ, kích thước, tiến trình và thao tác của người chơi. Giữ giới hạn ảnh 450 ms với đường đi, giếng và kiểm túi. Hủy đích quá hạn và chỉ thử lại trên ảnh mới. Dừng khi cần người xác minh hoặc gặp CAPTCHA. Nhường quyền không tự khởi động lại Skydive.

## Cách sử dụng

Từ thư mục gốc của repo, đối chiếu nhật ký cũ trên máy với thời gian cục bộ. Lệnh này không điều khiển game.

```sh
cd apps/macos-agent
.venv/bin/python -B -m nextai_macos.poe2_progress --from 2026-12-18T12:20:44 --until 2026-12-18T15:28:13 --out "$HOME/Library/Application Support/AutoGame/poe2_click_to_move/audit/2026-12-18"
```

Có thể dùng `--log` để chỉ định một tệp. Để chạy phiên mới từ `apps/macos-agent`, dùng lệnh dưới đây khi Skydive đã thoát. Mặc định khởi động ở chế độ người chơi điều khiển. Chuyển sang đúng cửa sổ game rồi nhấn F8 để bật hoặc nhường quyền, F9 để dừng. Thời lượng giới hạn bao gồm thời gian chờ.

```sh
.venv/bin/python -B -m nextai_macos --mode live --profile poe2_click_to_move --no-backend --fps 6 --max-minutes 180
```

| Tùy chọn | Tác dụng |
| --- | --- |
| `--no-auto-well` | Tắt tự mở cổng đi giếng. |
| `--no-inventory-scan` | Tắt luồng tự mở túi để thống kê. |
| `--dashboard-dir` hoặc `--no-dashboard` | Đổi thư mục báo cáo phiên thật hoặc tắt ghi báo cáo. |
| `--auto-equip` | Cho phép lấp ô phòng thủ còn trống khi đủ bằng chứng. Mặc định tắt. |
| `--upgrade-skill` | Chỉ khi đã được phép, chọn Earthquake hoặc Rolling Slam và thử dùng tối đa một ngọc cấp 2. Mặc định tắt. |
| `--reopen-game` | Cho phép mở lại ứng dụng một lần sau khi xác nhận đã thoát. |
| `--sync-experience` hoặc `--no-sync-experience` | Ghi đè cấu hình Git cục bộ cho một lần chạy. |

## Đọc báo cáo và lưu kinh nghiệm

Thư mục gốc cục bộ là `~/Library/Application Support/AutoGame/poe2_click_to_move/`. Mở `progress/index.html` để xem bảng tự cập nhật mỗi 5 giây khi chạy. Tệp `progress/summary.json` lưu cùng số liệu. Mỗi phiên có quan sát được lưu vào `progress/sessions/` khi kết thúc. Không mở dịch vụ mạng.

- Nhật ký và HUD được hiển thị riêng. Nhật ký phản ánh sự kiện trong khoảng theo dõi, kể cả khi người chơi tiếp quản. Nếu tệp bị thay đổi, phần trùng có thể bị bỏ qua để tránh đếm hai lần. Báo cáo đánh dấu dữ liệu gián đoạn. Tên vùng trước phiên không cấp quyền di chuyển. Khi cần phân biệt nhiều nhân vật, đặt biến cục bộ `AUTOGAME_POE2_CHARACTER`. Nếu không có tên chỉ định, bộ đọc chọn nhân vật đầu tiên có sự kiện hợp lệ và đánh dấu thiếu chắc chắn khi gặp nhân vật khác.
- Dấu gạch dài nghĩa là chưa đủ bằng chứng. Số dư và XP cần hai lần đọc ở hai độ phóng đại khớp nhau. Tốc độ chỉ áp dụng giữa hai mốc cách nhau ít nhất 60 giây. Chênh lệch vàng có thể gồm chi tiêu hoặc thưởng. Chỉ cộng thông báo nhận vàng hoặc ngọc hiện rõ, lặp lại trên hai khung phù hợp. Có thể bỏ sót thông báo nhanh. Số ô ngọc đã xem là một phép đo riêng, không xác nhận số ngọc đã nhặt.
- Thời gian điều khiển ước tính chỉ cộng các khoảng còn quan sát trong 12 giây sau lệnh đã gửi. Thời gian chờ dài và nhường quyền được tách khỏi chỉ số này. Một lệnh đã gửi chưa xác nhận hiệu quả trong game.
- `poe2_routes.json` lưu bố cục và hướng nguy hiểm. `combat_windows.json` giữ tối đa 12 mẫu mỗi cặp mục tiêu và hành động. Hai tệp này chỉ lưu trên máy và được đọc lại trong phiên kế tiếp. Cơ chế Git sau phiên vẫn giới hạn ở bộ đếm HUD và kết quả giao tranh đã lọc. Không đồng bộ ảnh, chat, tên nhân vật, nhật ký gốc, bảng cá nhân, tọa độ hoặc khóa.

## Kiểm chứng và bàn giao

- Bộ kiểm thử macOS có 171 ca đạt, 2 ca bỏ qua do thiếu ảnh Diablo IV. Bộ kiểm thử lõi dùng chung có 42 ca đạt. Ruff và mypy đều đạt trên 22 tệp Python thay đổi. Mô phỏng có kiểm tra mất tiêu điểm, F8, F9, Skydive, ảnh hết hạn, phát lệnh dở dang, nhật ký đổi tệp và trùng sự kiện.
- Phát lại 5 ảnh cũ với đồng hồ mô phỏng cho 4 thao tác đề xuất, 1 lượt dùng giếng, 1 lượt trở lại, 0 mẫu giao tranh giả trong trại. Tối đa khoảng 138 ms cho nhận diện và quyết định ở các khung đề xuất trong lần đo này, chưa gồm thời gian chụp và gửi lệnh.
- Kiểm thử ghép vùng túi và số XP từ ảnh khác trên cùng nền trại để giữ ổn định máu và bình. Hoàn tất một lượt kiểm túi và quay lại, đọc 207 vàng và 15.383 XP trên dữ liệu thử. Một ảnh riêng cho thấy một ô ngọc kỹ năng. Không dùng các số này làm kết quả nhặt đồ của phiên cũ.
- Đã kiểm tra chặn khi Skydive đang chạy trên máy. Nhánh xác nhận đúng cửa sổ PoE phía trước mới được kiểm thử bằng mô phỏng. Chưa gửi lệnh thật hoặc tiêu vật phẩm trong lượt nâng cấp.
- Mục tiêu đề xuất cho phiên thật 3 giờ kế tiếp là tối đa 10 lần bị hạ, tối đa 15 lượt vào trại, ít nhất 2 khu mới và 1 boss có bằng chứng, AutoGame điều khiển ít nhất 150 phút. Cần đối chiếu cả số dư và thông báo nhận đồ. Các mốc này chưa được kiểm chứng sau nâng cấp.
