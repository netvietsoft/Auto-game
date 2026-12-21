# TASK-063 · Điều phối phiên chơi giữa AutoGame và Skydive trên Mac

## Phạm vi

Theo yêu cầu kết nối và chơi tự động trong 12 giờ. Phạm vi files_allowed gồm các mô-đun điều phối, đầu vào, quan sát, Swift và kiểm thử liên quan trong apps/macos-agent, báo cáo này và ghi chú TASK-063 ở gốc. Tôn trọng khóa Docs và .ai. Dùng đúng nhánh hiện tại.

Mục tiêu là xác nhận game nhận lệnh, tách lượt của hai bộ điều khiển và lưu bài học dùng chung. Không giữ ảnh hay văn bản màn hình trong Git. Đảm bảo nhả quyền trước khi đổi lượt, tôn trọng người tiếp quản, F9 và yêu cầu xác minh. Không tiêu ngọc hay mua bán.

## Chạy trên Mac

Mở đúng nhân vật PoE 2, để cửa sổ game 960 × 568 ở trước và không chạy lượt điều khiển khác. Bản này dùng phím tắt Control + Space của ChatGPT trên máy đã kiểm tra. Cần có Swift, quyền Trợ năng và quyền ghi màn hình của macOS. Giao diện Skydive được nhận diện theo đúng ứng dụng, ô Control computer, trạng thái bản nháp và cửa sổ tác vụ. Nếu thay phím tắt, ngôn ngữ hoặc giao diện, cần kiểm tra lại.

Từ thư mục apps/macos-agent chạy lệnh dưới đây để bắt đầu một phiên mới.

```sh
/usr/bin/caffeinate -i -t 43200 .venv/bin/python -B -m nextai_macos.poe2_handoff --minutes 720 --turn-minutes 15
```

Khi không truyền tùy chọn `--sky-bridge`, bộ điều phối biên dịch và dùng trình hỗ trợ Swift trong repo. Đường dẫn cầu nối ngoài của TASK-062 vẫn là tùy chọn. F8 hoặc F9 yêu cầu dừng cả lượt phối hợp. Giới hạn phiên tính theo đồng hồ, gồm tải cảnh và chờ bàn giao.

## Cách chuyển quyền

- AutoGame đọc sổ tay trước lượt. Chỉ chụp đúng cửa sổ PoE, kiểm tra tiến trình và vị trí trước và sau khi chụp. Khi con trỏ đi từ ngoài vào cửa sổ, cho phép đọc lại vị trí cũ trong tối đa 20 ms, giữ nguyên hạn 450 ms và kiểm tra phím dừng.
- Hết lượt, không có lệnh trong 65 giây, nhiều lần tử vong hoặc quá hạn khi đi giếng có thể dẫn đến đổi lượt. Chờ kiểm túi và hồi phục khi đang thao tác. Nhường quyền cho người chơi, mất tiêu điểm hay gặp yêu cầu xác minh sẽ dừng luồng tự động.
- Chỉ mở Skydive khi AutoGame đã nhả phím và hoàn tất lưu kinh nghiệm. Gửi hướng dẫn ngắn từ danh sách chiến thuật cố định, kiểm tra từng đoạn và xác minh trạng thái chạy hai lần. Nếu Return đầu chưa gửi, chỉ thử lại một lần khi bản nháp vẫn khớp toàn bộ. Không tự nhấn nút đồng ý hoặc vượt hạn mức.
- Trong lượt Skydive, bộ quan sát chỉ lấy tín hiệu HUD từ cửa sổ game đã kiểm tra. Bỏ ảnh không có thay đổi và cảnh chết lặp. Dùng nhật ký bổ sung khi màn hình phóng to làm nhận diện chết kém chính xác. Có thể đổi lượt sớm nếu đứng yên, bị hạ 3 lần hoặc vào trại 4 lần.
- Chỉ dừng đúng tiến trình Skydive của lượt đang theo dõi. Sau khi xác nhận Skydive đã thoát, kiểm tra lại game và trả cửa sổ về kích thước ban đầu trước khi nhường cho AutoGame. Không tự mở lại khi có bản nháp khác hoặc không xác minh được quyền.
- Xem `~/Library/Application Support/AutoGame/poe2_click_to_move/hybrid/index.html` và `summary.json`. Dữ liệu từng lượt AutoGame nằm ở `progress/sessions/`. Mỗi lượt có số liệu và trạng thái đồng bộ riêng. Tổng thời gian quan sát có thể thấp hơn thời gian đồng hồ. Mẫu giao tranh không chứng minh đã hạ quái.

## Kiểm chứng ban đầu

