"""Local dashboard, offline audit and atomic snapshots. Bảng theo dõi và báo cáo chỉ lưu trên máy."""
from __future__ import annotations

import argparse
from datetime import datetime
from html import escape
import json
import os
from pathlib import Path
import tempfile
from typing import Any, Dict, Optional

from .poe2_journal import Journal, TOWN

DASHBOARD = Path.home() / "Library/Application Support/AutoGame/poe2_click_to_move/progress"


def _display(value: Any) -> str:
    """Distinguish unobserved counters from zero. Tách giá trị chưa đo khỏi số 0."""
    if value is None:
        return "—"
    if type(value) is int:
        return f"{value:,}".replace(",", ".")
    if type(value) is float:
        return f"{value:,.1f}".translate(str.maketrans(".,", ",."))
    return escape(str(value))


def _duration(seconds: float) -> str:
    """Hours may exceed one day. Hiển thị cả phiên dài."""
    minutes, secs = divmod(int(seconds), 60)
    return f"{minutes//60:02}:{minutes%60:02}:{secs:02}"


def render(data: Dict[str, Any], live: bool = False) -> str:
    """No scripts, outside resources or identifiers. Không gửi số liệu ra ngoài."""
    game = data.get("journal", {})
    loot = data.get("ledger", {})
    xp, money = loot.get("xp", {}), loot.get("gold", {})
    receipts = loot.get("credited", {})
    route = data.get("map", {})
    fights = data.get("fights", {})
    well = data.get("well", {})
    label = "ĐANG THEO DÕI" if live else "BÁO CÁO PHIÊN"
    refresh = '<meta http-equiv="refresh" content="5">' if live else ""
    level = _display(game.get("level"))
    if game.get("start_level") is not None and game.get("start_level") != game.get("level"):
        level = _display(game["start_level"]) + " → " + level
    visits = dict(game.get("area_loads", {}))
    for name in game.get("deaths_by_area", {}):
        if name != "unknown":
            visits.setdefault(name, 0)
    maximum = max([1, *visits.values()])
    deaths = game.get("deaths_by_area", {})
    bars = "".join(
        f'<div class="bar"><span>{escape(zone)}</span><meter value="{int(n)}" max="{int(maximum)}"></meter>'
        f'<b>{int(n)}</b><span>{_display(deaths.get(zone, 0))}</span></div>'
        for zone, n in sorted(visits.items(), key=lambda item: -item[1])
    )
    if not bars:
        bars = '<p>Chưa có sự kiện tải khu được xác nhận.</p>'
    if game.get("unknown_loads") or deaths.get("unknown"):
        bars += f'<p>Chưa rõ khu · {int(game.get("unknown_loads", 0))} lượt tải · {int(deaths.get("unknown", 0))} lần bị hạ</p>'
    cards = [
        ("Cấp nhân vật", level, "Theo nhật ký game"),
        ("Khu chiến đấu", game.get("map_count"), "Mỗi khu chỉ tính một lần"),
        ("Bị hạ", game.get("deaths"), f'Màn hình ghi nhận {_display(data.get("hud_deaths"))}'),
        ("Lượt vào trại", game.get("town_loads"), TOWN),
    ]
    tiles = "".join(f'<article><small>{title}</small><strong>{_display(v)}</strong><span>{hint}</span></article>'
                    for title, v, hint in cards)
    pairs = [
        ("Vàng trong túi", money.get("latest")), ("Thay đổi ròng", money.get("delta")),
        ("Vàng ròng mỗi giờ", money.get("per_hour")), ("Vàng có thông báo cộng", receipts.get("gold")),
        ("XP gần nhất", xp.get("latest")), ("Thay đổi XP", xp.get("delta")), ("XP mỗi giờ", xp.get("per_hour")),
        ("Ngọc kỹ năng đã nhận", receipts.get("skill")), ("Ngọc hỗ trợ đã nhận", receipts.get("support")),
        ("Ngọc tinh thần đã nhận", receipts.get("spirit")),
        ("Ô ngọc đã nhận diện", sum(loot["verified_gem_cells"].values()) if loot.get("verified_gem_cells") else None),
    ]
    cells = loot.get("verified_gem_cells", {})
    for name, gem_type in (("skill", "kỹ năng"), ("support", "hỗ trợ"), ("spirit", "tinh thần")):
        if name in cells:
            pairs.append((f"Ô ngọc {gem_type} đã xem", cells[name]))
    results = [
        ("Thời gian AutoGame điều khiển ước tính",
         _duration(data["control_seconds"]) if "control_seconds" in data else None),
        ("Lệnh đã phát", data.get("inputs")), ("Mẫu giao tranh", data.get("combat_frames")),
        ("Mẫu ở trạng thái nhặt đồ", loot.get("loot_frames")), ("Lệnh bỏ qua vì ảnh cũ", data.get("expired_frames")),
        ("Thắng / thua đã xác nhận", f'{fights["wins"]} / {fights["losses"]}' if "wins" in fights else None),
        ("Chưa rõ kết quả", fights.get("unresolved")), ("Lượt đo hiệu quả chiêu", fights.get("tactics", {}).get("measured")),
        ("Đã đánh dấu điểm chết", route.get("death_marks")), ("Đã đổi hướng tránh nguy hiểm", route.get("danger_detours")),
        ("Về giếng và quay lại", well.get("returned")), ("Lần kiểm túi hoàn tất", data.get("bag_surveys")),
        ("Bước nhiệm vụ", route.get("quest_step")),
    ]

    def details(items: list) -> str:
        """Render only named numeric or fixed-code fields. Không chèn văn bản OCR."""
        return "".join(f'<div class="line"><span>{escape(t)}</span><b>{_display(value)}</b></div>' for t, value in items)

    # Hybrid summaries cover a different measurement interval for each driver.
    # Bảng tổng hợp tách riêng thời lượng đo được của mỗi bộ điều khiển.
    timeline = ""
    if "turns" in data:
        rows = []
        for i, entry in enumerate(data["turns"], 1):
            owner = entry["owner"]
            counts = entry.get("inputs") if owner == "AutoGame" else entry.get("samples")
            unit = "lệnh" if owner == "AutoGame" else "mẫu"
            rows.append((f"{i:02} · {owner}", f'{_duration(entry["observed"])} · {counts} {unit} · {entry["combat"]} mẫu giao tranh'))
        title = "Các lượt điều khiển"
        if live:
            title += " · Còn " + _duration(data.get("seconds_left", 0))
        timeline = f'<section><h2>{title}</h2>{details(rows)}</section>'
        reason = {"operator_f8": "Đã nhường quyền bằng F8", "operator_f9": "Đã dừng bằng F9",
                  "operator_mouse_takeover": "Đã phát hiện tín hiệu tiếp quản chuột",
                  "system_sigterm": "Tiến trình nhận SIGTERM", "system_sigint": "Tiến trình nhận SIGINT",
                  "time_limit": "Đã hết thời gian phiên"}.get(str(data.get("stop_reason", "")))
        if reason:
            timeline += f"<p>{reason}</p>"
        if data.get("issue"):
            timeline += f'<p>Cần kiểm tra · {_display(data["issue"])}</p>'
        timeline += ("<p>Thời gian Skydive chỉ tính các khoảng có thay đổi quan sát được. "
                     "Số dư và XP dùng lần đọc AutoGame gần nhất. Thông báo nhận đồ hiển thị mức cao nhất "
                     "đã xác minh trong một lượt để tránh đếm trùng.</p>")
    # Show local knowledge separately from results. Tách kinh nghiệm đã lưu khỏi kết quả riêng của phiên.
    advice = []
    equipment = data.get("equipment", {})
    slots = {"boots": "Giày", "gloves": "Găng tay", "helmet": "Mũ", "belt": "Thắt lưng"}
    suggestions = {"review_upgrade": "Xem xét thay", "keep": "Giữ đồ hiện tại", "empty": "Ô trống",
                   "unknown": "Thiếu thông tin so sánh", "review_level_2_gem": "Xem xét nâng lên cấp 2",
                   "no_level_2_upgrade": "Đã đạt cấp 2 trở lên"}
    for field in ("gear_advice", "skill_advice"):
        for name, info in equipment.get(field, {}).items():
            if name in slots or name in ("Earthquake", "Rolling Slam"):
                advice.append((slots.get(name, name), suggestions.get(info.get("suggestion"))))
    moves = {"r": "R", "w": "W", "e_strike": "E + đánh", "roll_side": "Né ngang", "roll_back": "Né lùi"}
    for enemy, windows in fights.get("tactics", {}).get("by_enemy", {}).items():
        for key, values in windows.items():
            if key in moves:
                target = "máu nhân vật" if key.startswith("roll") else "máu mục tiêu"
                score = _display(values["mean_loss_pct_points"])
                advice.append((f"{enemy.replace('_', ' ').title()} · {moves[key]}",
                               f'{values["samples"]} mẫu · {target} giảm trung bình {score} điểm %'))
    learned = f'<section><h2>Gợi ý và số liệu đã tích lũy</h2>{details(advice)}</section>' if advice else ""
    observed = game.get("map_count") is not None
    unseen = (", ".join(game.get("first_seen", [])) or "Không có") if observed else "—"
    status = {"ready": "Đã đọc nhật ký", "partial": "Nhật ký bị gián đoạn, số liệu có thể thiếu",
              "waiting": "Đang chờ sự kiện trong game",
              "unavailable": "Không đọc được nhật ký"}.get(game.get("status"), "Chưa có nhật ký")
    return f"""<!doctype html><html lang="vi"><head><meta charset="utf-8">{refresh}
<meta name="viewport" content="width=device-width, initial-scale=1"><title>AutoGame · PoE 2</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#10181c;color:#edf4f5;font:15px/1.5 -apple-system,BlinkMacSystemFont,Arial,sans-serif}}
main{{max-width:1090px;margin:auto;padding:36px 24px}}header,.line,.meta{{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}}
header{{margin-bottom:20px}}small{{font-size:12px;letter-spacing:1.1px;text-transform:uppercase;color:#9ce0d1}}
h1{{margin:4px 0;font-size:30px}}h2{{margin:0 0 14px;font-size:18px}}header b{{font:600 29px ui-monospace,monospace;color:#f2c47e}}
span,p{{color:#b4c5cd}}b{{font-variant-numeric:tabular-nums}}.tiles,.pair{{display:grid;gap:14px;grid-template-columns:repeat(4,1fr);margin:14px 0}}
.pair{{grid-template-columns:repeat(2,1fr)}}article,section{{background:#19262d;border:1px solid #32444d;border-radius:15px;padding:20px}}
article strong{{font-size:34px;display:block;margin:8px 0}}article span,p{{font-size:13px}}.bar{{display:grid;grid-template-columns:1.35fr 2fr 64px 65px;gap:10px;align-items:center;padding:7px 0}}
.bar b,.bar span:last-child{{text-align:right}}meter{{width:100%;height:15px;accent-color:#83cbbd}}
meter::-webkit-meter-bar{{background:#32444d;border:0}}meter::-webkit-meter-optimum-value{{background:#83cbbd}}
.line{{padding:7px 0;border-bottom:1px solid #304148}}.line b{{margin-left:auto;text-align:right;overflow-wrap:anywhere}}.line:last-child{{border:0}}footer{{color:#a8bdc4;font-size:13px;line-height:1.7}}
@media(max-width:740px){{main{{padding:18px 12px}}.tiles{{grid-template-columns:1fr 1fr}}article,section{{padding:14px}}.pair{{grid-template-columns:1fr}}.bar{{grid-template-columns:1.6fr 1fr 40px 40px;font-size:12px}}}}
</style></head><body><main><header><div><small>AutoGame · {label}</small><h1>Path of Exile 2</h1>
<span>{_display(data.get("period"))} · {status}</span></div><div><small>{escape(data.get("time_label","Thời gian quan sát"))}</small><br>
<b>{_duration(data.get("observed_seconds", 0))}</b></div></header>
<div class="tiles">{tiles}</div>{timeline}<section><h2>Hành trình</h2>
<div class="bar"><span>Khu vực</span><span></span><span>Lượt tải</span><span>Bị hạ</span></div>{bars}
<div class="line"><span>Khu lần đầu xuất hiện trong nhật ký</span><b>{escape(unseen)}</b></div></section>
<div class="pair"><section><h2>Túi đồ và kinh nghiệm</h2>{details(pairs)}</section>
<section><h2>Chiến đấu và di chuyển</h2>{details(results)}</section></div>{learned}
<footer>Dấu — cho biết chưa đủ bằng chứng. Tốc độ dùng hai mốc đọc cách nhau ít nhất 60 giây.
Số dư có thể thay đổi khi tiêu hoặc nhận thưởng. Thông báo cộng đã xác nhận là mức tối thiểu quan sát được.
Lượt tải gồm cả quay lại và hồi sinh. Mẫu giao tranh và mẫu ở trạng thái nhặt đồ có thể lặp lại.
Số ô ngọc là số ô nhận diện được trong lần xem túi gần nhất.
Thời gian điều khiển chỉ ước tính trong 12 giây sau mỗi lệnh khi còn quan sát game.</footer></main></body></html>"""


