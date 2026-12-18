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

## Trong Mud Burrow từ 17 giờ 04 đến 17 giờ 14

- Ba đoạn đã đóng có lần lượt 261, 155 và 4 mẫu. Đã tự hồi sinh tại checkpoint hai lần sau khi cạn bình. Lần tiếp theo mở cổng từ hang khi an toàn. Tới Clearfell Encampment vẫn còn khoảng 55% máu và bình trống. Đã bấm Well, kiểm tra máu và bình, chọn lại cổng Mud Burrow và trở về vị trí cũ. Dùng cổng về thay cho đi lại từ Waypoint ở Clearfell.
- Khi ra khỏi trại ban đầu túi có 53 vàng và 5 Scroll of Wisdom. Nhặt một cuộn ở cạnh cổng trong hang. Kiểm tra lại túi thấy 6 cuộn và 59 vàng. Đã nhìn thấy Leather Vest, Stocky Mitts và Wrapped Quarterstaff. Chưa tính những món này là đã nhặt.
- Phát lại hai ảnh nhãn xanh Wrapped Quarterstaff ở cửa sổ 960 × 568, nhận diện riêng từng vị trí. Thử nghiệm tự động kiểm tra loại ánh sáng trụ và nhãn ở vùng nhiệm vụ. Đã thêm bước đọc kinh nghiệm về nhặt đồ trước khi chơi. 64 kiểm thử đạt, hai kiểm thử Diablo IV thiếu dữ liệu ảnh.
- Các công cụ đứng ngoài dự án dùng để theo dõi cửa sổ và thao tác trong lượt này chỉ phục vụ phiên trên máy hiện tại. Các thay đổi để tái sử dụng trong Git nằm ở bộ nhận diện, lựa chọn chiêu, nạp sổ tay, thống kê và kiểm thử. Mỗi lần khởi động phải xác minh lại cửa sổ, bố cục màn hình và phím.

## Varric và Forest Outpost từ 17 giờ 14 đến 17 giờ 29

- Lượt thám hiểm Mud Burrow có 101 mẫu. Đã mở rương và thấy 11 Supplies. Đã xác minh Stocky Mitts trong túi, đeo vào ô găng trống và kiểm tra chỉ số 15 giáp. Túi lúc đó có 60 vàng và 6 Scroll of Wisdom.
- Gặp Varric phía bắc lửa trại, chọn Forest Outpost. Cửa sổ nhiệm vụ ghi cấp 5, yêu cầu 10 Supplies và 42 sức mạnh. Chọn thẻ quân, bấm ô mặt trận rồi Start Battle khi chỉ số phe mình đổi từ 0 lên 42. Phía địch có 96.
- Trận đầu đến muộn, quân đồng minh đã hết khi nhân vật áp sát. Trận sau vào tiếp ứng ngay, tung Earthquake, đặt đe và đánh, lăn tránh cụm lính. Sau khoảng 77 giây giao tranh vẫn cạn bình và bị hạ. Trước khi chết, thanh sức mạnh địch còn 68. Cả hai lần đều xác nhận màn hình hồi sinh và trở lại bố trí quân. Đã về thị trấn qua nút đóng Battlefield, chọn xác nhận khi thấy câu hỏi trở về. Có thể gặp lại Varric. Chưa hoàn thành A Call to Arms.
- Ghi riêng 362 mẫu từ hai lượt trên, gồm 305 mẫu nhận diện giao tranh và hai lần chết. Mẫu đo nhanh hơn trong trận nên không so số mẫu với thời lượng. Không đếm hai lần một màn hình chết.

## Thay đổi giao diện khi quay lại Mud Burrow