Ngày 18/12/2026 đã khôi phục nhân vật ở The Red Vale, mở Skydive từ ChatGPT, xác minh bản nháp đã được gửi, ghi 187 mẫu có 110 mẫu giao tranh và đồng bộ một bài học. Sau đó bộ điều phối nhả Skydive, khôi phục kích thước game từ 1920 × 972 về 960 × 568 và xác nhận AutoGame tiếp tục gửi lệnh. Đây là số liệu của lượt đầu. Kết quả đủ 12 giờ cần đọc ở báo cáo cuối.

Bộ kiểm thử macOS và lõi có 241 ca đạt, 2 ca bỏ qua do thiếu ảnh Diablo IV. Ruff, mypy và biên dịch Swift đều đạt. Khi đọc kết quả cần phân biệt số lệnh, số quan sát có chuyển động và số lần vào khu được game ghi trong nhật ký.

### Kiểm tra khi mất định vị

Lượt AutoGame gặp `localization_UNKNOWN` khi nhân vật đã bị hạ. Sau khi dừng và nhả quyền AutoGame, trình điều phối xác minh lại cùng cửa sổ game và hai ảnh mới. Chỉ cho phép Skydive kiểm tra đường hoặc hồi sinh khi cả hai lần xác nhận nhân vật đang ở khu chiến đấu hoặc có cùng tọa độ nút checkpoint. Giữ dừng khi người chơi tiếp quản, cần xác minh hoặc bằng chứng không khớp. Thử nghiệm trực tiếp đã xác nhận Skydive nhận lượt tiếp theo.

### Nguyên nhân dừng phiên

Lượt Skydive thứ hai kết thúc trước hạn. Cờ dừng cũ không phân biệt F8 hoặc F9 với tín hiệu từ tiến trình. Từ bản vá sau, trường `stop_reason` lưu nguồn đầu tiên của lệnh dừng. Bảng tổng hợp hiển thị mã phím hoặc tín hiệu, tách riêng trường hợp hết giờ. Không suy ngược nguyên nhân khi thiếu dữ liệu ở phiên đã kết thúc.

### Chờ HUD khi mất định vị

Trong một lượt ở The Red Vale, game ghi nhận nhân vật bị hạ, bộ điều phối báo `unverified_scene` và lần đọc sau thấy cùng nút hồi sinh trên hai ảnh. Chưa xác định được chính xác hình ảnh ở thời điểm lỗi. Sau `localization_UNKNOWN`, nếu cảnh chơi thiếu máu hoặc thanh kỹ năng, bộ điều phối có thể chờ tối đa 10 nhịp, mỗi nhịp 0,4 giây trong khoảng 6 giây trước ảnh hợp lệ đầu tiên. Không gửi phím trong lúc chờ. Vẫn cần hai ảnh mới liên tiếp khớp nhau. Dừng nếu có bảng che, cần xác minh, mất tiêu điểm, màn hình chết thiếu nút hoặc người chơi yêu cầu dừng. Không áp dụng khi tự mở lượt Skydive đầu tiên.

### Phím dừng riêng cho một phiên

Mặc định F8 và F9 vẫn dừng phiên. Khi người chơi chọn chỉ dùng F9, truyền `f9_only=True` vào `launch` và dùng trình hỗ trợ Swift biên dịch từ cùng phiên bản. Tùy chọn này áp dụng cho AutoGame, trình điều phối và cầu nối Skydive. F9 vẫn dừng cả phiên. AutoGame vẫn nhường chuột cho người chơi và dừng khi mất tiêu điểm. Mỗi lần khởi chạy mặc định trở về hai phím. Không sửa phím tắt hệ thống hay hồ sơ trò chơi.

### Bảng Skydive mở chậm

Sau khi mở bảng, nếu chưa nhận dạng được giao diện nhưng đúng tiến trình và cửa sổ game vẫn ở vị trí đã kiểm tra, đọc lại trạng thái tối đa bốn lần cách nhau nửa giây. Chỉ gửi nhiệm vụ khi xác nhận ô nhập trống. Dừng khi đổi tiến trình, đổi cửa sổ, có bản nháp hoặc yêu cầu xác nhận.

### Biểu tượng chia sẻ trên thanh tiêu đề macOS

Khi macOS hiển thị biểu tượng chia sẻ, danh sách cửa sổ có thể trả về một lớp 66 × 20 ở vị trí (12, 4) tương đối với cửa sổ game. Bộ quan sát và cầu nối Swift nhận diện tối đa một lớp đúng kích thước, vị trí và cùng tiến trình này. Cả hai vẫn từ chối nếu có cửa sổ lạ ở trước, thiếu cửa sổ game hoặc sai vị trí. Chỉ chụp cửa sổ game chính.

### Theo dõi nhiệm vụ trong lượt Skydive