def publish_local(directory: Path, data: Dict[str, Any], live: bool = False) -> None:
    """Replace two local files atomically, never serve them. Ghi riêng trên máy, không mở cổng mạng."""
    directory.mkdir(exist_ok=True, parents=True)
    for name, body in (("summary.json", json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False)),
                       ("index.html", render(data, live))):
        tmp = tempfile.NamedTemporaryFile(dir=directory, mode="w", encoding="utf-8", newline="\n", delete=False)
        tmp_path = Path(tmp.name)
        try:
            with tmp:
                tmp.write(body)
            os.replace(tmp_path, directory / name)
        finally:
            tmp_path.unlink(missing_ok=True)


def audit(start: datetime, end: datetime, log: Optional[Path] = None) -> Dict[str, Any]:
    """Read a prior interval with no game control. Đối chiếu một phiên trước, không phát phím."""
    journal = Journal(start, end, log, os.getenv("AUTOGAME_POE2_CHARACTER", ""))
    journal.poll(0)
    return dict(journal=journal.summary(), period=f"{start:%d/%m/%Y %H:%M:%S} – {end:%d/%m/%Y %H:%M:%S}",
                time_label="Khoảng đối chiếu", observed_seconds=(end-start).total_seconds())


def main() -> None:
    """Offline log audit. Chạy bằng python -m nextai_macos.poe2_progress."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from", dest="start", required=True, type=datetime.fromisoformat)
    parser.add_argument("--until", dest="end", required=True, type=datetime.fromisoformat)
    parser.add_argument("--log", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.start.tzinfo or args.end.tzinfo or args.end <= args.start:
        parser.error("Use increasing local times without UTC offset")
    data = audit(args.start, args.end, args.log)
    if data["journal"]["status"] == "unavailable":
        parser.error("Client log unavailable")
    publish_local(args.out, data)
    print(json.dumps(data, ensure_ascii=False))


if __name__ == "__main__":
    main()