- Cửa sổ chuyển sang nền tiêu đề tối khi chơi. Cùng một ảnh gần đầy máu, bộ đọc cũ báo 64,3%, sau khi sửa báo 95,9%. Không nhập 56 mẫu ở đoạn phát hiện lỗi vì hiệu chuẩn sai. Phát lại ảnh thật với hai giao diện, kiểm tra thanh mục tiêu và kiểm tra vạch máu nhỏ trong trận. Khi chỉ có thanh trên cùng vẫn cần xác minh thân quái trước khi đánh.
- Đã bổ sung ghi chú nhiệm vụ vào phần đọc trước khi bắt đầu. Kiểm thử có 65 ca đạt, hai ca bỏ qua do thiếu dữ liệu Diablo IV. Ruff và mypy đạt trên sáu tệp Python.

## Cách tìm lại ngã rẽ và nhận quái bị che trong Mud Burrow

- Đoạn từ 17 giờ 31 đến 17 giờ 35 có 218 mẫu, một lần chết và hồi sinh. Nhân vật có lúc đi qua đi lại gần Straw Sandals, ra tận lối Clearfell rồi quay về. Nhiều bước di chuyển vẫn có thể là đi lặp. Đoạn tiếp theo từ 17 giờ 36 đến 17 giờ 40 có 267 mẫu, 358 lệnh đi và không thấy màn hình chết. Đã mở được nhánh tây nam qua checkpoint khác. Chưa xác nhận đã nhặt đôi dép.
- Bộ nhận diện so khung bản đồ nhỏ với mốc trong cùng hang bằng tương quan pha. Nạp ảnh RGB 960 × 568 đã chuẩn hóa vào `poe2_map_signature`. Dùng `match_poe2_map(reference, current)` để nhận độ khớp và độ dời nhân vật tính theo pixel bản đồ, chiều dương sang phải và xuống dưới. Ngưỡng thử nghiệm 0,125 và kiểm tra đỉnh thứ hai giúp bỏ kết quả yếu hoặc mơ hồ. Nếu trả về `None`, phải tìm mốc khác. Không dùng một vị trí tuyệt đối cho nhiều lần tạo hang. Không đưa ảnh hay các mốc của riêng phiên này vào Git.
- Có hai ảnh Wretched Rattler ở vách. Trước khi sửa, điểm ước lượng thân nằm ở (582, 267) và (590, 268), độ sáng trung bình quanh đó khoảng 5 trên 255. Sau khi sửa, phát lại cả hai đều không nhắm vào vùng đen. Vẫn giữ đủ ba mục tiêu trên ảnh trận Forest Outpost và hai mục tiêu trên ảnh đường hầm hẹp. Kiểm tra này chỉ loại vùng đen phẳng, không chứng minh mọi đường đánh đều thông.
- Đã chạy 42 kiểm thử Windows và 27 kiểm thử Mac. Có 67 ca đạt, hai ca thiếu dữ liệu Diablo IV. Ruff và mypy đạt.

## Tìm thấy The Devourer và kiểm tra hồi sinh tới 17 giờ 56

- Sau khi qua checkpoint ở nhánh tây đã gặp Flesh Larva. Lượt 182 mẫu có một lần chết. Lượt 41 mẫu kết thúc khi con trỏ rời cửa sổ. Không gửi thêm lệnh trong lúc có thao tác ngoài. Lần quan sát kế tiếp thấy màn hình chết. Sau khi xác nhận PoE 2 ở phía trước, bàn phím và chuột đã ngừng hoạt động, tiếp tục bằng hồi sinh tại checkpoint. Một lần khởi động không thu được mẫu nào đã được loại khỏi thống kê.
- Đoạn 274 mẫu tiếp theo bắt đầu ở màn hình chết đó. Đi về phía tây, vòng lên nhánh mới rồi tìm thấy Vile Nest. Có checkpoint ngay lối vào phía đông bắc. Mục tiêu đã chuyển thành Kill the Devourer. Thấy thanh máu The Devourer còn xấp xỉ 82%. Khi cạn bình, đã thử mở cổng nhưng không thấy nhãn cổng tới thị trấn. Trong khoảng chờ, máu đã giảm từ khoảng 58% xuống 24%. Từ đó chặn thao tác này khi còn nhận ra trận boss.
- Đoạn 176 mẫu tại Vile Nest có hai màn hình chết. AutoGame tự nhấn hồi sinh, so lại vị trí checkpoint trên bản đồ nhỏ, tự tìm được đường trở về đấu trường. Thanh boss đầy lại sau hồi sinh. Ở lần đánh kế tiếp có quan sát xuống khoảng 74% rồi nhân vật bị hạ. Chưa hoàn thành Treacherous Ground.
- Thanh máu trên cùng vẫn tồn tại khi boss ẩn dưới đất. Các vệt xanh vàng và mắt sáng có thể giống nhau. Cần theo dõi cả hướng đổi máu và vùng trống bên cạnh. Không suy ra số đòn trúng hoặc lần hạ boss từ số lệnh đã gửi.
- Sổ tay đã thêm hai bài về Vile Nest và vùng độc. 67 ca kiểm thử đạt, hai ca Diablo IV thiếu dữ liệu. Ruff và mypy đạt.

