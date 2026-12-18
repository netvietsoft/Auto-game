"""Offline encounter tests. Kiểm tra chưng cất trận đấu không phát lệnh."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nextai_macos.core_loader import (
    AgentAction, DetectedTarget, GameState, HudTelemetry, HybridTacticalBrain, load_macos_profile,
)
from nextai_macos.poe2_fights import FightMemory, _TITLES, _banner, fight_briefing, valid_fights
from nextai_macos.poe2_ocr import HudReader
from nextai_macos.poe2_tactics import TacticMemory


class FightTests(unittest.TestCase):
    """Use generated health bars and isolated storage. Dùng thanh máu giả và thư mục tạm."""

    def setUp(self):
        """Isolate each history. Không dùng lại dữ liệu giữa các ca thử."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.memory = FightMemory(self.root, True)
        self.blank = Image.new("RGB", (960, 568))
        self.foe = DetectedTarget("enemy", 535, 272, label="enemy_healthbar")
        self.drop = DetectedTarget("loot", 468, 321, label="magic_ground_label")
        self.cast = AgentAction("aim_and_key", "COMBAT", key="w")

    def boss(self, at, life, name="The Devourer", damage=0):
        """Model the bar and top OCR. Mô phỏng thanh máu và chữ ở đầu màn hình."""
        img = self.blank.copy()
        draw = ImageDraw.Draw(img)
        draw.rectangle((298, 40, 298 + round(3.64 * life), 49), fill=(100, 22, 20))
        draw.text((465, 38), "Boss", fill=(160, 110, 85))
        tel = HudTelemetry(1, 960, 568, 86, 85, enemies=[self.foe], ready_skills=["r", "e", "w"],
                           detected_state=GameState.COMBAT, hp_delta=damage)
        self.memory.observe(tel, img, [(name, 480, 44)], at)
        return tel

    def settle(self, at, drop=True):
        """Two reward samples. Hai mẫu sau trận đấu."""
        tel = HudTelemetry(2, 960, 568, 76, 60, detected_state=GameState.LOOT,
                           loot_items=[self.drop] if drop else [])
        self.memory.observe(tel, self.blank, [], at)
        self.memory.observe(tel, self.blank, [], at + .5)

    def test_hidden_boss_and_preexisting_loot_are_not_wins(self):
        """Burrowing, old rewards and gaps are inconclusive. Boss ẩn hoặc đồ cũ chưa đủ xác nhận."""
        self.memory.adjust(self.boss(1, 90), self.cast, 1)
        self.boss(2, 75)
        self.settle(3)
        self.boss(4, 3)
        self.settle(5, False)
        self.assertFalse(self.memory.path.exists())
        self.memory.interrupt()
        self.settle(7)
        self.memory.adjust(self.boss(8, 90), self.cast, 8)
        self.boss(9, 2)
        self.settle(10)
        self.assertFalse(self.memory.path.exists())
        self.assertEqual(self.memory.summary()["wins"], 0)

    def test_new_drops_after_low_bar_resolve_once_without_raw_text(self):
        """Use only the known boss ID. Không lưu chữ nhận được ngoài trò chơi."""
        for i in range(3):
            t = self.boss(i, [88, 45, 2][i])
            self.memory.adjust(t, self.cast, i)
        self.settle(3)
        self.settle(4)
        data = json.loads(self.memory.path.read_text())
        self.assertTrue(valid_fights(data))
        self.assertEqual(data["fights"]["devourer"]["wins"], 1)
        self.assertEqual(data["fights"]["devourer"]["w_wins"], 1)
        self.assertNotIn("The Devourer", self.memory.path.read_text())
        data["fights"]["devourer"]["wins"] = True
        self.assertFalse(valid_fights(data))

    def test_rust_king_title_needs_exact_ocr_and_correct_location(self):
        """Reject quest text and uncertain readings. Bỏ chữ nhiệm vụ và tên chưa chắc chắn."""
        reader = HudReader()
        reader.api = Mock()
        reader.api.GetIterator.return_value = None
        img = self.blank.copy()
        ImageDraw.Draw(img).text((465, 38), "Boss", fill=(160, 110, 85))
        reader.api.GetUTF8Text.return_value = "  THE   RUST KING\n"
        reader.api.MeanTextConf.return_value = 94
        self.assertEqual(reader.read(img), [("the rust king", 480, 45)])
        reader.api.MeanTextConf.return_value = 70
        self.assertEqual(reader.read(img), [])
        reader.api.MeanTextConf.return_value = 95
        reader.api.GetUTF8Text.return_value = "Defeat the Rust King"
        self.assertEqual(reader.read(img), [])
        tel = HudTelemetry(1, 960, 568, 86, 85)
        self.assertEqual(_banner(img, [("The Rust King", 849, 199)], tel), (None, None))
        self.assertEqual(_banner(img, [("The Rust King", 480, 45), ("The Devourer", 480, 44)], tel),
                         (None, None))

    def test_fresh_target_between_full_reads(self):
        """A fresh title is required for every roll sample. Không gán tên cũ cho khung mất dấu."""
        reader = HudReader()
        img = self.blank.copy()
        ImageDraw.Draw(img).text((455, 38), "Target", fill=(160, 110, 85))
        self.assertEqual(reader.target(img), [])
        reader.api = Mock()
        reader.api.GetUTF8Text.return_value = "Bloom Serpent"
        reader.api.MeanTextConf.return_value = 93
        self.assertEqual(reader.target(img), [("bloom serpent", 480, 45)])
        self.assertEqual(reader.target(self.blank), [])
        reader.api.GetUTF8Text.return_value = "Unknown Player"
        self.assertEqual(reader.target(img), [])
        reader.api.GetUTF8Text.return_value = "Ancient Ezomyte"
        reader.api.MeanTextConf.return_value = 61
        self.assertEqual(reader.target(img), [])

    def test_rust_king_wins_and_losses_use_only_the_fixed_id(self):
        """Count verified outcomes once. Chỉ ghi một lần cho mỗi kết quả đủ bằng chứng."""
        self.memory.adjust(self.boss(0, 85, "THE RUST KING"), self.cast, 0)
        self.boss(1, 3, "The Rust King")
        self.settle(2)
        self.memory.interrupt()
        death = HudTelemetry(3, 960, 568, 0, 50, is_dead=True)
        for at in (5, 10):
            self.boss(at, 94, "The Rust King")
            self.boss(at + 1, 77, "The Rust King", damage=-18)
            self.memory.observe(death, self.blank, [], at + 2)
            self.memory.observe(death, self.blank, [], at + 3)
        data = json.loads(self.memory.path.read_text())
        self.assertTrue(valid_fights(data))
        self.assertEqual(set(data["fights"]), {"rust_king"})
        row = data["fights"]["rust_king"]
        self.assertEqual((row["wins"], row["losses"], row["burst_losses"]), (1, 2, 2))
        self.assertIn("The Rust King", fight_briefing(self.root)[0])
        self.assertFalse(valid_fights({"version": 1, "fights": {"The Rust King": row}}))

    def test_rust_king_unreadable_bar_cancels_stale_low_health(self):
        """An unreadable bar invalidates prior HP. Không dùng máu cũ khi thanh bị che."""
        self.memory.adjust(self.boss(0, 90, "The Rust King"), self.cast, 0)
        self.boss(1, 2, "The Rust King")
        tel = HudTelemetry(3, 960, 568, 80, 60, detected_state=GameState.COMBAT)
        self.memory.observe(tel, self.blank, [("The Rust King", 480, 45)], 2)
        self.settle(3)
        self.assertEqual(self.memory.summary()["unresolved"], 1)
        self.assertFalse(self.memory.path.exists())

    def test_rust_king_wide_frame_cannot_resolve_prior_fight(self):
        """Resize with missing OCR is ambiguous. Đổi khung mất tên không xác nhận thắng thua."""
        wide = Image.new("RGB", (1920, 972))
        reward = HudTelemetry(3, 1920, 972, 80, 60, detected_state=GameState.LOOT, loot_items=[self.drop])
        death = HudTelemetry(3, 1920, 972, 0, 50, is_dead=True)
        self.assertEqual(_banner(wide, [("The Rust King", 960, 60)], reward), ("rust_king", None))
        for end in (reward, death):
            with self.subTest(dead=end.is_dead):
                self.memory = FightMemory(self.root, True)
                self.memory.adjust(self.boss(0, 90, "The Rust King"), self.cast, 0)
                self.boss(1, 2, "The Rust King")
                self.memory.observe(end, wide, [], 2)
                self.memory.observe(end, wide, [], 2.5)
                self.assertEqual(self.memory.summary()["unresolved"], 1)
                self.assertFalse(self.memory.path.exists())

    def test_boss_losses_change_next_session_without_cross_leakage(self):
        """Repeated heavy hits activate a guarded roll. Né sớm hơn đúng boss đã từng thua."""
        death = HudTelemetry(3, 960, 568, 0, 50, is_dead=True, detected_state=GameState.DEAD)
        for start in (0, 6):
            self.memory.adjust(self.boss(start, 100), self.cast, start)
            self.boss(start + 1, 75, damage=-16)
            self.memory.observe(death, self.blank, [], start + 2)
            self.memory.observe(death, self.blank, [], start + 3)
        self.assertEqual(self.memory.summary()["losses"], 2)
        self.memory = FightMemory(self.root, False)
        brain = HybridTacticalBrain(load_macos_profile("poe2_click_to_move"), enable_backend_vlm=False)
        brain.load_session_lessons(mac_live=True)
        tel = self.boss(11, 80, damage=-14)
        action = brain.decide(tel, now_s=11)
        self.assertEqual((action.key, action.action), ("space", "aim_and_key"))
        self.assertLess(action.x, 480)
        block = AgentAction("pause_human", safety_hold=True)
        self.assertIs(self.memory.adjust(tel, block, 11), block)
        self.assertEqual(brain.decide(tel, now_s=11.1).action, "wait")
        tel = self.boss(15, 80, "The Bloated Miller", damage=-16)
        self.assertNotIn("fight_tactics", tel.debug_meta)
        self.assertEqual(brain.decide(tel, now_s=15).key, "r")
        tel = self.boss(17, 80, damage=-16)
        tel.captcha_detected = True
        self.assertTrue(brain.decide(tel, now_s=17).safety_hold)

    def test_critical_campaign_roll_aims_away_then_allows_healing(self):
        """Aim away from the nearest real body. Né ngược hướng quái gần nhất rồi hồi máu."""
        brain = HybridTacticalBrain(load_macos_profile("poe2_click_to_move"), enable_backend_vlm=False)
        brain.load_session_lessons(mac_live=True)
        tel = HudTelemetry(1, 960, 568, 22, 80, debug_meta={"mac_campaign": True},
                           enemies=[DetectedTarget("enemy", 304, 272, label="enemy_healthbar"), self.foe],
                           detected_state=GameState.COMBAT)
        action = brain.decide(tel, now_s=10)
        self.assertEqual((action.action, action.key), ("aim_and_key", "space"))
        self.assertLess(action.x, 480)
        self.assertAlmostEqual(action.y, 273, delta=3)
        self.assertEqual(brain.decide(tel, now_s=10.2).key, "1")
        self.assertEqual(brain.decide(tel, now_s=10.3).action, "wait")
        tel.enemies.clear()
        tel.hp_delta = -7
        tel.incoming_threat = (401, 212, 90)
        tel.detected_state = GameState.NAVIGATION
        roll = brain.decide(tel, now_s=12)
        self.assertEqual((roll.action, roll.key), ("aim_and_key", "space"))
        self.assertGreater(roll.x, 480)
        self.assertGreater(roll.y, 273)

    def test_critical_roll_needs_fresh_direction_and_unobstructed_hud(self):
        """Never roll into a stale cursor or a menu. Không lăn theo con trỏ cũ hoặc khi có bảng che."""
        brain = HybridTacticalBrain(load_macos_profile("poe2_click_to_move"), enable_backend_vlm=False)
        brain.load_session_lessons(mac_live=True)
        tel = HudTelemetry(1, 960, 568, 18, 80, debug_meta={"mac_campaign": True},
                           incoming_threat=(401, 212, 90), detected_state=GameState.COMBAT,
                           enemies=[DetectedTarget("boss", 480, 42, label="boss_bar"),
                                    DetectedTarget("enemy", 520, 254, confidence=.5, label="enemy_healthbar")])
        self.assertEqual(brain.decide(tel, now_s=1).key, "1")
        tel.life_flask_pct = 0
        self.assertEqual(brain.decide(tel, now_s=2).action, "wait")
        tel.hp_delta = -15
        tel.incoming_threat = (40, 20, 90)
        self.assertEqual(brain.decide(tel, now_s=3).action, "wait")
        tel.enemies = [DetectedTarget("enemy", 480, 273, label="enemy_healthbar")]
        self.assertEqual(brain.decide(tel, now_s=4).action, "wait")
        tel.enemies = [self.foe]
        for flag in ("is_loading", "is_modal_open", "tab_overlay_open", "pause_menu_open", "checkpoints_modal_open"):
            setattr(tel, flag, True)
            self.assertEqual(brain.decide(tel, now_s=5).action, "wait")
            setattr(tel, flag, False)
        tel.frame_age_ms = 500
        self.assertEqual(brain.decide(tel, now_s=6).action, "wait")
        tel.frame_age_ms = 20
        self.assertEqual(brain.decide(tel, now_s=6.1).action, "aim_and_key")
        tel.debug_meta.clear()
        action = brain.decide(tel, now_s=10)
        self.assertEqual((action.action, action.key), ("key_tap", "space"))

    def test_wins_only_reorder_ready_in_range_attacks(self):
        """Respect mana and range even after wins. Giữ điều kiện hồi chiêu và tầm đánh sau khi thắng."""
        for start in (1, 8):
            self.memory.adjust(self.boss(start, 88), self.cast, start)
            self.boss(start + 1, 2)
            self.settle(start + 2)
            self.settle(start + 3, False)
        self.memory = FightMemory(self.root, False)
        brain = HybridTacticalBrain(load_macos_profile("poe2_click_to_move"), enable_backend_vlm=False)
        brain.load_session_lessons(mac_live=True)
        tel = self.boss(21, 86)
        self.assertEqual(tel.debug_meta["fight_tactics"]["prefer"], "w")
        self.assertIn("ưu tiên W", fight_briefing(self.root)[0])
        self.assertEqual(brain.decide(tel, now_s=21).key, "w")
        self.assertEqual(brain.decide(tel, now_s=21.5).action, "wait")
        tel.ready_skills = ["r"]
        self.assertEqual(brain.decide(tel, now_s=24).key, "r")
        tel.ready_skills = ["w"]
        tel.resource_pct = 28
        self.assertNotEqual(brain.decide(tel, now_s=27).key, "w")
        tel.resource_pct = 90
        tel.enemies[0].x = 754
        self.assertNotEqual(brain.decide(tel, now_s=30).key, "w")
        tel.pause_menu_open = True
        self.assertEqual(brain.decide(tel, now_s=32).action, "wait")

    def test_briefing_reads_only_validated_history(self):
        """Bound the shared briefing to earned evidence. Không chuyển dữ liệu thô sang phiên sau."""
        self.assertEqual(fight_briefing(self.root), [])
        death = HudTelemetry(3, 960, 568, 0, 50, is_dead=True)
        for at in (1, 8):
            self.memory.adjust(self.boss(at, 95), self.cast, at)
            self.boss(at + 1, 75, damage=-20)
            self.memory.observe(death, self.blank, [], at + 2)
            if at == 1:
                self.assertEqual(fight_briefing(self.root), [])
        before = self.memory.path.read_bytes()
        lines = fight_briefing(self.root)
        self.assertEqual(len(lines), 1)
        self.assertIn("The Devourer", lines[0])
        self.assertIn("lăn né", lines[0])
        self.assertIn("Tránh W", lines[0])
        self.assertEqual(self.memory.path.read_bytes(), before)
        self.memory.path.write_text('{"version": 1, "fights": {}, "chat": "untrusted"}')
        self.assertEqual(fight_briefing(self.root), [])

    def test_regular_encounters_need_action_and_new_reward(self):
        """A defeated pack needs supporting evidence. Không tự suy thắng từ việc mất mục tiêu."""
        mob = HudTelemetry(0, 960, 568, 85, 80, enemies=[self.foe], detected_state=GameState.COMBAT)
        for at in (1, 2):
            self.memory.observe(mob, self.blank, [("Player private", 480, 38)], at)
        self.memory.adjust(mob, self.cast, 2)
        self.settle(2.5)
        self.assertEqual(self.memory.history["pack"]["wins"], 1)
        self.assertNotIn("Player private", self.memory.path.read_text())
        self.memory.observe(mob, self.blank, [], 4)
        self.memory.observe(mob, self.blank, [], 5)
        self.settle(6)
        self.assertEqual(self.memory.history["pack"]["wins"], 1)

    def test_loading_gap_and_replay_never_write(self):
        """Exclude transitions and simulation. Loại cảnh tải và mô phỏng."""
        death = HudTelemetry(4, 960, 568, 0, 50, is_dead=True)
        for at in (1, 2):
            self.boss(at, 40)
        self.memory.observe(HudTelemetry(3, 960, 568, 0, 0, is_loading=True), self.blank, [], 3)
        self.memory.observe(death, self.blank, [], 4)
        self.assertFalse(self.memory.path.exists())
        self.boss(5, 99)
        self.boss(6, 35)
        self.memory.observe(death, self.blank, [], 20)
        self.assertFalse(self.memory.path.exists())
        dry = FightMemory(self.root, False)
        self.memory = dry
        self.boss(22, 94)
        self.boss(23, 41)
        dry.observe(death, self.blank, [], 24)
        dry.save()
        self.assertEqual(dry.summary()["losses"], 1)
        self.assertFalse(dry.path.exists())

    def test_invalid_memory_cannot_be_published_or_overwritten(self):
        """Reject malformed data. Bảo toàn tệp bị hỏng và từ chối đồng bộ."""
        data = {"version": 1, "fights": {"rogue": {"wins": 1}}}
        self.assertFalse(valid_fights(data))
        self.memory.path.write_text(json.dumps(data))
        self.memory = FightMemory(self.root, True)
        self.assertIsNotNone(self.memory.summary()["error"])
        self.boss(1, 96)
        self.boss(2, 82)
        self.memory.observe(HudTelemetry(3, 960, 568, 0, 0, is_dead=True), self.blank, [], 3)
        self.assertEqual(json.loads(self.memory.path.read_text()), data)

    def test_dropped_cast_does_not_turn_loot_into_a_boss_win(self):
        """No dispatch, no learned attack. Không gán chiến công cho thao tác chưa được thực thi."""
        self.memory = FightMemory(self.root, True, cache=self.root / "local")
        self.memory.adjust(self.boss(1, 88), self.cast, 1)
        self.boss(1.8, 50)
        self.boss(2.6, 2)
        self.settle(3.5)
        self.memory.save()
        self.assertEqual(self.memory.summary()["wins"], 0)
        self.assertEqual(self.memory.summary()["tactics"]["measured"], 0)
        self.assertFalse(self.memory.path.exists())
        self.assertFalse((self.root / "local").exists())

    def test_boss_windows_persist_locally_and_reorder_only_ready_attacks(self):
        """Test two slam and two aftershock windows. So sánh hai đòn lao với hai lần dư chấn."""
        cache = self.root / "cache"
        self.memory = FightMemory(self.root, True, cache=cache)
        for start, life in ((0, 99), (3, 86)):
            self.boss(start, life, "The Rust King")
            self.memory.confirmed(self.cast, start)
            self.boss(start + .6, life - 4, "The Rust King")
            self.boss(start + 1.6, life - 11, "The Rust King")
        for start, life in ((6, 73), (12, 70)):
            self.boss(start, life, "The Rust King")
            self.memory.confirmed(AgentAction("aim_and_key", "COMBAT", key="r"), start)
            for i in range(1, 4):
                self.boss(start + i, life, "The Rust King")
            self.boss(start + 4, life - 1, "The Rust King")
        self.memory.save()
        stats = self.memory.summary()["tactics"]
        self.assertEqual(stats["measured"], 4)
        self.assertEqual(stats["by_enemy"]["rust_king"]["r"]["samples"], 2)
        self.assertAlmostEqual(stats["by_enemy"]["rust_king"]["w"]["mean_loss_pct_points"], 11, delta=1)
        self.assertFalse(self.memory.path.exists())
        self.memory = FightMemory(self.root, False, cache=cache)
        brain = HybridTacticalBrain(load_macos_profile("poe2_click_to_move"), enable_backend_vlm=False)
        brain.load_session_lessons(mac_live=True)
        tel = self.boss(21, 66, "The Rust King")
        self.assertEqual(tel.debug_meta["fight_tactics"]["prefer"], "w")
        self.assertEqual(brain.decide(tel, now_s=21).key, "w")
        tel.ready_skills = ["r"]
        self.assertEqual(brain.decide(tel, now_s=24).key, "r")
        self.assertNotIn("fight_tactics", self.boss(26, 80, "The Devourer").debug_meta)

    def test_mixed_attacks_and_unreliable_bars_are_unscored(self):
        """Guard attribution across gaps. Không ghép sát thương khi đổi mục tiêu hoặc chồng đòn."""
        self.memory = FightMemory(self.root, True, cache=self.root / "local")
        self.boss(0, 83)
        self.memory.confirmed(self.cast, 0)
        self.boss(.55, 80)
        self.memory.confirmed(AgentAction("hold_attack", "COMBAT", button="left"), .55)
        self.boss(1.5, 76)
        self.boss(1.8, 74)
        self.boss(3, 70)
        self.memory.confirmed(self.cast, 3)
        self.boss(4, 68)
        self.boss(4.5, 62, "The Rust King")
        self.boss(6, 78)
        self.memory.confirmed(self.cast, 6)
        self.boss(6.7, 77)
        self.memory.observe(HudTelemetry(1, 960, 568, 83, 72), self.blank, [("The Devourer", 480, 44)], 7.6)
        self.boss(9, 73)
        self.memory.confirmed(self.cast, 9)
        self.boss(9.8, 71)
        self.memory.interrupt()
        self.boss(10.6, 67)
        stats = self.memory.summary()["tactics"]
        self.assertEqual(stats["measured"], 0)
        self.assertEqual(stats["discarded"], 4)

    def test_early_repeat_failures_defer_skill_but_keep_single_choice(self):
        """On repeat failure, change only order. Đổi thứ tự nhưng không bỏ chiêu duy nhất."""
        self.memory = FightMemory(self.root, True, cache=self.root / "local")
        for at in (1, 9):
            self.boss(at, 97)
            self.memory.confirmed(AgentAction("aim_and_key", "COMBAT", key="r"), at)
            self.boss(at + 1, 79)
            self.memory.observe(HudTelemetry(3, 960, 568, 0, 40, is_dead=True), self.blank, [], at + 2)
        tel = self.boss(18, 95)
        self.assertEqual(tel.debug_meta["fight_tactics"]["defer"], "r")
        brain = HybridTacticalBrain(load_macos_profile("poe2_click_to_move"), enable_backend_vlm=False)
        brain.load_session_lessons(mac_live=True)
        self.assertEqual(brain.decide(tel, now_s=18).key, "e")
        tel.ready_skills = ["r"]
        self.assertEqual(brain.decide(tel, now_s=20).key, "r")
        self.assertTrue(valid_fights(json.loads(self.memory.path.read_text())))

    def test_roll_direction_changes_only_on_repeated_loss_against_same_enemy(self):
        """Measured HP after rolls drives a guarded change. Chỉ thử lăn chéo khi lùi thẳng vẫn mất máu."""
        self.memory = FightMemory(self.root, True, cache=self.root / "cache")
        tel = HudTelemetry(1, 960, 568, 91, 97, enemies=[self.foe], detected_state=GameState.COMBAT)
        roll = AgentAction("aim_and_key", "COMBAT", key="space")
        for start in (1, 4):
            for delay, hp in ((0., 89), (.45, 83), (1., 59)):
                tel.hp_pct = hp
                self.memory.observe(tel, self.blank, [("Bloom Serpent", 480, 45)], start + delay)
                if not delay:
                    self.memory.confirmed(roll, start)
        self.assertTrue(tel.debug_meta["fight_tactics"]["lateral"])
        brain = HybridTacticalBrain(load_macos_profile("poe2_click_to_move"), enable_backend_vlm=False)
        brain.load_session_lessons(mac_live=True)
        tel.hp_pct, tel.hp_delta = 78, -16
        action = brain.decide(tel, now_s=5.1)
        self.assertEqual(action.decision_source, "poe2_lateral")
        self.assertEqual(action.key, "space")
        self.assertLess(action.x, 480)
        self.assertGreater(abs(action.y - 273), 50)
        tel.enemies.append(DetectedTarget("enemy", action.x, action.y, label="enemy_healthbar"))
        self.assertNotEqual(brain.decide(tel, now_s=7).decision_source, "poe2_lateral")
        self.memory.observe(tel, self.blank, [("Ancient Ezomyte", 480, 45)], 8)
        self.assertNotIn("fight_tactics", tel.debug_meta)

    def test_tactic_history_bound_combo_timing_and_invalid_cache(self):
        """Keep bounded evidence with valid IDs only. Giới hạn mẫu và chỉ dùng mã đã biết."""
        mem = TacticMemory(self.root, True, {"rust_king"})
        forge = AgentAction("aim_and_key", "COMBAT", key="e")
        strike = AgentAction("hold_attack", "COMBAT", button="left")
        for at in range(0, 60, 4):
            mem.dispatched("rust_king", forge, at, 80, 95)
            mem.observe("rust_king", at + .65, 80, 95)
            mem.dispatched("rust_king", strike, at + 1.2, 80, 95)
            mem.observe("rust_king", at + 1.55, 80, 91)
            mem.observe("rust_king", at + 2, 80, 85)
        self.assertEqual(mem.history, {"rust_king": {"e_strike": [10] * 12}})
        mem.save()
        self.assertNotIn("The Rust King", mem.path.read_text())
        before = '{"version":1,"history":{"unknown":{"roll_back":[true]}}}'
        mem.path.write_text(before)
        mem = TacticMemory(self.root, True, {"rust_king"})
        self.assertEqual(mem.error, "ValueError")
        self.assertFalse(mem.persist)
        mem.save()
        self.assertEqual(mem.path.read_text(), before)

    def test_native_rust_title_without_ocr_and_scattered_red(self):
        """Native title does not require OCR every frame. Đọc thanh boss giữa các lượt OCR."""
        tel = HudTelemetry(2, 960, 568, 80, 60)
        img = self.blank.copy()
        draw = ImageDraw.Draw(img)
        draw.rectangle((298, 40, 560, 49), fill=(95, 25, 20))
        for i, v in enumerate(_TITLES["rust_king"]):
            draw.rectangle((442 + i*2, 42, 443 + i*2, 47), fill=(95, 25 + v, 20))
        name, hp = _banner(img, [], tel)
        self.assertEqual(name, "rust_king")
        self.assertAlmostEqual(hp, 72, delta=3)
        draw.rectangle((340, 40, 435, 49), fill=(0, 0, 0))
        self.assertEqual(_banner(img, [], tel), ("rust_king", None))
