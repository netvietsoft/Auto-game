# TASK-060 · AutoGame trên Mac

## Quyết định kỹ thuật về OCR

Ảnh đã che chat của PoE 2 cỡ 960 × 568 chứa chữ nhiệm vụ nhỏ. Trên máy thử, Apple Vision chế độ chính xác gặp lỗi, chế độ nhanh đọc sai Red Vale và tên vật phẩm. Tesseract 5 qua tesserocr 2.12.0 và dữ liệu tiếng Anh tessdata_fast 4.1.0 nhận ra hai tên vùng và nhãn viên ngọc cấp 2. Vì vậy dùng OCR cục bộ tùy chọn cho hồ sơ poe2_click_to_move. Tách dữ liệu nhận dạng khỏi Git và khỏi API. Khi chưa có bộ đọc, các bước cần xác nhận bằng chữ phải chờ. Phụ thuộc chỉ cài vào môi trường ảo của AutoGame. Để quay về cách chạy cũ, tắt phần điều phối mới bằng tùy chọn dòng lệnh ghi dưới đây.

## Cách chạy

Dùng cửa sổ trò chơi tiếng Anh 960 × 568 trên macOS và cấu hình chuột đã hiệu chỉnh. Trong thư mục `apps/macos-agent`, đọc kinh nghiệm rồi khởi động bộ điều khiển bằng hai lệnh sau.

```sh
.venv/bin/python -m nextai_macos.poe2_memory
.venv/bin/python -m nextai_macos --mode live --profile poe2_click_to_move --fps 6 --max-minutes 30
```

Chuyển sang cửa sổ game rồi nhấn F8 để bắt đầu hoặc trả quyền điều khiển cho người chơi. F9 kết thúc phiên. Dùng `--start-active` nếu muốn bắt đầu ngay. Đổi giới hạn thành `--max-minutes 960` cho tối đa 16 giờ. Giới hạn tính cả thời gian chờ. Chỉ số `campaign.inputs`, `campaign.observed_seconds`, `last_frame_s` và `inactive_tail_s` trong báo cáo giúp phân biệt thời gian có quan sát, lệnh đã gửi và thời gian chờ cuối phiên. Một lệnh đã gửi chưa chứng minh nhân vật đã làm được việc đó.

Bộ điều phối này dùng hình chụp cửa sổ và OCR trên máy. Dùng `--no-campaign` để trở về luồng cũ. Chế độ `--mode replay --frames-dir <thư-mục-ảnh>` mô phỏng quyết định và không gửi sự kiện hệ điều hành, ghi kết quả vào sổ thật hay tự đồng bộ.

## Các hành vi và giới hạn

