# Ghi chú chạy nhanh trên macOS (`MACOS_NOTE.md`)

Hỗ trợ macOS 13 Ventura / 14 Sonoma / 15 Sequoia (**Apple Silicon M1–M4 & Intel x86_64**).

## 3. Chạy nhanh khi kéo repo sang máy Mac

```bash
# Kéo repo và chuyển đúng nhánh có bản macOS
git clone https://github.com/netvietsoft/Auto-Click.git
cd Auto-Click
git checkout feat/ai-game-agent-hybrid

# Cài đặt môi trường Python (.venv + Pillow + NumPy)
cd apps/macos-agent
chmod +x install_macos.sh run_agent.sh build_macos_app.sh
./install_macos.sh

# 1. Mở nhanh System Settings để cấp quyền Accessibility & Screen Recording
./run_agent.sh --mode check-permissions --open-settings

# 2. Chạy thử Live đọc báo trên Safari / Chrome / Arc (F8 bật/tạm dừng, F9 dừng hẳn)
./run_agent.sh --mode live --profile macos_web_news_reader --fps 0.65 --ui --no-backend

# 3. Đóng gói app bấm chạy trực tiếp (.app)
./build_macos_app.sh
```

## Ghi chú thêm khi dùng trên Mac
- **Chạy Live game ARPG** (WoW / Path of Exile / CrossOver / Whisky / GeForce NOW):
  ```bash
  ./run_agent.sh --mode live --profile macos_arpg_farm --ui
  ```
- **Kiểm thử tự động trên máy Mac**:
  ```bash
  python3 -B -m unittest discover -s tests -p "test_*.py" -v
  ```
- **Phím tắt an toàn**:
  - `F8` (hoặc `Fn + F8` trên MacBook): Chuyển đổi `AI Controlling` ↔ `Human Control`.
  - `F9` (hoặc `Fn + F9` trên MacBook): Dừng khẩn cấp lập tức.
  - **Di chuyển chuột bằng tay**: Tự động nhường quyền về `Human Control`.
- Chi tiết kiến trúc xem tại `apps/macos-agent/README.md` và `Report/14_AI_Game_Agent_macOS_Spec.md`.
