# BÁO CÁO 17: NGHIÊN CỨU BẢN ĐỒ, ẢI GAME, HỆ QUÁI VẬT & CHƯNG CẤT TRÁNH VẬT CẢN PATH OF EXILE 2 (TASK-050)
=============================================================================================================
- **Task ID**: `TASK-050`
- **Ngày cập nhật**: `2026-12-15`
- **Nguồn chứng cứ (Evidence Model)**:
  - `OBSERVED` (`confidence >= 0.98`): Quan sát trực tiếp trên bản **Path of Exile 2 Live Client (4K `3840×2160`)**, ảnh chụp bản đồ góc (`poe2_minimap_zoom.png`), bản đồ phủ `Tab` (`poe2_map_full_tab.png`) và phiên cày thực chiến 3 phút trên **Act 1 — The Riverbank** (`71` chu kỳ, `11,276` sự kiện Win32 OS, `22` giao tranh, `79` đòn đánh, XP `38% -> 95%`).
  - `INFERRED` (`confidence >= 0.90`): Cấu trúc tuyến tính + sinh thủ tục (procedural) các ải Act 1–3, dấu hiệu địa hình dẫn đường (landmarks) và cơ chế Boss/Quái đặc trưng của Path of Exile 2.
  - `NEW_DESIGN`: Động cơ **Minimap LiDAR Wall & Water Raycasting 24 tia (< 2ms CPU)**, **Playfield Walkability Filter**, **Cảm biến chai Life Flask cạn**, **Active Cursor Radar 360°** và **Auto-Resurrect Checkpoint**.

---

## 1. GIẢI PHẪU BẢN ĐỒ PATH OF EXILE 2 & NGUYÊN NHÂN NHÂN VẬT ĐÂM TƯỜNG / BỤI RẬM / SÔNG (`OBSERVED`)

Qua chụp zoom cận cảnh minimap góc phải-trên của Path of Exile 2 thật (`poe2_minimap_zoom.png`), hệ thống nhận diện **4 lớp màu hình học chuẩn** mà engine PoE 2 vẽ lên minimap:

| Thành phần bản đồ PoE 2 | Đặc trưng màu sắc thực tế (RGB `OBSERVED`) | Ý nghĩa điều hướng |
| :--- | :--- | :--- |
| **Tường, vách đá, đảo đá, bụi rậm dày** | Viền mảnh 3–4px màu **tím-xám nhạt (Lavender-Slate)**: `B >= 52`, `B - G >= 5`, `B - R >= 4`, `R >= 35` | **VẬT CẢN TUYỆT ĐỐI** — Tuyệt đối không click xuyên qua |
| **Mép sông, suối xiết, vực nước** | Đường cong sáng màu **xanh lam-lục (Cyan Waterline)**: `B >= 60`, `G >= 55`, `B - R >= 14`, `G - R >= 8` | **RÀO NƯỚC KHÔNG THỂ ĐI** — Cấm hướng về phía này |
| **Vị trí nhân vật (Player Marker)** | Dấu **`X` màu cam-vàng** tại tâm minimap: `R > 155, 70 < G < 185, B < 75` | **GỐC PHÁT TIA RAYCAST** (phải loại trừ bán kính ~5.5% quanh dấu `X` để không bắt nhầm làm mục tiêu!) |
| **Hành lang đi được (Open Corridor)** | Vùng tối trong lòng đường bao, không bị viền tím/cyan cắt ngang | **HƯỚNG AN TOÀN** — Chọn tâm hành lang rộng nhất bằng làm mượt 3 góc lân cận |