- **Đường đi.** Đối chiếu dịch chuyển trên bản đồ nhỏ, ghi ô đã tới, mốc địa hình và cổng theo từng bố cục. Hạ ưu tiên hướng đi lặp lại hoặc không tạo dịch chuyển. Giữ tối đa 24 sơ đồ trong `~/Library/Application Support/AutoGame/poe2_click_to_move/poe2_routes.json`. Dữ liệu vị trí chỉ ở máy này. Khi mất mốc, đợi định vị lại.
- **Nhiệm vụ.** Đọc dòng yêu cầu di chuyển và đối chiếu nhãn cổng gần nhân vật ít nhất hai lần trước khi bấm. Ưu tiên một mục tiêu đang có bằng `--quest-destination "Red Vale"`. Các tên hỗ trợ gồm Red Vale, Vile Nest, Grelwood, Grim Tangle, Mud Burrow, Clearfell Encampment và Clearfell. Chỉ nhặt nhãn vật phẩm đã ổn định, tách khỏi cổng. Chưa xử lý mọi dạng nhiệm vụ hội thoại.
- **Chiến đấu.** Đọc tên hoặc dấu hiệu thanh máu của Brambleghast, Devourer, Beira và Bloated Miller. Theo dõi riêng các nhóm quái. Chỉ đánh khi có mục tiêu hoặc tín hiệu đòn tới phù hợp. Dùng phím tấn công đã xác minh, chú ý tầm đánh, thời gian hồi, mana và giới hạn máu. Học ưu tiên kỹ năng, hạn chế lao vào khi bị phản đòn và né sớm hơn sau các lần thua kèm mất máu mạnh. Các thống kê thể hiện mối liên hệ, chưa chứng minh nguyên nhân.
- **Học sau trận.** Khi có đủ bằng chứng, ghi thống kê ngay vào `apps/windows-agent/playbooks/episodes/poe2_fights.json`. Cần thấy phần thưởng mới sau giao tranh và thanh máu cạn đối với boss. Chỉ tính thua khi thấy chết trong trận đã theo dõi. Mất dấu, chuyển vùng hoặc ngắt điều khiển được tính riêng. Phiên sau đọc lại thống kê. Khi kết thúc phiên, cập nhật thêm `poe2_click_to_move.json` trong cùng thư mục.
- **Trang bị.** Thêm `--auto-equip` để tự mở túi khi nhận ra trại an toàn hoặc kiểm tra túi đã mở. Xếp hạng các món đọc được theo tổng chỉ số phòng thủ, riêng đai theo hồi phục từ bình. Chỉ thử đeo vào ô mũ, găng, giày, đai còn trống. Kiểm tra lại ô nguồn, đích và mô tả sau khi đeo. Khi dừng giữa thao tác, kiểm tra vật phẩm đang cầm trước khi tiếp tục.
- **Kỹ năng.** `--upgrade-skill Earthquake` hoặc `--upgrade-skill "Rolling Slam"` cho phép thử dùng một viên ngọc cấp 2 để nâng đúng chiêu đang có từ cấp 1 lên cấp 2. Lệnh này có thể tiêu ngọc. Giới hạn một lần thử mỗi phiên. Cần đọc lại đúng cấp mới để ghi nhận thành công.
- **Khôi phục.** Kiểm tra nút hồi sinh tại checkpoint, giới hạn ba lần liên tiếp. Khi mất kết nối, xác nhận hai lượt đọc nút rồi thử lại có giãn cách. Chỉ sử dụng phiên đăng nhập có sẵn. Nếu xuất hiện chọn nhân vật, cần đặt biến môi trường cục bộ `AUTOGAME_POE2_CHARACTER` và thấy nhãn Selected trùng khớp. Không ghi tên vào repo. Dừng khi cần mật khẩu, xác minh, không xác định được nhân vật hoặc hết lượt thử. Chờ ba lượt quan sát HUD hợp lệ sau khi trở lại.
- **Treo hoặc thoát ứng dụng.** Tạm ngừng lệnh khi hình đứng 12 giây. Nếu hình thay đổi, tiếp tục theo trạng thái mới. Nhường điều khiển khi hình đứng 60 giây hoặc tải quá 90 giây. Không ép tắt tiến trình. Tùy chọn `--reopen-game` chỉ áp dụng lúc chơi thật, cho phép mở lại ứng dụng Mac gốc ở `/Applications/Path of Exile 2.app` một lần sau khi đã thấy cửa sổ game và xác nhận tiến trình biến mất liên tục. Chuyển sang ứng dụng khác không đủ để mở lại game.

## Đồng bộ kinh nghiệm

Tùy chọn Git cục bộ `autogame.syncExperience` bật đồng bộ sau khi kết thúc một phiên có dữ liệu, hoặc nhập quan sát bằng `poe2_memory --record`. Có thể dùng `--sync-experience` hoặc `--no-sync-experience` để ghi đè cho một lần chơi. Trên bản sao khác, cần cấu hình deploy key riêng của repo, khóa máy chủ GitHub đã xác minh và kích hoạt bằng `git config --local autogame.syncExperience true`. Xem tên tệp cục bộ tại `poe2_sync.py`. Không chép khóa vào dự án.

