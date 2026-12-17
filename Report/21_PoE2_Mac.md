# TASK-059 · Dùng chung kinh nghiệm PoE 2 trên Mac

## Trước khi chơi

Từ thư mục gốc AutoGame, chạy trong môi trường Mac của dự án.

```sh
cd apps/macos-agent
.venv/bin/python -B -m nextai_macos.poe2_memory --profile poe2_click_to_move
```

AutoGame nạp sổ tay ngay trước phiên live. Khi người chơi chọn Skydive, người điều phối đọc kết quả trên và chuyển các bài học liên quan vào yêu cầu dành cho Skydive. Công cụ này chỉ đọc và ghi kinh nghiệm ngoại tuyến. Không chạy hai bộ điều khiển cùng lúc. Kiểm tra đúng cửa sổ, mục tiêu nhiệm vụ và phím hiện tại trước khi áp dụng kinh nghiệm cũ.

## Lượt AutoGame ngày 17/12/2026

- Nhật ký phần chơi tiếp từ 14 giờ 41 đến 15 giờ 18 theo giờ Việt Nam có 1.152 mẫu HUD, gồm 454 mẫu phân loại giao tranh và ba mẫu giao tranh có máu từ trên 0 đến 45%. Các con số là số mẫu quan sát, không dùng để tính số trận hay số quái.
- Đã hạ The Bloated Miller, đến Clearfell Encampment, học Molten Forge, giải cứu Varric và tới checkpoint Mud Burrow. Lúc tạm dừng, Warrior cấp 3 có 82/82 máu. Kiểm tra lại nhiệm vụ Treacherous Ground và tìm Devourer trong hang.
- Một lần chết ở Clearfell và hồi sinh tại checkpoint. Ba ảnh chết liên tiếp chỉ tính một lần. Đã loại một màn tải bị nhận nhầm là chết và hiệu chỉnh các mẫu bị nhận nhầm thợ rèn khi có thanh mục tiêu. Chưa có tình huống mất kết nối để xác minh đăng nhập lại.
- Kiểm tra phím trong G. Với bộ phím đã quan sát, Q để đi, chuột trái Mace Strike, phải Raise Shield, W Rolling Slam và E Molten Forge. Nhả chuột khi bị cháy, kiểm tra liều bình 1, né khỏi vùng lửa và đo lại máu. Tránh dùng bình 2 vì tooltip che cầu mana.
- Tám bài học có đối chiếu ảnh trong `apps/windows-agent/playbooks/poe2_campaign_wasd.json` chỉ áp dụng cho `poe2_click_to_move`. Số đếm và cảnh báo từ dấu hiệu HUD ở `apps/windows-agent/playbooks/episodes/poe2_click_to_move.json`. Dữ liệu này thuộc phiên AutoGame.

## Ghi sau mỗi phiên

Trong phiên dùng bộ điều khiển ngoài, thu các quan sát HUD của riêng cửa sổ game thành JSONL bên ngoài Git. Mỗi dòng chứa `state`, `hp_pct` và các cờ boolean `is_dead`, `is_loading`, `is_modal_open`, `is_stuck` nếu quan sát được. Ghi đúng một lần sau khi dừng điều khiển, từ thư mục `apps/macos-agent`.

```sh
.venv/bin/python -B -m nextai_macos.poe2_memory --record "$HUD_JSONL"
.venv/bin/python -B -m nextai_macos.poe2_memory
```

Phiên live của AutoGame đã tự ghi khi đóng vòng lặp. Tránh nhập lại cùng nhật ký. Bằng chứng chưa đủ ngưỡng nằm trong `candidates`. Khi có chiến thuật mới, đối chiếu kết quả thực tế, đưa qua `StagePlaybookStore.propose_lesson`, giới hạn đúng hồ sơ rồi đọc lại bản tóm tắt. Không suy diễn đã thắng từ số khung hình. Kiểm tra diff, chỉ commit bài học đã lọc, mã sửa và kiểm thử liên quan. Để ảnh chụp, nội dung chat và dữ liệu tài khoản ngoài Git.

## Kiểm tra

Ruff và mypy kiểm tra sáu tệp Python. Có 42 kiểm thử Windows và 19 kiểm thử macOS đạt. Hai kiểm thử phát lại Diablo IV thiếu bộ ảnh mẫu. Đã phát lại ngoại tuyến các trạng thái máu thấp, tử vong, màn tải, tạm dừng và túi đồ. Đã kiểm tra lại bản tóm tắt sau khi nhập riêng lượt Skydive.

## Lỗi khởi chạy bộ điều khiển ngoài trên Mac

- Xác định đúng cửa sổ PoE 2 mỗi khi mở lại. Trong lần thử ngày 17/12, có hai cửa sổ cùng tên và cùng kích thước. Mã tiến trình, số cửa sổ và vị trí đều có thể đổi. Sau khi vào lại bằng phiên lưu, đã thấy checkpoint, thanh máu đầy và mục tiêu Find the Devourer and slay it. Khi cửa sổ biến mất, dừng bộ quan sát cũ và xác nhận lại nhân vật trước khi tiếp tục.
- Kiểm tra phần quyền và thông báo hạn mức của Skydive trước khi giao việc. Có thể mở ứng dụng từ ChatGPT. Giữ nguyên ứng dụng bên trong gói ChatGPT khi thêm biểu tượng vào Cài đặt hệ thống.
- Đã thấy văn bản trong ô Skydive dù tiêu điểm bàn phím thuộc game. Khi còn bản nháp, không bấm Return vào cửa sổ game. Xác nhận lệnh đã được nhận và có hành động trong game trước khi tính thời gian. Chỉ di chuyển chuột hay tự đứng yên ở checkpoint cũng chưa chứng minh Skydive đã chơi.
- Bỏ các mẫu khi chờ thiết lập và tạm dừng khỏi số liệu phiên. Không ghi lỗi kẹt đường cho các mẫu này. Tránh chạy thêm bộ điều khiển khác trong lúc chờ Skydive.

