# Report 16 — Nghiên cứu Toàn diện & Bản thiết kế Chưng cất Tri thức Path of Exile 2 (PoE 2)

**Task ID**: `TASK-049` · **Game**: *Path of Exile 2* (PC Windows / macOS qua CrossOver & GeForce NOW)  
**Mục tiêu**: Chưng cất toàn bộ kiến thức về ải/Acts, Endgame Atlas, hệ nhân vật & Ascendancy, bố cục màn hình HUD 16:9, bộ phím điều khiển WASD/Click-to-Move, cơ chế Boss & Town NPC trực tiếp vào source code (`profiles/`, `playbooks/`, `tactical_brain.py`, `Backend/server/`) để AI Agent đi ải, đánh quái, né đòn và sinh tồn chuẩn xác.

---

## 1. Cấu trúc Màn hình & Tọa độ HUD Chuẩn 16:9 (Path of Exile 2)

Khác biệt lớn nhất của **PoE 2** so với Diablo IV và PoE 1 là **2 bình Flask (`1` Máu, `2` Mana) + ô Charms tự kích hoạt**, **cầu Máu góc dưới-trái**, **cầu Mana + Spirit góc dưới-phải** và **thanh kỹ năng `LMB / MMB / RMB / Q / W / E / R / T`**:

```text
+---------------------------------------------------------------------------------+
|                         [Top-Center: Boss / Rare Healthbar]   [Top-Right:       |
|                         [Heavy Stun / Freeze Buildup Bar ]     Corner Minimap]  |
|                                                                [Quest Tracker]  |
|                                                                                 |
|                           PLAYFIELD / COMBAT ARENA                              |
|                (Quái thường / Magic / Rare / Boss + Nhãn Loot)                  |
|                                                                                 |
|  (Life Globe)  [1:Life][2:Mana]  [Charms]     [LMB][MMB][RMB][Q][W][E][R][T]    |
|  + ES Arc      Bottom-Left Flasks             Bottom-Center/Right Skill Bar     |
|                                                                   (Mana+Spirit) |
+---------------------------------------------------------------------------------+
```

| Vùng HUD (Normalized `[x1, y1, x2, y2]` ở 16:9) | Nội dung & Cách Agent đọc bằng CV Tầng 1 |
| :--- | :--- |
| **`hp_orb`: `[0.025, 0.805, 0.130, 0.985]`** | Quả cầu Máu đỏ (góc dưới-trái) + vòng cung Energy Shield xanh dương nhạt phủ ngoài. Đo % cột pixel đỏ theo chiều dọc. |
| **`resource_orb`: `[0.870, 0.805, 0.975, 0.985]`** | Quả cầu Mana xanh dương (góc dưới-phải) + viền vàng **Spirit** (dùng duy trì minion/aura vĩnh viễn). Đo % cột pixel xanh dương. |
| **`boss_bar`: `[0.330, 0.025, 0.670, 0.095]`** | Thanh máu Boss/Unique ở giữa-trên cùng kèm thanh tích lũy Heavy Stun/Freeze bên dưới. |
| **`playfield`: `[0.100, 0.100, 0.880, 0.790]`** | Vùng chiến trường trung tâm: quét thanh máu ngang của quái, tia chớp đỏ Red Flash không thể đỡ và nhãn vật phẩm rơi. |
| **`minimap`: `[0.800, 0.020, 0.985, 0.250]`** | Bản đồ góc trên-phải (bấm `Tab` mở bản đồ toàn màn hình trong suốt). |
| **Skill Slots (`Q / E / R / T`)** | Hàng ô kỹ năng góc dưới-giữa/phải (`[0.54..0.76, 0.88..0.96]`), kiểm độ sáng icon để biết kỹ năng sẵn sàng xả chiêu. |

---

## 2. Bộ Phím Điều Khiển & Cơ chế Chiến đấu Cốt lõi của PoE 2

| Chức năng | Phím mặc định PoE 2 | Quy tắc vận hành của AI Agent |
| :--- | :---: | :--- |
| **Di chuyển độc lập** | **`W`, `A`, `S`, `D`** *(hoặc Click-to-Move)* | **Lợi thế lớn nhất của PoE 2**: đi lùi/né ngang bằng `WASD` trong khi tâm chuột vẫn ghim chính xác lên quái/Boss! |
| **Dodge Roll / Sprint** | **`Spacebar`** | **0 hồi chiêu, 0 tốn mana**, hủy animation chiêu dài. Giai đoạn đầu né đòn đánh/đạn bay; **KHÔNG miễn nhiễm AoE mặt đất/DoT** → phải lăn vuông góc ra khỏi bán kính AoE. Giữ `Space` để chạy nhanh (*Sprint*). |
| **Bình Máu (Life Flask)** | **`1`** | Bấm ngay khi `HP <= 58%` (khác Diablo IV dùng `Q`!). |
| **Bình Mana (Mana Flask)** | **`2`** | Bấm ngay khi `Mana <= 25%` trong giao tranh hoặc trước khi xả combo. |
| **Charms (Bùa bảo vệ)** | *Tự động (không có phím `3–5`)* | Tự kích khi bị đóng băng, choáng, trúng độc, nguyền rủa. Không spam phím `3–5` như PoE 1! |
| **Kỹ năng chính** | `LMB`, `RMB`, `MMB`, **`Q`, `W`, `E`, `R`, `T`** | Xả chiêu theo tài nguyên & trạng thái Boss; `Ctrl + Q..T` cho thanh phụ; `X` đổi bộ vũ khí; `Shift` đứng tại chỗ đánh. |
| **Tiện ích / Bản đồ / Loot** | `Tab` (Map), `I` (Túi), `P` (Passive), `Alt`/`Z` (Hiện nhãn đồ), `Esc` (Đóng bảng) | Khi bảng `Inventory`/`Map` mở che HUD, ưu tiên bấm `Esc` đóng trước khi kiểm máu. |