Bộ đồng bộ chỉ nhận hai tệp JSON trên, kiểm tra trường, mẫu bài học, bộ đếm, lịch sử chờ đẩy, tác giả, nhánh `feat/ai-game-agent-hybrid` và đích `netvietsoft/Auto-game`. Chặn khi có tệp đã stage, dữ liệu lạ hoặc lịch sử chưa đẩy thuộc công việc khác. Không gửi ảnh, chữ OCR, trò chuyện, sơ đồ đường đi hay báo cáo phiên. Không ép ghi đè nhánh. Khi mất mạng sau khi commit, chạy lại lệnh dưới đây khi kết nối phục hồi.

```sh
.venv/bin/python -m nextai_macos.poe2_memory --sync-only
```

`current` nghĩa là hai đầu trùng nhau. `published` nghĩa là đã đẩy và xác nhận mã commit. Nếu nhận `blocked`, kiểm tra `reason` và giữ nguyên thay đổi chưa đồng bộ.

## Cài lại OCR khi tạo môi trường ảo mới

Chạy trong `apps/macos-agent` bằng môi trường Python của ứng dụng. Bản đã kiểm tra trên Mac dùng Python 3.9 và wheel arm64.

```sh
set -e
.venv/bin/python -m pip install --only-binary=:all: tesserocr==2.12.0
mkdir -p .venv/share/tessdata
curl -fsSL https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0/eng.traineddata -o .venv/share/tessdata/eng.traineddata.part
echo '7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2  .venv/share/tessdata/eng.traineddata.part' | shasum -a 256 -c -
mv .venv/share/tessdata/eng.traineddata.part .venv/share/tessdata/eng.traineddata
```

## Kiểm chứng

Chạy hai bộ kiểm thử từ thư mục gốc dự án.

```sh
apps/macos-agent/.venv/bin/python -B -m unittest discover -s apps/macos-agent/tests
apps/macos-agent/.venv/bin/python -B -m unittest discover -s apps/windows-agent/tests
```

Đã thử ngoại tuyến bằng ảnh cũ, tín hiệu mô phỏng và kho Git tạm. Phát lại ảnh kiểm tra được cách chọn cổng Grelwood, bỏ qua Grim Tangle khi tìm Red Vale, đọc kết quả trận Brambleghast và kiểm tra đồ. Chưa xác nhận nâng ngọc thành công trong game hay đăng nhập lại trên máy chủ sau sự cố.

## Kiểm thử phối hợp trên Mac ngày 18/12/2026

Mục tiêu là đo ba giờ chơi thực tế với hồ sơ `poe2_click_to_move`. Mỗi thời điểm chỉ có một bộ điều khiển phát lệnh. AutoGame đọc chỉ số trên cửa sổ game cả khi Skydive cầm phím.

| Lượt | Thời gian ghi nhận (giờ, phút, giây) | Kết quả quan sát |
| --- | ---: | --- |
| Skydive lần đầu | 02:50:48,69 | Khám phá The Red Vale, giao chiến với The Rust King, ghi nhận cả mục tiêu Kill the Devourer. |
| AutoGame trước khi hồi máu | 00:01:40,86 | Hồi sinh khi tiếp quản, đi 33 bước theo bản đồ, cạn bình và chờ ở mức 26% máu. |
| AutoGame sau khi hồi máu | 00:02:23,11 | Đi 44 bước, có 4 lần bị hạ rồi hồi sinh trong khu vực có Bloom Serpent. |
| Skydive lượt cuối | 00:05:13,82 | Kết thúc với Game Paused khi đang giao chiến với The Rust King ở The Red Vale. |
| **Tổng** | **03:00:06,48** | Có 4 lượt điều khiển. Thời lượng được ước tính từ các mẫu quan sát. |

### Đối chiếu sau phiên với nhật ký PoE 2