## Skydive ngày 17/12/2026 từ 16 giờ 16 phút 30 đến 16 giờ 46 phút 30

- Đã quan sát lệnh được nhận, nhân vật di chuyển và tự hồi sinh. Bộ đo bắt đầu sau khoảng 27 giây. Trong 1.179 mẫu, có 283 mẫu giao tranh, 54 mẫu giao tranh ít máu và 15 mẫu có dấu hiệu kẹt. Bộ đo phát hiện 11 lần chuyển sang màn hình chết và một lần có thể hồi sinh chưa được xác nhận.
- Tại Mud Burrow, Flesh Larva và Mud Simulacrum gây áp lực cả quanh checkpoint. Đã có cảnh báo Out of Flasks. Khi quay ra Clearfell, cửa hang và checkpoint ở gần Waypoint trên bản đồ lần này. Đã về trại rồi ra Clearfell khi máu và bình được nạp lại. Chưa xác minh hạ Devourer hay nhặt món cụ thể.
- Mô tả Molten Forge yêu cầu Strike vào đe. Đã gửi chỉ dẫn sửa cho Skydive, chờ đe rơi một giây rồi đánh Mace Strike vào đe. Dùng Rolling Slam theo hướng nhóm quái. Chưa xác minh hiệu quả bằng sát thương. Earthquake cấp 1 cần chùy, tốn 8 mana, bán kính 1,8 m, có vùng làm chậm rồi nổ sau 4 giây. Chưa thử khắc ngọc.
- Nhật ký tách theo từng khoảng theo dõi không chồng nhau. Trường `sessions` đếm số lượt nhập nhật ký. Phân biệt số mẫu giao tranh, máu thấp và kẹt với số lần tử vong. Tách riêng hồi sinh suy đoán.

## Chuyển từ Skydive sang AutoGame

- Từ 16 giờ 46 phút 30 đến trước khi dừng Skydive lúc khoảng 16 giờ 49 phút, đã thêm 115 mẫu mới. Có 32 mẫu giao tranh, 7 mẫu ít máu khi giao tranh và một lần phát hiện chết. Tổng hai đoạn Skydive có 1.294 mẫu, 315 mẫu giao tranh, 61 mẫu ít máu và 12 lần hiện màn hình chết. Mốc hồi sinh phỏng đoán được giữ riêng.
- Đã về Clearfell Encampment, kiểm tra túi còn 53 vàng, dùng đúng một ngọc cấp 1 để khắc Earthquake. Lắp vào ô trống bảng G, bấm ô R trên thanh phím để chọn kỹ năng, kiểm tra tooltip rồi ra khỏi trại để dùng. Đã thử R ở Clearfell và thấy vùng tròn dưới đất. Chưa dùng quan sát đó để kết luận đã đánh trúng quái.
- Trước khi sửa, hai khung hình Mud Simulacrum ở vị trí khác nhau đều bị gán mục tiêu (499, 238) do thanh trên. Khi phát lại ảnh 960 × 568, bản vá xác định hai điểm (533, 218) và (413, 193) từ thanh nhỏ trên đầu. Chưa xác nhận tỉ lệ trúng. Giữ nguyên giới hạn của hồ sơ khác.
- Đã chạy 42 kiểm thử Windows, 23 kiểm thử Mac. Có 63 kiểm thử đạt, hai bộ ảnh Diablo IV chưa có để phát lại. Ruff và mypy đạt trên sáu tệp Python.

## Kiểm tra lượt AutoGame tại Clearfell từ 16 giờ 58 phút 52 đến 17 giờ 03 phút 58

- Bộ quan sát lưu 318 mẫu, gồm 98 mẫu được gắn nhãn giao tranh. Không gặp màn hình chết. Một số mẫu ở đống gỗ là nhận diện sai. Giữ số liệu thô và không quy đổi sang số trận thắng.
- Tại cầu, đã gửi R rồi E, đánh chuột trái vào vị trí đặt đe sau khoảng 1,3 giây. Tiếp đó dùng W, uống bình 1 khi còn khoảng 61% máu. Thanh Rotten Wolf còn khoảng một phần tư, nhân vật hồi máu và di chuyển tiếp. Không gán riêng sát thương cho một chiêu khi nhiều chiêu cùng tác dụng.
- Lúc đứng gần đống gỗ, vệt sáng màu đỏ gây ra nhiều lần đánh hụt. Bản sửa kiểm tra độ sắc theo chiều dọc ở cả hai cạnh vạch máu. Phát lại trên hai ảnh đống gỗ, không còn mục tiêu. Phát lại hai ảnh Mud Simulacrum vẫn thấy cả hai vị trí cần nhắm.
- AutoGame đã xác định cửa Mud Burrow bằng dấu cam kết hợp với nhãn trên cửa và mục tiêu nhiệm vụ ở Clearfell. Đã xác nhận qua màn tải và thấy nhiệm vụ tìm Devourer. Lượt trong hang được ghi riêng.