### Tại sao phiên bản cũ dễ đâm vào bụi rậm, tường và sông?
1. **Lỗi bắt nhầm dấu `X` cam trên minimap**: Bộ lọc màu vàng cũ (`Diablo IV GPS`) không có vệt vàng ở PoE 2 nên bắt luôn vào dấu `X` cam của chính nhân vật → khóa cứng vector sai góc và lao thẳng vào rễ cây/bờ sông.
2. **Quay góc mù không nhìn đường viền**: Khi gặp bụi rậm hay bờ sông, nếu chỉ xoay góc cố định mà không quét viền bản đồ + kiểm tra mặt đất trên playfield, nhân vật vẫn click trúng nước trắng xóa hoặc bụi cây đen kịt (`luma < 18`) dẫn đến đứng kẹt tại chỗ cho quái vây đánh chết.
3. **Bình Life Flask (`1`) cạn sạch charges**: Ở phút thứ 3 (`HP 27/58`), chai máu `1` đã trong suốt (hết charges), nhưng logic cũ vẫn kẹt vòng lặp `bấm 1 -> lăn Space` thay vì dứt điểm quái yếu để nạp lại charges bình máu hoặc về Checkpoint.

---

## 2. KIẾN TRÚC ĐIỀU HƯỚNG TRÁNH VẬT CẢN: MINIMAP LIDAR 24 TIA + PLAYFIELD WALKABILITY (`NEW_DESIGN`)

Động cơ mới được tích hợp trực tiếp vào `Tier1VisionPerception._compute_poe2_minimap_corridor()` (`perception.py`):

1. **Bước 1 — Định vị gốc nhân vật `(px, py)`**: Tìm trọng tâm dấu `X` cam trong ROI minimap `[0.80, 0.02, 0.99, 0.25]`.
2. **Bước 2 — Dựng mặt nạ vật cản `wall_mask`**: Hợp nhất 2 kênh màu **Lavender Wall/Rock/Bush** và **Cyan River Edge**; xóa vòng tròn bảo vệ bán kính `player_r` quanh dấu `X`.
3. **Bước 3 — Bắn 24 tia LiDAR (`0° .. 345°`, mỗi tia cách nhau `15°`)**: Đo khoảng thoáng `clear[i]` tới điểm chạm viền tường/sông/bụi đầu tiên (kiểm tra lân cận `3×3` để không lọt khe 1px).
4. **Bước 4 — Làm mượt tâm hành lang & Kiểm tra chéo Mặt Đất (Playfield Walkability)**:
   - Điểm khoảng thoáng mượt: `smooth[i] = 0.22 * clear[i-1] + 0.56 * clear[i] + 0.22 * clear[i+1]` → luôn dẫn nhân vật đi vào **chính giữa hành lang thoáng nhất**, cách xa tường & bụi rậm.
   - Chiếu điểm click dự kiến `(tx, ty)` xuống màn hình game chính:
     - **Loại bỏ dòng sông bọt trắng** (`B > 118` và `B - R > 12`, hoặc sáng loá bọt nước xanh-trắng).
     - **Loại bỏ bụi rậm/vách đá tối đen** (`mean_luma < 18.0`).
   - Kết hợp **đà tiến (heading momentum)** để nhân vật chạy mượt một mạch dọc hành lang về phía trước mà không quay đầu qua lại.

---

## 3. BẢN ĐỒ TỔNG THỂ CÁC ẢI GAME (ACT 1 → ACT 3 CAMPAIGN TOPOLOGY)