Sáng 19/12, tại The Red Vale, bảng nhiệm vụ hiện “Collect the last Rune of Power” phía trên “Travel to Mud Burrow”. Bộ đọc toàn màn hình có lúc chỉ đọc được dòng dưới. Trên cửa sổ game rộng 1920, cao 969 đến 972 điểm, bộ quan sát đọc thêm phần bên phải mỗi bốn giây khi thấy nhân vật còn sống. Chỉ hiện mục tiêu The Red Vale đã biết sau hai lượt đọc khớp trong 4 đến 12 giây. Xóa kết quả khi bị hạ, gián đoạn hoặc đổi mục tiêu. Dòng nhiệm vụ không chứng minh đã lấy rune.

Hướng dẫn Skydive khi sổ tay có mục về rune ưu tiên Secrets in the Dark, tìm trụ ở nhánh chưa đi, kiểm tra lại mục tiêu sau hồi sinh và tránh bấm lại cổng trại khi còn bình. Bộ đọc này chỉ dùng cho báo cáo. AutoGame vẫn yêu cầu đúng kích thước 960 × 568 để tự điều khiển.

### Quan sát khi game phản hồi chậm

Ngày 19/12, System Events có lúc trả khung mặc định dù CoreGraphics vẫn xác nhận được cửa sổ PoE 2. Khi Skydive chơi, kiểm tra bằng Trợ năng của macOS với thời gian chờ 50 ms cho mỗi truy vấn chỉ thành công 4 trong 15 lần thử. Một đợt thử tiếp theo ở 250 ms thành công 15 trong 15 lần. Kết quả đo trên máy này có thể thay đổi theo tải của game.

Bộ quan sát dùng Trợ năng trực tiếp với thời gian chờ 250 ms cho từng truy vấn ứng dụng hoặc cửa sổ. Trước và sau khi chụp, đối chiếu tiến trình với CoreGraphics và kiểm tra lại tiêu đề, vị trí, kích thước cùng mã cửa sổ. Khi không đủ thông tin, bỏ mẫu. Bộ phát lệnh vẫn dùng thời gian chờ 50 ms và vẫn từ chối điều khiển khi Skydive đang chạy. Không cộng bù giờ hoặc tự suy ra kinh nghiệm cho khoảng thiếu mẫu.

### The Red Vale, sáng 19/12

Trong khoảng 09:24 đến 09:42, bộ quan sát đọc được năm lần mục tiêu hạ The Rust King, mỗi lần có hai lượt đọc khớp nhau. Sau mỗi lần, nhật ký ghi một lần bị hạ trong vòng hai phút. Không thể quy cả năm lần cho boss chỉ từ thời điểm xuất hiện nhiệm vụ. Ở trận cuối trong khoảng này, thanh máu boss còn khoảng bốn phần năm khi bình máu đã cạn. Nhân vật bị hạ sau đó.

Khi sổ tay có bài về The Rust King, hướng dẫn Skydive nay nhắc chuyển sang dọn nhóm nhỏ ở nhánh khác nếu thua liên tiếp và chỉ thử lại khi đã đầy bình. Sau hồi sinh, đọc lại yêu cầu tại trụ. Chưa xác minh chiến thuật này bằng một trận thắng.

### Bàn giao khi có tín hiệu tiếp quản chuột

Ngày 19/12 lúc 13:06, phiên AutoGame dừng với HUMAN_CONTROL và thiếu lý do dừng trong báo cáo. Không xác định được người hoặc ứng dụng đã làm con trỏ di chuyển. Bản vá ghi lý do operator_mouse_takeover nếu bộ kiểm tra nhận tín hiệu chuột trong vòng lặp hoặc trong lúc rê tới mục tiêu. Trình điều phối lưu tín hiệu này và kết thúc phiên để chờ chỉ dẫn tiếp theo. Tín hiệu chưa chứng minh người dùng đã chủ động di chuột.

Trong phiên này, sau khi Skydive tạm dừng do thông báo hạn mức, game được thu về 960 × 568 để AutoGame tiếp quản. Trong Mud Burrow, AutoGame từng đứng ở hốc đá và không tìm được hướng đi. Sau khi xác minh bằng hình ảnh, đi từng bước Q hướng xuống phải theo nền đá, qua checkpoint và về cửa Clearfell. Sau khi sang Clearfell, nhật ký xác nhận đúng vùng mới, AutoGame trở lại giao tranh. Khi nhận diện hành lang là nước, mở lại đường bằng một bước Q tới nền trống đã quan sát.

### Điều khiển trực tiếp ngày 19/12