## Qua cầu ở Clearfell và nhận diện nguy cơ cháy

- Lượt thử tiếp ở Vile Nest có 163 mẫu và hai lần chết. Qua các checkpoint đã mở trên bản đồ Mud Burrow có thể trở về gần cửa Clearfell. Tại đây nhân vật cấp 5, có 106 máu và 64 năng lượng. Wooden Club gây 6–10 sát thương vật lý. Chưa hạ được The Devourer.
- Lượt 484 mẫu ở Clearfell có hai màn hình chết. Có bốn lệnh bấm hồi sinh do nút phản hồi chậm. Chỉ đếm lại sau khi đã thấy nhân vật hồi sinh. Lượt 136 mẫu tiếp theo không ghi nhận chết. Khi biểu tượng cam xuất hiện và máu tụt, đã quan sát dùng bình ở mức 76% rồi lăn né. Lần khác, sau khi dùng E, từ 79% xuống 24%, nhân vật dùng bình và lăn rồi hồi phục. Các phần trăm chỉ là ước lượng từ màn hình.
- Lượt điều khiển 102 mẫu tiếp theo có một lần chết do quái áp sát khi bình cạn và đang thử mở cổng. Hồi sinh cạnh cầu và dùng Q đi dọc cầu. Gặp nhóm Court Guard ở phía bên kia, dùng Earthquake, đánh thường và đi tiếp tới checkpoint thứ hai. Thấy vàng rơi, sau đó thấy nhãn Glass Shank ở gần trại.
- Ở phía đông bắc checkpoint thứ hai, mở rương và kiểm tra túi. Số vàng từ 66 lên 90 và Scroll of Wisdom từ 8 lên 9 qua nhiều lượt. Xác nhận +2 vàng tại rương. Có Leather Vest chưa giám định, Changeling Talisman và hai bình. Giữ giáp hiện tại có 41 Armour, 22 Evasion và cộng 5 Dexterity. Không suy ra mọi thay đổi trong túi đều do một rương.
- AutoGame trên Mac nay kiểm tra hàng hiệu ứng xấu trên khung đã bỏ thanh tiêu đề. Khi biểu tượng cam đi kèm mất máu, tăng ngưỡng hồi máu và ưu tiên lăn ra xa hướng đánh đã đo. Tránh W và E khi có dấu hiệu cháy. 68 ca kiểm thử đạt và hai ca Diablo IV thiếu dữ liệu. Ruff và mypy đạt.

## Đường cụt phía đông Clearfell