### A. Act 1: Ogham & The Forest (Level 1–15 · Town: *Clearfell Encampment*)
| STT | Tên ải (Zone) | Lv | Đặc điểm bản đồ & Dấu hiệu dẫn đường (Environmental Cues) | Mục tiêu / Phần thưởng vĩnh viễn |
| :-: | :--- | :-: | :--- | :--- |
| 1 | **The Riverbank** | 1 | Hành lang ven sông tuyến tính hướng Đông / Đông-Bắc; có các đảo đá/bụi rậm giữa lối và sông bên Nam | Hạ **The Bloated Miller**, mở cổng vào **Clearfell Encampment** |
| 2 | **Clearfell** | 2 | Rừng rộng có nhiều nhánh phụ; bám viền tường (Wall-Hugging) hoặc tìm bãi tế lạnh giữa bản đồ | Hạ **Beira of the Rotten Pack** (`+10% Cold Resistance` vĩnh viễn) |
| 3 | **Mud Burrow** | 3 | Hang bùn tối hẹp nhiều ngã rẽ; quái trồi từ bùn | Hạ **The Devourer** (Uncut Support Gem) |
| 4 | **The Grelwood** | 4 | Ngã tư rừng trọng điểm nối 3 ải: **lần theo sông ngược dòng → The Red Vale**; **theo rễ cây phát sáng → Tree of Souls**; **theo cụm nấm mặt đất → The Grim Tangle** | Kích hoạt Waypoint trung tâm, thu thập Runic Seals |
| 5 | **The Red Vale** | 5 | Đồng hoang đỏ rậm, 3 Obelisk gác bởi quái mạnh | Hạ **The Rust King**, lấy Runed Spikes |
| 6 | **The Grim Tangle** | 6 | Rừng gai nhiều điểm nghẽn (choke points) | Hạ **Brambleghast**, thông sang Nghĩa trang |
| 7 | **Cemetery of the Eternals** | 7 | Nghĩa trang rộng có 2 hầm mộ phụ (**Mausoleum of the Praetor** Lv 8 & **Tomb of the Consort** Lv 8) | Hạ **Draven** & **Asinia** → mở cổng gặp **Lachlann of Endless Lament** |
| 8 | **Hunting Grounds** | 10 | Rừng săn rậm rạp nhiều bầy sói & cung thủ | Hạ **The Crowbell** (`+2 Passive Skill Points`) |
| 9 | **Freythorn** | 11 | Đầm nghi lễ sương mù tối (Ritual Altars) | Hạ **The King in the Mists** (`+30 Spirit` vĩnh viễn) |
| 10 | **Ogham Farmlands** | 12 | Cánh đồng hàng rào gỗ & nhà kho | Nhặt **Una's Lute** (`+2 Passive Skill Points`) |
| 11 | **Ogham Village** | 13 | Làng cháy nhiều xác cháy & ngõ hẹp | Tìm công cụ rèn (**Salvage Bench**), hạ **The Executioner** |
| 12 | **The Manor Ramparts → Ogham Manor** | 14–15 | Pháo đài & dinh thự nhiều tầng; cầu thang thường nằm sát viền tường ngoài | Tầng 1 hạ **Candlemass** (`+20 Max Life`); cuối ải hạ **Count Geonor** (Act 1 Final Boss) |

### B. Act 2: The Vastiri Desert (Level 16–31 · Town: *The Ardura Caravan*)
- **Tuyến chính**: *Vastiri Outskirts (16)* → *Mawdun Quarry (17)* → *Mawdun Mine (18)* → *Traitor's Passage (19 — hạ Balbala mở Trial of the Sekhemas)* → *The Halani Gates (20)* → 3 nhánh sa mạc (*Keth / Lost City / Buried Shrines*, *Mastodon Badlands / Bone Pits*, *Valley of the Titans / Titan Grotto*) → *Deshar / Spires of Deshar* → *The Dreadnought* (**Act Boss: Jamanra the Abomination**).
- **Mối nguy đặc trưng**: Sát thương **Lightning & Fire** cao, bẫy cơ khí trong hầm mỏ, hành lang hầm mộ hẹp dễ kẹt góc.

### C. Act 3: The Vaal Jungle & Utzaal (Level 33–45 · Town: *Ziggurat Encampment*)
- **Tuyến chính**: *Sandswept Marsh (33)* → *Jungle Ruins (34)* → *Venom Crypts* / *Infested Barrens* → *Chimeral Wetlands (mở Trial of Chaos)* → *The Azak Bog* → *Jiquani's Machinarium & Sanctum* → *The Matlan Waterways* → *The Drowned City* / *The Molten Vault* / *Apex of Filth* → *Temple of Kopec* → *Utzaal* → *Aggorat* → *The Black Chambers (45)* (**Act Boss: Doryani**).
- **Mối nguy đặc trưng**: **Poison & Chaos DoT** cộng dồn nhanh, địa hình ngập nước chặn đường, hang ổ quái bầy đàn (*Larva Hollow*).

---

## 4. HỆ THỐNG QUÁI VẬT & CHIẾN THUẬT KHẮC CHẾ (MONSTER BESTIARY & BOSS MECHANICS)

