"""PoE 2 inventory replay. Mô phỏng thao tác trang bị, không gửi phím."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nextai_macos import poe2_loadout
from nextai_macos.core_loader import GameState, HudTelemetry
from nextai_macos.poe2_loadout import Loadout, panel_open


class LoadoutTests(unittest.TestCase):
    """Synthetic UI only. Dùng khung giao diện mô phỏng."""

    def setUp(self):
        """An empty pack. Khởi tạo túi trống."""
        self.tel = HudTelemetry(1, 960, 568, 94, 72, is_modal_open=True, detected_state=GameState.INVENTORY)
        self.a = np.full((568, 960, 3), 13, dtype=np.uint8)
        self.a[56:72, 741:841] = (219, 194, 102)
        self.inv = [("Inventory", 792, 63)]
        self.gem = self.inv + [("Uncut Skill Gem (Level 2)", 649, 282),
                              ("Right Click to Engrave a Skill Gem", 649, 315)]
        self.i = 0
        self.bot = Loadout(equip=True)

    def frame(self, labels):
        """One observation. Xử lý một khung hình."""
        self.i += 1
        self.tel.frame_index += 1
        return self.bot.decide(self.tel, Image.fromarray(self.a), labels, self.i)

    def cell(self, x):
        """Highlighted item. Ô có vật phẩm đang được trỏ tới."""
        self.a[327:347, x-10:x+10] = (25, 54, 20)
        self.a[331:343, x-4:x+4] = 107

    def test_menu_guard_without_ocr_or_loadout_permission(self):
        """Recognize headers after takeover. Chặn điều hướng dù chưa đọc lại chữ."""
        self.assertFalse(panel_open(Image.fromarray(self.a)))
        for x, y, ref in ((793, 63, poe2_loadout._INVENTORY), (168, 63, poe2_loadout._SKILLS),
                          (457, 57, poe2_loadout._CUTTING), (778, 366, poe2_loadout._BINDING)):
            self.a[:] = 13
            if y < 100:
                self.a[y-8:y+9, x-55:x+55] = (219, 194, 102)
            row = self.a[y, x-len(ref):x+len(ref), 1]
            row[:] = 194 - np.repeat(ref, 2) * 8 if y < 100 else 13 + np.repeat(ref, 2) * 8
            frame = Image.fromarray(self.a)
            self.assertTrue(panel_open(frame))
            self.assertTrue(panel_open(frame.resize((1920, 1136), Image.Resampling.NEAREST)))
            self.assertFalse(panel_open(frame.resize((960, 540))))

    def test_best_of_two_verified_then_equipped(self):
        """Choose by stats then validate placement. So chỉ số và kiểm tra sau khi đặt."""
        self.cell(649)
        self.cell(701)
        self.assertEqual(self.frame(self.inv).x, 649)
        low = self.inv + [("Simple Mitts", 649, 287), ("Gloves", 649, 303), ("Armour: 9", 649, 315)]
        high = self.inv + [("Stocky Mitts", 701, 287), ("Gloves", 701, 303), ("Armour: 15", 701, 315)]
        self.assertEqual(self.frame(low).x, 701)
        self.assertEqual(self.frame(high).action, "hover")
        self.assertEqual(self.frame([]).action, "wait")
        selected = self.frame(high)
        self.assertEqual((selected.button, selected.x, selected.y), ("left", 701, 337))
        self.assertEqual(self.frame(self.inv).action, "hover")
        self.a[327:347, 691:711] = 10
        self.a[216:236, 707:749] = (30, 53, 12)
        place = self.frame(self.inv)
        self.assertEqual((place.button, place.x, place.y), ("left", 728, 226))
        self.assertFalse(self.bot.summary()["equipped"])
        self.frame(self.inv + [("Stocky Mitts", 728, 165), ("Gloves", 728, 182), ("Armour: 15", 728, 193)])
        self.assertEqual(self.bot.summary()["equipped"], ["gloves"])

    def test_failed_pickup_never_places_item(self):
        """A hover is reversible. Không đặt vật phẩm nếu ô cũ vẫn còn đồ sau khi dời chuột."""
        self.cell(649)
        info = self.inv + [("Simple Mitts", 649, 287), ("Gloves", 649, 303), ("Armour: 9", 649, 315)]
        self.frame(self.inv)
        self.frame(info)
        self.assertEqual(self.frame(info).button, "left")
        self.assertEqual(self.frame(self.inv).action, "hover")
        self.a[216:236, 707:749] = (30, 53, 12)
        self.assertTrue(self.frame(self.inv).safety_hold)
        self.assertEqual(self.bot.summary()["issue"], "source_not_empty")

    def test_no_swaps_or_unidentified_items(self):
        """Never displace an item. Không thay đồ đang đeo hoặc dùng đồ chưa giám định."""
        self.cell(649)
        labels = self.inv + [("Rusted Helm", 649, 265), ("Helmet", 649, 278), ("Armour: 65", 649, 289)]
        self.frame(self.inv)
        self.assertTrue(self.frame(labels + [("Unidentified", 649, 311)]).safety_hold)
        self.bot = Loadout(True)
        self.a[90:126, 777:812] = 90
        self.frame(self.inv)
        self.assertTrue(self.frame(labels).safety_hold)

    def test_recheck_interruptions(self):
        """No stale actions. Chặn tọa độ cũ khi đổi bảng hoặc mất điều khiển."""
        self.cell(649)
        self.bot = Loadout(False, "Earthquake")
        self.frame(self.inv)
        self.frame(self.gem)
        self.assertTrue(self.frame(self.inv + [("Sell", 400, 100)]).safety_hold)
        self.frame(self.inv)
        self.frame(self.gem)
        self.bot.reset()
        self.assertEqual(self.frame(self.gem).action, "hover")
        self.tel.captcha_detected = True
        self.assertTrue(self.frame(self.gem).safety_hold)
        self.assertIsNone(self.frame(self.inv))

    def test_named_upgrade_consumes_budget_once(self):
        """Require exact skill, level, and upgrade intent. Chỉ nâng chiêu đã chọn một lần."""
        self.cell(649)
        self.bot = Loadout(False, "Earthquake")
        self.assertEqual(self.frame(self.inv).action, "hover")
        self.assertEqual(self.frame(self.gem).action, "hover")
        self.assertEqual(self.frame(self.gem).button, "right")
        self.a[:] = 0
        self.a[51:66, 425:529] = (230, 192, 102)
        tile = [("Gemcutting", 478, 57), ("Earthquake", 519, 121)]
        self.assertEqual(self.frame(tile).action, "hover")
        preview = tile + [("Crafting this will upgrade your Earthquake Skill Gem", 386, 110)]
        self.assertEqual(self.frame(preview + [("Rolling Slam", 617, 37), ("Level 1 > 2", 591, 77)]).action, "wait")
        preview.append(("Earthquake", 617, 37))
        wrong = tile + [("Will upgrade your Rolling Slam Skill Gem", 388, 110),
                        ("Earthquake", 617, 37), ("Level 1 > 2", 591, 77)]
        self.assertEqual(self.frame(wrong).action, "wait")
        self.assertEqual(self.frame(preview + [("Level 1 > 3", 591, 77)]).action, "wait")
        preview.append(("Level 1 > 2", 591, 77))
        chosen = self.frame(preview)
        self.assertEqual((chosen.button, chosen.x, chosen.y), ("left", 519, 100))
        self.assertTrue(self.bot.summary()["attempted"])
        self.assertFalse(self.bot.summary()["confirmed"])
        self.assertEqual(self.frame(preview).action, "wait")
        self.frame([("Earthquake", 105, 240), ("Level 2", 195, 240)])
        self.assertTrue(self.bot.summary()["confirmed"])
        self.bot.reset()
        self.assertIsNone(self.frame(self.gem))

    def test_opt_in_town_only_timeout(self):
        """Explicit opt-in and town evidence. Tự mở túi ở trại rồi dừng nếu thiếu xác nhận."""
        town = [("Well", 670, 151), ("Waypoint", 311, 307)]
        self.a[:] = 13
        self.a[504:524:2, 767:788] = 117
        self.tel.is_modal_open = False
        self.bot = Loadout()
        self.assertIsNone(self.frame(town))
        self.bot = Loadout(True)
        self.assertIsNone(self.frame(town[:1]))
        self.assertEqual(self.frame(town).key, "i")
        self.i += 11
        self.assertTrue(self.frame([]).safety_hold)
        self.assertIsNone(self.frame(town))

    def test_level_one_and_missing_permissions(self):
        """Reject the wrong gem. Từ chối ngọc sai cấp và chiêu chưa hỗ trợ."""
        self.cell(649)
        with self.assertRaises(ValueError):
            Loadout(True, "Other")
        self.bot = Loadout(False, "Rolling Slam")
        self.frame(self.inv)
        self.assertTrue(self.frame(self.inv + [("Uncut Skill Gem (Level 1)", 649, 282), self.gem[-1]]).safety_hold)
        self.bot = Loadout(False, "Earthquake")
        self.frame(self.inv)
        other_cell = self.inv + [("Uncut Skill Gem (Level 2)", 675, 282), self.gem[-1]]
        self.assertTrue(self.frame(other_cell).safety_hold)
        self.bot = Loadout(True)
        self.frame(self.inv)
        self.assertTrue(self.frame(self.gem).safety_hold)

    def test_passive_comparison_requires_same_slot_and_marker(self):
        """Only compare verified worn gear. Chỉ đối chiếu món đang đeo có nhãn rõ."""
        self.bot = Loadout()
        self.cell(728)
        self.a[214:238, 704:750] = 85
        new = self.inv + [("Private Example", 728, 234), ("Gloves", 728, 250), ("Armour: 12", 728, 262),
                          ("+9 to maximum Life", 728, 276), ("+10% to Cold Resistance", 728, 289),
                          ("+3% to all Elemental Resistances", 728, 304)]
        old = [("Equipped", 728, 139), ("Worn Example", 728, 151), ("Gloves", 728, 166), ("Armour: 24", 728, 180)]
        self.assertIsNone(self.frame(new + old))
        report = self.bot.summary()
        self.assertEqual(report["gear_advice"]["gloves"], {
            "candidate_score": 49,
            "candidate_stats": {"armour": 12, "life": 9, "cold": 10, "all elemental": 3},
            "equipped_score": 24, "equipped_stats": {"armour": 24}, "delta": 25, "suggestion": "review_upgrade"})
        self.assertNotIn("example", str(report).lower())
        self.assertIsNone(self.frame(new + old[1:]))
        self.assertIsNone(self.bot.summary()["gear_advice"]["gloves"]["delta"])
        self.assertIsNone(self.frame(new + old[1:] + [("Equipped", 728, 198)]))
        self.assertIsNone(self.bot.summary()["gear_advice"]["gloves"]["delta"])
        self.assertIsNone(self.frame(new + old[:2] + [("Belt", 728, 166), ("4% increased Life Recovery from Flasks", 728, 181)]))
        self.assertIsNone(self.bot.summary()["gear_advice"]["gloves"]["equipped_score"])
        self.assertEqual(self.bot.probes, 0)
        self.assertFalse(self.bot.active)

    def test_recovery_score_and_suspicious_lines_do_not_authorize_actions(self):
        """Conservative stat parsing. Đọc chỉ số rõ ràng, không mở rộng quyền tự trang bị."""
        self.cell(649)
        belt = self.inv + [("Simple Belt", 649, 259), ("Belt", 649, 274),
                           ("15% increased Life Recovery from Flasks", 649, 299),
                           ("+8% to Chaos Resistance", 649, 314)]
        self.bot = Loadout()
        self.assertIsNone(self.frame(belt))
        self.assertEqual(self.bot.summary()["gear_advice"]["belt"]["candidate_score"], 23)
        self.bot = Loadout(equip=True)
        self.frame(self.inv)
        self.assertTrue(self.frame(belt[:3] + [("+45 to Maximum Life", 649, 299)]).safety_hold)
        self.assertFalse(self.bot.equipped)
        self.bot = Loadout()
        self.assertIsNone(self.frame(belt + [("34% increased Life Recovery from Flasks", 649, 317)]))
        self.assertEqual(self.bot.summary()["gear_advice"], {})
        self.assertIsNone(self.frame(belt + [("Sell", 350, 79)]))
        self.assertEqual(self.bot.summary()["gear_advice"], {})
        self.assertIsNone(self.frame(belt + [("-25% to Fire Resistance", 649, 320)]))
        self.assertIsNone(self.frame(belt[:3] + [("+85 to maximum Life", 675, 302)]))
        self.assertEqual(self.bot.summary()["gear_advice"], {})

    def test_skill_advice_is_read_only_even_for_level_one(self):
        """Require a skills header and aligned level. Đòi đúng tiêu đề và dòng cấp, không tự tiêu ngọc."""
        self.bot = Loadout()
        self.a[:] = 13
        rows = [("Skills", 168, 65), ("Earthquake", 105, 226), ("Level 1", 202, 223),
                ("Rolling Slam", 123, 312), ("Level 2", 200, 312)]
        self.assertIsNone(self.frame(rows))
        self.assertEqual(self.bot.summary()["skill_advice"], {})
        self.a[56:74, 119:217] = (220, 190, 98)
        self.assertIsNone(self.frame(rows + [("Level 5", 181, 225)]))
        self.assertNotIn("Earthquake", self.bot.summary()["skill_advice"])
        self.assertIsNone(self.frame(rows))
        summary = self.bot.summary()
        self.assertEqual(summary["skill_advice"]["Earthquake"]["target"], 2)
        self.assertIsNone(summary["skill_advice"]["Rolling Slam"]["target"])
        self.assertIsNone(summary["skill"])
        self.assertFalse(summary["attempted"])
        self.assertFalse(summary["confirmed"])
        self.assertFalse(self.bot.active)
        self.assertIsNone(self.frame(rows + [("Level 3", 209, 225)]))
        self.assertNotIn("Earthquake", self.bot.summary()["skill_advice"])

    def test_passive_scoring_does_not_override_no_swap(self):
        """Keep the worn slot intact. Không thao tác thay đồ đang đeo dù điểm cao."""
        self.cell(728)
        self.a[217:236, 701:750] = 75
        labels = self.inv + [("Fancy Mitts", 728, 259), ("Gloves", 728, 272), ("Armour: 29", 728, 290),
                             ("+39 to maximum Life", 728, 313)]
        self.assertEqual(self.frame(self.inv).action, "hover")
        self.assertTrue(self.frame(labels).safety_hold)
        self.assertFalse(self.bot.equipped)
        self.assertEqual(self.bot.summary()["gear_advice"]["gloves"]["candidate_score"], 107)