- Đoạn 169 mẫu ở trại có dấu hiệu kẹt giữa các đống gỗ và ba thanh máu nhỏ ở cự ly gần. Dừng phát phím ngay khi game mất tiêu điểm. Khi vào lại, màn hình chết được ghi ở đầu đoạn tiếp theo gồm 271 mẫu. Nhân vật hồi sinh rồi đi hết phía đông và dừng khi bình cạn. Lần thử rời khỏi quái và mở cổng sau đó kết thúc bằng một lần chết khác trong 19 mẫu. Cửa sổ game có lúc ẩn thanh máu của quái đang đứng sát người.
- Tại checkpoint bên kia cầu, bản đồ có một đường viền xanh dài ở phía nam. Trước đó viền phía đông đã dịch chuyển theo tầm nhìn và biến mất khi đến vách kín. Thêm `poe2_frontier_heading` cho khung Mac chuẩn hóa. Kiểm tra vị trí nhân vật và đích trước. Khi chưa có ưu tiên nào khác, dùng hướng viền làm gợi ý và vẫn kiểm tra hành lang đi được. Bỏ qua chấm xanh nhỏ, nền xanh rộng và hai viền đối xứng.
- Phát lại ba mẫu liên tiếp thấy hướng lần lượt là bắc, đông bắc rồi đông nam. Mẫu tại vách kín không trả hướng. Kiểm thử có 69 ca đạt và hai ca Diablo IV thiếu dữ liệu. Ruff và mypy đạt.

## Từ Clearfell sang The Grelwood

- Đoạn đi xuống từ trại Court Guard có 77 mẫu. Cửa gần checkpoint ở phía nam ghi Clearfell Encampment. Từ bản đồ checkpoint chọn mốc phía tây bắc, định vị lại rồi chọn điểm xanh ở giữa. Đến cạnh Waypoint và cửa Mud Burrow. Lượt điều khiển 35 mẫu ghi một lần chết khi dừng dọc vách phía bắc và một lần hồi sinh.
- Đoạn 429 mẫu đi theo mốc và tìm viền mới có 555 lệnh di chuyển và không thấy màn hình chết. Qua cầu gỗ thứ hai ở nhánh đông bắc. Gặp thanh boss Beira of the Rotten Pack. Chưa xác nhận hạ boss. Nhìn thấy nhãn The Grelwood trên bản đồ lớn. Đoạn 18 mẫu tiếp theo dùng tương quan bản đồ nhỏ để quay lại đúng checkpoint và xác minh tên cửa trước khi tương tác.
- Đoạn vào The Grelwood có 12 mẫu. Nhiệm vụ Secrets in the Dark chuyển sang tìm bằng chứng về hoạt động của Bá tước. Quái cấp 4, nhân vật cấp 5, túi có 95 vàng và 10 Scroll of Wisdom. Đã mở cổng Clearfell Encampment, đến Well và quay lại đúng The Grelwood. Tooltip cho biết bình có đủ 60 lần tích và mỗi lần uống tốn 10. Chưa chứng minh riêng tác dụng của Well trong chuyến này vì bình đã đầy trước khi vào trại.
- Ghi bảy mẫu hợp lệ cho chuyến đi cổng. Loại một mẫu có tooltip che quả cầu máu và sáu mẫu ở trại bị phân loại nhầm là giao tranh. Khi đổi vùng, bỏ các tọa độ của vùng cũ. Xác nhận nhãn cổng và ánh sáng xanh trước khi vào, đo lại vị trí sau khi di chuyển.

## Una, The Hooded One và bộ chùy hai tay