---

## 3. Hệ thống Ải Chiến dịch (6 Acts) & Endgame Atlas

### A. Lộ trình Đi Ải Chiến dịch (Campaign Acts 1–6)
1. **Act 1 — Ogham & Lãnh địa Count Geonor** (rừng tối, làng dịch bệnh, trang viên gothic):
   - *Các ải & Boss trọng yếu*: The Riverbank (*The Bloated Miller*), Clearfell (*Beira of the Rotten Pack* — **+10% Kháng Băng vĩnh viễn**), Mud Burrow (*The Devourer*), The Grelwood (*The Brambleghast*), The Red Vale (*The Rust King*), The Grim Tangle (*The Rotten Druid*), Cemetery of the Eternals (*Lachlann*), Hunting Grounds (*The Crowbell* — **+2 Điểm Kỹ Năng vĩnh viễn**), Ogham Village (*The Executioner* + **Nhiệm vụ phụ "Finding the Forge" mở khóa Salvage Bench**), Ogham Manor (*Candlemass* — **+20 Max Life vĩnh viễn**; Boss cuối Act: **Count Geonor** — pha hóa sói & vòng sương mù phải lăn `Space` né đòn lao).
2. **Act 2 — Sa mạc Vastiri** (đoàn lữ hành, phế tích cát, đoàn tàu Dreadnought):
   - *Các Boss chính*: *Rathbreaker*, *Rudja*, **Balbala the Traitor** (Traitor's Passage — **mở khóa Trial of the Sekhemas cho Ascendancy 1**), *Zalmarath the Colossal*, *Tor Gul*, Boss cuối Act: **Jamanra the Risen King / Abomination** (nhiều pha bão sét/cát, ưu tiên nấp sau lá chắn NPC/né AoE rộng).
3. **Act 3 — Rừng Vaal & Đế chế cổ đại Utzaal**:
   - *Các Boss chính*: *Mighty Silverfist* (Jungle Ruins — **+2 Weapon Set Points**), *Xyclucian* (Chimeral Wetlands — **mở khóa Trial of Chaos cho Ascendancy 2**), *Zicoatl*, *The Queen of Filth*, *Ketzuli*, *Viper Napuatzi* (vòng giáo xanh độc phải lăn căn nhịp), Boss cuối Act: **Doryani, Royal Thaumaturge** (nhiều tia laser & mech đổi pha).
4. **Act 4 — Quần đảo Karui (Ngamakanui)**:
   - Khởi hành bằng tàu từ Kingsmarch vượt từng đảo: *Krutog*, *Captain Hartlin*, *The Prisoner*, *Diamora*, *Yama the White*, *Torvian*, *Benedictus*, *Tavakai*.
5. **Act 5 & Act 6**: Oriath & Domain of the Beast, khép lại chiến dịch 6 Act chuyển thẳng lên Endgame.

### B. Endgame Atlas of Worlds & Waystones
- **Atlas**: Bản đồ mạng lưới sao vô tận mở khóa từng nút (Map Nodes, Towers, Citadels).
- **Waystones**: Vật phẩm bản đồ (tương đương Maps PoE 1) đặt vào Map Device để mở cổng vào ải Endgame có Map Boss tăng cường và phần thưởng cao.
- **Quy tắc sinh tồn Endgame**: Chết trong bản đồ sẽ làm mất cơ hội / reset tiến độ Boss → ưu tiên sống sót, luôn giữ Life Flask `1` & tránh Red Flash trước khi tham sát thương.

---

## 4. Hệ Nhân vật, Ascendancy & Chiến thuật Điều khiển cho AI Agent

| Lớp nhân vật | Thuộc tính | Ascendancy tiêu biểu | Phong cách chiến đấu chưng cất cho AI Agent |
| :--- | :---: | :--- | :--- |
| **Ranger** | DEX | Deadeye, Pathfinder | **Ranged Kiter (WASD chuẩn nhất)**: luôn giữ khoảng cách tầm xa, lùi/né ngang `W/A/S/D` khi quái áp sát `< 190px`, ghim chuột bắn `LMB/RMB` + xả `Q/E/R`. |
| **Mercenary** | STR/DEX | Witchhunter, Gemling Legionnaire, Tactician | **Twin-Stick Crossbow**: di chuyển `WASD` + ngắm bắn liên tục như game bắn súng, đổi đạn/lựu đạn bằng `Q/E/R`, lăn `Space` né đòn lao. |
| **Sorceress** | INT | Stormweaver, Chronomancer, Disciple of Varashta | **Elemental Caster**: giữ tầm trung-xa, rải bão/tường lửa/chỉ số đóng băng (`Q/E/R`), ưu tiên bấm **Mana Flask `2`** khi Mana `< 30%`. |
| **Witch** | INT | Infernalist, Lich/Blood Mage, Necromancer | **Minion / Chaos DoT**: để đệ tử (Spirit reservation) đứng tuyến đầu hút sát thương, đứng vòng ngoài rải nguyền rủa/DoT (`Q/E/R`), giữ HP an toàn. |
| **Warrior** | STR | Titan, Warbringer, Smith of Kitava | **Melee Slam / Heavy Stun**: áp sát tích thanh **Heavy Stun**, dùng `Space` hủy animation đòn đập chậm khi thấy **Red Flash**, xả combo lớn khi Boss bị choáng nặng. |
| **Monk** | DEX/INT | Invoker, Acolyte of Chayula, Martial Artist | **Fast Melee Combo**: lướt vào đánh combo nhanh tích cầu nguyên tố, lăn `Space` thoát ngay trước đòn quạt của Boss, tận dụng Evasion + ES. |
| **Huntress** | DEX | Spear / Agility | **Hit-and-Run Mid-Range**: ra vào liên tục bằng thương và Dodge Roll, né đòn Red Flash rồi phản công. |
| **Druid** | STR/INT | Shapeshift / Nature | **Hybrid Caster-Shapeshift**: kết hợp phép diện rộng và hóa thú; hủy animation phép dài bằng `Space` khi Boss gồng chiêu đỏ. |

---

## 5. Chu trình Về Thành (Town Loop) & Phân loại Vật phẩm (Loot)

1. **Chạm Giếng (The Well)**: Khác PoE 1, về thành **KHÔNG tự đầy bình máu/mana** → Agent phải tương tác với **The Well** để nạp đầy 100% Life/Mana Flask, HP, Mana và ES.
2. **Giám định miễn phí (`Ctrl + Left-Click` vào The Hooded One)**: Giám định toàn bộ đồ Rare/Magic/Unique trong túi **miễn phí ngay lập tức** (không cần dùng Scroll of Wisdom từng món).
3. **Tách đồ ở Salvage Bench** (mở khóa ở Act 1 Ogham Village): Tách đồ có **Superior (Quality)** hoặc có **Lỗ ngọc (Sockets)** để lấy *Blacksmith's Whetstones, Armorer's Scraps, Artificer's Shards/Orbs* thay vì bán lấy vàng.
4. **Checkpoints**: Luôn đi qua kích hoạt **Checkpoint** trước phòng Boss để đặt điểm hồi sinh và dịch chuyển nhanh trong ải.
5. **Thứ tự ưu tiên nhặt Loot theo màu nhãn**:
   - **Ưu tiên 1**: **Currency Orbs / Uncut Gems / Waystones** (vàng kim / xanh ngọc) & **Unique** (cam-nâu).
   - **Ưu tiên 2**: **Rare** (vàng tươi — mang về Hooded One giám định miễn phí).
   - **Ưu tiên 3**: **Normal/Magic có Superior hoặc Sockets** (để tách lấy nguyên liệu ở Salvage Bench); bỏ qua đồ trắng thường để không đầy túi.

---

## 6. Những Sai lầm Kinh điển Cần Tránh (Errors-To-Avoid đã nạp vào Playbook)
1. **Nhầm phím bình máu `Q` của Diablo IV**: PoE 2 dùng **`1`** cho Life Flask và **`2`** cho Mana Flask; `Q/W/E/R/T` là kỹ năng!
2. **Cố đứng đỡ (Block) đòn Red Flash của Boss**: Đòn chớp đỏ kèm tiếng báo động là **KHÔNG THỂ ĐỠ** → phải lăn `Space` vuông góc thoát khỏi vùng AoE.
3. **Lăn `Space` xuyên qua AoE mặt đất / DoT**: Dodge Roll chỉ né đòn đánh/đạn bay ở đầu pha lăn, không miễn sát thương vũng độc/đập AoE lớn → phải lăn **ra khỏi bán kính vật lý**.
4. **Về thành mà quên bấm The Well**: Dẫn tới bước vào ải mới với bình máu rỗng!
5. **Chết ở Boss rồi bấm chuột loạn xạ**: Khi chết, màn hình hiện nút *Resurrect at Checkpoint* và Boss đầy lại 100% máu → cần nhận diện trạng thái hồi sinh, hồi bình trước khi tái đấu.
