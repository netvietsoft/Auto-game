"""Offline client log tests with synthetic data. Dùng nhật ký giả, không cần mở game."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nextai_macos.poe2_journal import Journal, TOWN


_START = datetime(2026, 12, 18, 12)
_LOAD = 'Generating level 5 area "G1_5" with seed 1'
_DIED = ": Example_Hero has been slain."
_VALE = "The Red Vale"


def _line(at: str, body: str, client: int = 1, day: int = 18) -> str:
    """One synthetic system line. Tạo một dòng theo định dạng hệ thống."""
    kind = "DEBUG" if body == _LOAD else "INFO"
    return f"2026/12/{day:02} {at} 123 ABC [{kind} Client {client}] {body}\n"


def _scene(area: str) -> str:
    """Synthetic location marker. Mô phỏng nhãn chuyển khu."""
    return f"[SCENE] Set Source [{area}]"


def _pair(at: str, area: str, client: int = 1, day: int = 18) -> str:
    """Generate a matched pair. Ghép đúng lần tải và tên khu."""
    return _line(at, _LOAD, client, day) + _line(at, _scene(area), client, day)


class JournalTests(unittest.TestCase):
    """Verify isolated appends and historical slices. Kiểm tra ghi nối và đối chiếu khoảng cũ."""

    def setUp(self) -> None:
        """Use one empty log per test. Tách tệp cho từng ca thử."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "example.log"
        self.path.touch()
        self.j = Journal(_START, path=self.path, character="example_hero")

    def append(self, lines: str) -> None:
        """Force a read to avoid wall-clock dependencies. Không chờ thời gian thực."""
        with self.path.open("a", encoding="utf-8") as stream:
            stream.write(lines)
        self.j.poll(0, force=True)

    def test_unavailable_empty_and_baseline_do_not_report_zero(self) -> None:
        """No measurements from inaccessible or empty input. Không suy số từ tệp rỗng hoặc bị chặn."""
        self.path.unlink()
        self.j.poll(0)
        self.assertEqual(self.j.status, "unavailable")
        for text in ("", _pair("11:50:01", _VALE), _line("11:54:03", ": Example_Hero is now level 7.")):
            self.append(text)
            self.assertEqual(self.j.status, "waiting")
            self.assertEqual(self.j.zone, "")
            for field in ("area", "level", "map_count", "loads", "town_loads", "deaths"):
                self.assertIsNone(self.j.summary()[field])
        self.append(_pair("12:00:06", TOWN))
        self.assertEqual(self.j.status, "ready")
        self.assertEqual(self.j.summary()["map_count"], 0)
        self.assertEqual(self.j.summary()["deaths"], 0)

    def test_yesterday_is_never_todays_navigation(self) -> None:
        """Even a matching death cannot restore a stale map. Không gán cái chết cho khu từ hôm trước."""
        self.append(_pair("11:58:00", _VALE, day=17) + _line("12:00:03", _DIED))
        self.assertEqual(self.j.zone, "")
        self.assertIsNone(self.j.summary()["area"])
        self.assertIsNone(self.j.summary()["map_count"])
        self.assertEqual(self.j.summary()["deaths_by_area"], {"unknown": 1})

    def test_recent_start_needs_same_client_and_actor(self) -> None:
        """Corroboration adds a report row, never a load or navigation. Chỉ ghi khu khi có đối chứng."""
        self.append(_pair("11:59:30", _VALE) + _line("12:00:01", ": Other has been slain."))
        self.assertEqual(self.j.summary()["maps"], [])
        self.append(_line("12:00:02", _DIED))
        data = self.j.summary()
        self.assertEqual(data["area_loads"], {_VALE: 0})
        self.assertEqual(data["deaths_by_area"], {_VALE: 1})
        self.assertEqual((data["map_count"], data["loads"], data["first_seen"]), (1, 0, []))
        self.assertEqual(self.j.zone, "")
        self.append(_line("12:00:03", _DIED, 2))
        self.assertEqual(self.j.summary()["deaths_by_area"], {_VALE: 1, "unknown": 1})

    def test_load_split_at_start_cannot_steer(self) -> None:
        """Only an entirely in-session pair enables navigation. Không đi theo mốc cắt qua đầu phiên."""
        self.append(_line("11:59:59", _LOAD) + _line("12:00:00", _scene(_VALE)))
        self.assertEqual(self.j.summary()["loads"], 1)
        self.assertEqual(self.j.zone, "")
        self.append(_pair("12:00:02", "Mud Burrow"))
        self.assertEqual(self.j.zone, "Mud Burrow")

    def test_mismatched_expired_and_repeated_scenes(self) -> None:
        """One load must match the correct process and time. Chỉ ghép cùng tiến trình trong thời hạn."""
        self.append(_line("12:00:00", _scene(_VALE)) + _line("12:00:01", _LOAD)
                    + _line("12:00:02", _scene(TOWN), 2) + _line("12:00:03", _LOAD)
                    + _line("12:03:00", _scene(_VALE)))
        self.assertEqual(self.j.transitions, 0)
        self.append(_line("12:04:00", _LOAD) + _line("12:04:00", _scene("G1_52"))
                    + _line("12:04:01", _scene(_VALE)) * 3)
        self.assertEqual((self.j.zone, self.j.transitions), (_VALE, 1))
        self.append(_line("12:04:03", _scene(TOWN)))
        self.assertEqual((self.j.zone, self.j.transitions), ("", 1))

    def test_suspend_keeps_attribution_and_inflight_load(self) -> None:
        """Keep the generation read before capture. Giữ mốc tải đã đọc trước khi chụp màn hình."""
        self.append(_pair("12:00:01", _VALE))
        self.j.suspend_steering()
        self.append(_line("12:00:02", _DIED) + _line("12:00:03", _scene(_VALE)))
        self.assertEqual(self.j.zone, "")
        self.assertEqual(self.j.summary()["deaths_by_area"], {_VALE: 1})
        self.append(_line("12:00:04", _LOAD))
        self.j.suspend_steering()
        self.append(_line("12:00:05", _scene(TOWN)))
        self.assertEqual((self.j.zone, self.j.transitions), (TOWN, 2))
        self.append(_line("12:00:06", _LOAD))
        self.j.invalidate_zone()
        self.append(_line("12:00:07", _scene(_VALE)))
        self.assertEqual((self.j.zone, self.j.transitions), ("", 2))

    def test_private_chat_unknown_area_and_wrong_actor_stay_out(self) -> None:
        """Neither raw text nor identities enter the summary. Không xuất tên hay chat dù trùng câu hệ thống."""
        self.append(_line("12:00:00", ": #stranger: Example_Hero has been slain.")
                    + _line("12:00:01", ": SecretName is now level 99.")
                    + _line("12:00:02", ": Example_Hero is now level 999.")
                    + _line("12:00:03", ": stranger: " + _scene(_VALE))
                    + _pair("12:00:04", "Confidential Place") + _line("12:00:05", _DIED))
        data = self.j.summary()
        self.assertEqual(data["unknown_loads"], 1)
        self.assertIsNone(data["level"])
        self.assertEqual(data["deaths_by_area"], {"unknown": 1})
        for private in ("example_hero", "secretname", "confidential", "stranger", str(self.path)):
            self.assertNotIn(private, json.dumps(data).lower())
        self.assertNotIn("example_hero", repr(vars(self.j)).lower())

    def test_append_partial_and_oversized_lines(self) -> None:
        """Do not count a partial line or a fabricated suffix. Bỏ đuôi dòng quá dài và chờ ghi xong."""
        self.append("x" * 1025 + _line("12:00:00", _DIED) + _pair("12:00:01", _VALE)
                    + _line("12:00:02", _DIED).rstrip())
        self.assertEqual(self.j.summary()["deaths"], 0)
        self.append("\r\n")
        self.j.poll(1)
        self.assertEqual(self.j.summary()["deaths"], 1)

    def test_rotation_skips_replayed_history_and_counts_new_records(self) -> None:
        """Do not double-count after replacement. Không đếm lại khi tệp bị thay."""
        prefix = _pair("12:00:01", _VALE) + _line("12:00:02", _DIED)
        self.append(prefix)
        self.path.rename(self.path.with_suffix(".old"))
        self.append(prefix + _pair("12:00:04", TOWN) + _line("12:00:06", _DIED))
        self.j.poll(1)
        self.assertEqual(self.j.status, "partial")
        self.assertEqual(self.j.zone, "")
        self.assertEqual(self.j.summary()["deaths"], 2)
        self.assertEqual(self.j.summary()["area_loads"], {_VALE: 1, TOWN: 1})

    def test_truncate_regrow_same_inode(self) -> None:
        """A larger file can still be rewritten. Kích thước lớn hơn vẫn có thể là ghi đè."""
        self.append(_pair("12:00:01", _VALE))
        self.path.write_text("z" * 500 + "\n" + _pair("12:00:02", TOWN), encoding="utf-8")
        self.j.poll(1)
        self.assertEqual(self.j.status, "partial")
        self.assertEqual(self.j.summary()["town_loads"], 1)
        self.assertEqual(self.j.zone, "")

    def test_read_failure_revokes_location_and_marks_gap(self) -> None:
        """Preserve previous totals on an access error. Giữ số đã biết khi lỗi đọc."""
        self.append(_pair("12:00:01", _VALE) + _line("12:00:02", _DIED))
        with patch.object(Path, "open", side_effect=PermissionError("private error")):
            self.j.poll(1)
        self.assertEqual((self.j.status, self.j.zone), ("unavailable", ""))
        self.assertNotIn("private error", json.dumps(self.j.summary()))
        self.append(_line("12:00:03", _DIED))
        self.assertEqual((self.j.status, self.j.zone), ("partial", ""))
        self.assertEqual(self.j.summary()["deaths_by_area"], {_VALE: 1, "unknown": 1})

    def test_audit_bounds_levels_maps_and_auto_actor(self) -> None:
        """Count loads and deaths separately over the inclusive interval. Tách lượt tải, số khu và tử vong."""
        self.j = Journal(_START, _START.replace(hour=13), self.path)
        self.append(_line("11:45:00", ": Example_Hero (Warrior) is now level 7.")
                    + _pair("11:57:01", _VALE) + _pair("12:00:00", _VALE)
                    + _line("12:00:01", _DIED) + _pair("12:15:00", TOWN)
                    + _pair("12:30:00", _VALE) + _pair("12:59:00", "Mud Burrow")
                    + _line("13:00:00", ": Example_Hero is now level 8!")
                    + _line("13:00:01", _DIED) + _pair("13:00:01", "Clearfell"))
        data = self.j.summary()
        self.assertEqual((data["start_level"], data["level"]), (7, 8))
        self.assertEqual((data["map_count"], data["loads"], data["town_loads"], data["deaths"]), (2, 4, 1, 1))
        self.assertEqual(data["first_seen"], ["Mud Burrow"])
        self.assertEqual(data["area_loads"], {_VALE: 2, TOWN: 1, "Mud Burrow": 1})
        with self.assertRaises(ValueError):
            Journal(_START, _START.replace(hour=11), self.path)

    def test_ambiguous_actor_marks_partial(self) -> None:
        """Avoid silently combining multiple players. Không gộp dữ liệu nhiều nhân vật."""
        self.j = Journal(_START, path=self.path)
        self.append(_pair("12:00:00", _VALE) + _line("12:00:01", _DIED)
                    + _line("12:00:02", ": Other has been slain."))
        self.assertEqual((self.j.status, self.j.zone), ("partial", ""))
        self.assertEqual(self.j.summary()["deaths"], 1)