- Đoạn 393 mẫu tại The Grelwood có một lần chết và hồi sinh. Nhật ký chuyển sang triệu hồi Una. Kế đó 17 mẫu dẫn về gần Waypoint. Trong lượt tương tác có 60 mẫu được dùng sau khi bỏ các đoạn ở thị trấn và khi xem chú thích kỹ năng. Mở cổng giữa lúc quái áp sát có thể bị gián đoạn dù thanh máu quái chưa hiện.
- Từ hướng bắc, vòng qua bên phải thân cây rồi đi xuống đến gần Waypoint. Sau khi triệu hồi Una, cần nói chuyện với cô ấy. Chọn Continue hai lần. Mục tiêu mới của Secrets in the Dark là tìm lối vào Red Vale và lấy Runes of Power từ các Obelisks of Rust.
- Túi có 156 vàng, 10 Scroll of Wisdom. Lúc nhặt Oak Greathammer chưa có khoảng trống 2 × 4. Đã cất bảy món trong Stash tab 1 gồm nỏ, Leather Vest, Changeling Talisman, Glass Shank, hai bình và Hermit Garb. Trở về qua cổng The Grelwood, xác minh đã nhận búa. Trước khi đổi vũ khí, nhân vật cấp 5 có 10.550 / 12.186 kinh nghiệm, thanh tiến độ hiện 67%.
- Bộ I giữ Wooden Club và khiên. Bộ II có Oak Greathammer hai tay với sát thương vật lý 14–25, 1,05 đòn mỗi giây và tăng 38% tích choáng. Chỉ số Armour còn 30%, Evasion 12% và Block 0%. Cần đánh giá khả năng sống sót riêng. Nhấp vào ô đòn thường và kiểm tra Mace Strike II thay vì tự mặc định đã đổi theo khi trang bị.
- Nhịp dùng kỹ năng được điều chỉnh theo chú thích trên màn hình. Khi thấy biểu tượng Mace Strike hai tay, chờ 1,96 giây cho W, 1,35 giây cho E, 1,15 giây cho R và 0,95 giây cho đòn thường. Hồi máu khẩn cấp vẫn có ưu tiên. Bộ thử có 70 ca đạt và hai ca Diablo IV thiếu dữ liệu. Ruff và mypy đạt.

- Kiểm thử lại sau khi đưa các bài mới vào sổ cho thấy hướng dẫn Q, W, R và Forest Outpost đã bị đẩy khỏi bản tóm tắt. Ưu tiên bộ phím và ngưỡng máu đã xác minh, tự đọc thêm các thẻ vùng có trong hồ sơ trước khi chơi. Vẫn giữ giới hạn số bài lấy ra trong mỗi lần ra quyết định. Sau bản sửa, 70 ca đạt, hai ca thiếu dữ liệu Diablo IV. Ruff và mypy đạt.

### The Grelwood và thanh máu địch

- Sau khi đổi chùy, lượt 704 mẫu ghi ba lần chết. Lượt 79 mẫu đến Checkpoint sát The Grim Tangle. Kiểm tra trực tiếp tên cổng trong 18 mẫu kế tiếp và đọc được cấp 6, tiến độ 21% với 13.719 trên 19.324 XP. Mục tiêu vẫn là tìm Red Vale.
- Sau 88 mẫu ở mép rừng, kiểm tra Options → UI → Gameplay. Giao diện hiện Enemies Only. Giữ nguyên tùy chọn, bỏ đoạn xem cài đặt khỏi thống kê chiến đấu. Cờ show_enemy_mini_life_bars riêng lẻ trong tệp cấu hình không đủ để suy ra trạng thái này.
- Trong đoạn 144 mẫu, quái ngắt hai lần mở cổng khi bình đã cạn. Nhân vật chết và hồi sinh ở Checkpoint. Ghi nhận hai lần R còn hướng theo vị trí cũ của quái. Chỉ dùng hướng chuyển động khi vừa mất máu, giới hạn điểm R gần chân. Nếu có ít nhất ba quái sát người, lấy tâm nhóm gần để đặt R, tránh W và E. W, E và đòn thường cần xác nhận lại mục tiêu. Theo dõi riêng hiệu quả sau thay đổi.
- Chạy lại bộ kiểm thử sau khi thêm bài học, 72 ca đạt, hai ca Diablo IV thiếu dữ liệu. Ruff và mypy đạt.

### Hồi bình và trang bị tại The Grelwood