Từ 14:13, AutoGame được giữ dừng theo yêu cầu điều khiển trực tiếp. Ở The Red Vale, nhân vật nhiều lần bị hạ khi đi vào vùng có Bloom Serpent và đám quái. Chưa xác nhận lấy Rune of Power hoặc hạ boss. Chuyển sang The Grelwood, dùng Earthquake kết hợp Mace Strike vào nhóm Pack Werewolf đã làm nhóm tại chỗ biến mất và xuất hiện nhãn vật phẩm. Mở rương thấy Smithing Hammer và Changeling Talisman; chưa xác nhận nhặt thành công.

Đã cộng điểm Melee Damage và Brutal, mua Humming Oak Greathammer giá 177 vàng và trang bị, mua Rusted Greathelm giá 30 vàng và trang bị. Chưa xác nhận hiệu quả dài hạn. Trước khi thay vũ khí, cần chừa chỗ trống trong túi để cất món đang dùng. Bảng Game Paused không bảo đảm máu ngừng giảm trong phiên online. Khi quay lại giao tranh, kiểm tra máu và bình trước khi di chuyển tiếp. Không suy ra chiến thắng từ việc thanh máu mục tiêu biến mất.

Lượt cuối đến 15:05 tiếp tục đi giữa The Grelwood và The Red Vale. Ở The Grelwood, mục tiêu Pack Werewolf hiện thanh máu khi trỏ vào nhóm. Sau Earthquake và giữ Mace Strike, nhóm biến mất và xuất hiện nhãn Straw Sandals. Tại The Red Vale, một lượt khác hạ nhóm Maw Demon tại chỗ. Nhiều đường cụt ở vách đá khiến việc đi vòng mất thời gian. Chưa xác nhận Rune of Power, số vàng nhặt được hay chiến thắng boss. AutoGame giữ dừng trong giai đoạn điều khiển trực tiếp.

### Bài học phiên 21/12

Bản tổng hợp từ báo cáo hybrid của phiên 07:05 đến 09:18. Bộ quan sát ghi 5.693 giây, 1.426 khung giao tranh và 9 lần tử vong theo HUD. Nhật ký ghi 14 lần tử vong tại The Red Vale, 42 lần tải The Red Vale và 26 lần tải Clearfell Encampment. Hai nguồn đếm tử vong có thể chồng nhau, không cộng lại. Lượt tải không phải số bản đồ mới.

- The Red Vale gây nhiều lần tử vong. Sau hồi sinh, kiểm tra máu và bình tại trại, đọc lại nhiệm vụ rồi chọn nhánh chưa đi. Thử ưu tiên nhóm nhỏ trước khi quay lại khu nguy hiểm. Cần kiểm chứng hiệu quả qua lượt tiếp theo.
- Theo dõi mục tiêu rune trên bảng nhiệm vụ và trụ đã ghé. Dòng nhiệm vụ chỉ xác nhận mục tiêu, chưa chứng minh đã nhặt rune.
- Khi Skydive trả trạng thái chưa rõ, dừng chuyển quyền và xác minh cửa sổ game. Phiên kết thúc với `sky_unknown`. Khi đổi cửa sổ, kiểm tra kích thước đã hiệu chỉnh trước khi cho AutoGame tiếp quản. Phiên trước cũng từng dừng với `resize_failed`.
- Chưa có số vàng, ngọc hay đồ vào túi được xác nhận trong báo cáo này. Cần đối chiếu túi và nhật ký trước khi ghi thành tích.

### Bài học phiên 21/12, 10:57

Phiên dự kiến 3 giờ dừng lúc 12:25 với `sky_no_progress`. Bộ quan sát ghi 3.433 giây và 907 khung giao tranh. Nhật ký ghi 8 lần tử vong, trong đó 7 tại The Red Vale và 1 chưa xác định vùng. HUD ghi 6 lần, có thể trùng nhật ký. Có 25 lượt tải The Red Vale và 18 lượt tải Clearfell Encampment. Chỉ xác nhận một vùng ngoài trại, chưa xác nhận vùng mới hay hoàn thành nhiệm vụ.

- Ưu tiên tránh lặp chu trình The Red Vale và trại. Sau nhiều lần trở về trại, kiểm tra bình và mục tiêu nhiệm vụ, rồi thử nhánh chưa ghé. Hiệu quả đổi nhánh còn cần kiểm chứng.
- Ghi riêng vùng đã ghé, lượt tải và mục tiêu đã hoàn thành. Khi chưa thấy xác nhận trên giao diện, giữ mục tiêu rune ở trạng thái chưa hoàn thành.
- Nếu Skydive không còn mẫu tiến triển, kiểm tra trạng thái bảng và quyền điều khiển trước khi bàn giao. Phiên này có lượt cuối không ghi được mẫu. AutoGame chưa tiếp quản vì cửa sổ chưa đạt kích thước hiệu chỉnh.
- Chưa xác nhận vàng, ngọc hay đồ vào túi. Không dùng số khung giao tranh làm số quái đã hạ.