| Chỉ số | Kết quả đã kiểm tra |
| --- | --- |
| Cấp nhân vật | Từ cấp 7 lên cấp 8 tại The Red Vale. Chưa đo được số điểm kinh nghiệm tăng thêm. |
| Khu chiến đấu | 4 khu gồm The Red Vale, The Grelwood, Clearfell và Mud Burrow. Cả bốn đã xuất hiện trong nhật ký trước phiên. |
| Khu trại | Clearfell Encampment. Có 55 lượt chuyển vào trại, cho thấy việc đi lại lặp nhiều. |
| Tử vong | Game ghi 26 lần cho cùng nhân vật, gồm 25 lần ở The Red Vale và 1 lần ở The Grelwood. Bộ đếm màn hình ghi 20 lần, thiếu 6 lần. |
| Vàng và ngọc nhặt được | Chưa xác định. Có 130 mẫu ở trạng thái LOOT. Một món có thể xuất hiện nhiều lần trên đất và chưa được nhặt. |
| Dữ liệu AutoGame | Thêm 9.427 mẫu, từ 13.852 lên 23.279 mẫu. Trong đó có 1.997 mẫu giao tranh. |
| Sổ tay PoE 2 | Từ 79 lên 81 mục đã xác minh. Hai bài học mới liên quan đến ưu tiên rune cuối và xử lý Skydive tạm dừng. |

Đối chiếu trên máy bằng các sự kiện tải khu, lên cấp và tử vong trong khoảng từ lúc bắt đầu đến lần tạm dừng cuối. Hai tệp Client.txt và LatestClient.txt trùng sự kiện nên chỉ tính một lần. Dùng tên khu đã tải để đếm bản đồ. Không dùng số sơ đồ trong bộ nhớ, số lần tải lại hay tên khu hiện trên bảng nhiệm vụ. Chưa xác nhận hạ The Rust King, The Devourer hay lấy rune cuối.

Lần thử sau nên ghi số dư vàng và số ngọc từng loại đầu và cuối phiên, cùng các lần tiêu, dùng, chuyển kho hoặc nhận thưởng. Chênh lệch số dư chỉ cho biết mức tăng ròng. Để đo riêng đồ nhặt, cần xác nhận từng lần vật phẩm vào túi hoặc vàng được cộng.

### Những lần cần can thiệp

- Skydive tạm dừng ở mốc sử dụng tuần 50%. Sau thao tác Continue, nhân vật hồi sinh và đi tiếp. Không cộng thời gian Skydive chờ xác nhận, chuyển bộ điều khiển, lượt về giếng được điều khiển riêng hay lúc đang soạn lệnh. Đã loại 52 mẫu tử vong lặp và 18 mẫu khi lệnh vẫn là bản nháp. Đồng hồ đo thời gian quan sát khi điều khiển và có tính cả chuyển cảnh trong game. Phiên có gián đoạn.
- Khi AutoGame hết bình ở 26% máu và chờ quá 30 giây, Codex đã dùng các lệnh riêng để kiểm tra khu vực an toàn rồi mở cổng. Vào Clearfell Encampment vẫn còn 26% máu. Dùng Well đưa chỉ số lên khoảng 97%. Cần tự nhận diện và kiểm tra từng bước đi giếng trước khi có thể vận hành hoàn toàn tự động.
- Cả hai lần AutoGame trực tiếp điều khiển đều có 0 chu kỳ mất tiêu điểm và 0 lỗi thực thi. Tuy nhiên, lần sau vẫn lặp đường nguy hiểm. Cần kiểm tra hướng đạn và lối rút sau khi hồi sinh, nhất là khi gặp Bloom Serpent.

### Thay đổi đã kiểm tra

- Đọc lại tên The Rust King tại thanh boss. Bỏ kết quả đo máu cũ sau khi đổi kích thước cửa sổ hoặc mất thanh máu. Không tự suy ra thắng từ việc boss biến mất.
- Đối chiếu chữ You Have Died và nút hồi sinh trên ảnh thu nhỏ khi cầu máu trống. Kết quả đối chiếu chỉ dùng cho thống kê, không cấp quyền bấm.
- Bổ sung Collect the last Rune of Power. Với mục tiêu này, AutoGame giữ nhiệm vụ trong vùng và bỏ qua dòng Travel to Mud Burrow bên dưới.
- Hai bộ kiểm thử có 137 ca đạt và 2 ca bỏ qua vì thiếu ảnh Diablo IV. Ruff và mypy đạt trên 7 tệp Python đã sửa.