- Lượt 288 mẫu có 38 lệnh dùng kỹ năng. Hai chuyến về trại qua cổng, dùng giếng và trở lại rừng đều ghi nhận khoảng 96% máu và mức bình cao trên chỉ báo hình ảnh. Chuyến cuối bị ngắt khi 19% máu. Vừa mở cổng vừa chịu đòn có thể khiến nhân vật chết trước khi thấy màn hồi sinh. Màn chết và lệnh hồi sinh được ghi ở lượt 18 mẫu tiếp theo. Theo dõi lần thử mở cổng sớm hơn khi bình giảm và còn đủ máu.
- Cấp 6 đạt 39%, tổng cộng 15.038 XP, 206 vàng và 10 Scrolls of Wisdom. Túi có hai đôi Straw Sandals, một Rusted Greathelm chưa nhận dạng và một Leather Buckler. Lượt 12 mẫu sau đó đã đặt một đôi dép vào ô chân trống bằng hai lần bấm trái. Xác nhận trong Character có 118 Life, 14 Energy Shield, 68 Mana, 27% Armour, 12% Evasion và 0% Block khi dùng chùy hai tay. Không tiêu cuộn nhận dạng.
- Khi bảng trang bị đóng, vị trí hình ảnh thế giới dịch ngang. Kiểm tra lại nhãn ở khung mới trước khi tương tác. Nếu chuột bị điều khiển ngoài game, nhả phím và chuột rồi chờ.

### The Brambleghast

- Đã hạ boss tại The Grelwood. Thanh máu giảm từ 98,4% xuống 0,5% rồi biến mất, xuất hiện +61 vàng. Trước khi thắng, nhân vật chết một lần ở lượt đầu và hai lần trong thử nghiệm né đòn tím. Đã nhặt Uncut Skill Gem cấp 2, Rawhide Belt, Broadsword và Hewn Mask. Cấp 6 đạt 50%.
- Thêm nhận diện tên và thân Brambleghast cùng phản ứng lăn khi thấy chớp tím. Kiểm thử trên ảnh lưu nhận thân ở 49/52 ảnh giao tranh, không nhận nhầm trên 139 ảnh đối chứng. Bản vá có 73 ca đạt, 2 ca thiếu dữ liệu.
- Chưa tìm được Red Vale. Lượt tự động cuối dừng tại menu sau ba lần hồi sinh. Phiên có các khoảng gián đoạn để kiểm tra và sửa lỗi.

### Đối chiếu phiên ngày 17–18/12/2026

- Sau khi dừng bộ điều khiển tự động tại menu, đã tiếp tục bằng lệnh tương tác ở checkpoint phía đông nam. Đã nhập 34 mẫu cuối của lượt này một lần. Mở thùng Supplies thấy +14 vật tư, hai rương bên cạnh có đồ rơi. Chưa xác nhận nhận hết đồ vào túi.
- Theo giờ Việt Nam, phiên bắt đầu lúc 16 giờ 16 phút 30 ngày 17/12. Lệnh bấm cuối ghi lúc 20 giờ 10 phút 23, mẫu HUD cuối lúc 20 giờ 10 phút 27. Tiến trình chờ lệnh đến 08 giờ 16 phút 30 ngày 18/12. Không tính khoảng chờ đó là thời gian chơi. Không xác nhận trạng thái game sau mẫu cuối.
- Sổ tích lũy có 49 lượt nhập và 9.768 mẫu. Trừ 1.152 mẫu và một lần chết từ trước mốc bắt đầu, còn 8.616 mẫu và 41 lần chết đã ghi nhận trong phiên này. Một trường hợp có thể hồi sinh được tách riêng.
- Bản bàn giao cho hồ sơ click-to-move đã bổ sung The Brambleghast, New Recruits và thùng Supplies. Kiểm tra lại hướng dẫn Mud Burrow và Molten Forge khi có nhiều bài cùng vùng. Giới hạn bài đọc trong một lần quyết định vẫn giữ nguyên. Có 74 kiểm thử đạt, hai kiểm thử Diablo IV thiếu dữ liệu. Ruff và mypy đạt.