### A. Phân loại Quái thường (Trash / Magic / Rare Packs)
| Nhóm quái | Nhận diện & Hành vi nguy hiểm | Cách AI Agent xử lý chuẩn |
| :--- | :--- | :--- |
| **Xác sống / Drowned / Sói bầy** | Không hiện thanh máu trên đầu khi chưa trúng đòn; hay đi vòng áp sát từ sườn và sau lưng | Dùng **Active Cursor Radar 360°** (quét quạt trước + 2 cánh sườn, soi thanh máu trên-giữa màn hình) + phản công tức thì khi HP sụt |
| **Quái tầm xa / Phun độc / Băng** | Bắn đạn chùm hoặc trải rune nổ trễ trên mặt đất | Giữ di chuyển ngang (WASD hoặc Click lách), không đứng yên quá 2 giây trên vùng phát sáng |
| **Quái nổ sau chết / Ground DoT** | Để lại vũng độc, lửa, băng hoặc phát nổ sau 1s khi chết | Sau khi hạ mục tiêu, lùi 1 bước hoặc lăn `Space` trước khi nhặt vật phẩm |
| **Quái Rare (Vàng) & Mod nguy hiểm** | Máu dày, tốc đánh nhanh, có hiệu ứng Mana Siphoner / Hasted / Volatile | Bật vòng lặp kỹ năng `Q/E/R/T`, luôn duy trì Life Flask (`1`) & né đòn vuông góc |

### B. Bảng Boss trọng yếu Act 1
| Boss | Vị trí | Đòn nguy hiểm (Telegraphs) | Chiến thuật sống sót của AI |
| :--- | :--- | :--- | :--- |
| **The Bloated Miller** | The Riverbank | **Saw Smash** (giơ cưa đập mạnh xuống đất), **Spin Charge** (quay cưa lao tới), gọi xác sống phụ | Hit-and-Run: đánh 3–4 đòn Mace Strike → **Dodge Roll (`Space`) vuông góc** thoát đòn cưa; hạ đệ để nạp lại charges Life Flask `1` |
| **Beira of the Rotten Pack** | Clearfell | Mưa băng đuổi, **Frost Swell** vòng băng mở rộng, triệu hồi sói xác (80% HP), rune băng nổ trễ | Tránh đứng cố định trên rune băng; giữ `Cold Res` / uống bình máu sớm |
| **The Devourer** | Mud Burrow | **Độn thổ (Burrow)** đuổi dưới chân rồi trồi lên gây sát thương vật lý lớn | Khi mục tiêu biến mất xuống bùn → di chuyển liên tục / lăn `Space` khi mặt đất rung |
| **Count Geonor** | Ogham Manor | **Phase 1**: Icicle Cage nhốt người, Lunge băng; **Phase 2 (Putrid Wolf)**: Teleport Slam, Sương mù sói vồ (Red Flash), Moonbeam (<25% HP) | Đứng trong vòng an toàn khi sương mù, **Dodge Roll vuông góc** ngay khi chớp đỏ / nghe hiệu lệnh lao tới; tuyệt đối không giơ khiên đỡ đòn Red Flash |

---

## 5. CÁC BÀI HỌC ĐÃ CHƯNG CẤT VÀO HỆ THỐNG (`TASK-050`)
1. **Minimap LiDAR 24-Ray Obstacle Avoidance**: `perception.py` đọc trực tiếp viền tường tím-xám & mép sông xanh cyan trên minimap PoE 2 + lọc mặt đất nước/bụi tối để tránh đâm tường/bụi rậm/sông.
2. **Hồ sơ chuẩn Click-to-Move (`poe2_click_to_move.json`)**: Tự tương thích thanh kỹ năng `Q W E R T`, ưu tiên tấn công **Left-Click** thay vì bấm nhầm **Right-Click Raise Shield**.
3. **Cảm biến chai Life Flask (`1`) cạn**: Khi lượng nước đỏ trong chai `1` < 12%, ngừng spam phím `1` vô ích và hạ ngưỡng Dodge để ưu tiên kết liễu quái yếu hồi charges bình máu / lên cấp.
4. **Tự động Hồi sinh (`GameState.DEAD`)**: Phát hiện banner đỏ `YOU HAVE DIED` và tự click `RESURRECT AT CHECKPOINT`.
