"""Route telemetry without live input. Thử đường đi bằng dữ liệu mô phỏng, không bấm game."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nextai_macos.core_loader import AgentAction, GameState, HudTelemetry
from nextai_macos.poe2_route import RouteMemory, quest_destination, _tracker, _TRACKER, _PLATES, _doors, _Chart
from nextai_agent.navigation_engine import FinalActionSafetyGate


def _frame(offset=0, seed=631, gate=False):
    """Move only terrain, leave the measured player marker fixed. Dịch địa hình, giữ dấu người."""
    a = np.full((568, 960, 3), 35, dtype=np.uint8)
    a[:28] = 235
    a[506:525, 767:789] = (153, 89, 16)
    a[537:554, 744:762] = (129, 82, 44)
    tile = a[40:160, 823:955]
    terrain = np.random.default_rng(seed).random((120, 132))
    tile[np.roll(terrain > .95, -offset, axis=1)] = [75, 76, 100]
    a[98:100, 888:890] = (113, 96, 63)
    if gate:
        a[98:102, 901:905] = (151, 73, 41)
    return Image.fromarray(a)


class TestRouteMemory(unittest.TestCase):
    """Confirmed gates and exploratory movement. Kiểm tra đường đi và cổng."""

    def setUp(self):
        """Use isolated local charts. Mỗi bài dùng bản đồ tạm riêng."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.nav = RouteMemory(self.root, True)

    def step(self, n, frame=None, labels=(), **changes):
        """Observe before acting. Luôn quan sát trước khi quyết định."""
        tel = HudTelemetry(n, 960, 568, hp_pct=94, resource_pct=80, **changes)
        im = frame if frame is not None else _frame()
        self.nav.observe(tel, im, labels, float(n))
        return self.nav.decide(tel, im, labels, float(n))

    def test_quest_priority_and_tracker(self):
        """Travel verbs and the sidebar only. Ưu tiên nhiệm vụ rõ ràng trong bảng."""
        quest = "Travel to Mud Burrow. Find the entrance to the Red Vale in the Grelwood"
        self.assertEqual(quest_destination(quest), "Red Vale")
        self.assertEqual(quest_destination(quest, "Mud Burrow"), "Mud Burrow")
        self.assertEqual(quest_destination(quest, "The Grim Tangle"), "Red Vale")
        self.assertIsNone(quest_destination("Search for runes in the Red Vale"))
        self.assertEqual(quest_destination("Travel through Clearfell to the Grelwood"), "Grelwood")
        self.assertEqual(quest_destination("Find the Devourer and slay it"), "Vile Nest")
        self.assertEqual(quest_destination("Return to Clearfell Encampment"), "Clearfell Encampment")
        a = np.asarray(_frame()).copy()
        self.assertEqual(_tracker(a), "")
        y, _, ref = _TRACKER[0]
        a[y, 934-4*len(ref):934, 1] += np.repeat(ref, 4).astype(np.uint8)
        self.assertEqual(quest_destination(_tracker(a)), "Red Vale")

    def test_never_click_a_wrong_or_ambiguous_exit(self):
        """Ignore unrelated doors, stale names and tracker text. Không bấm cổng thiếu bằng chứng."""
        im = _frame(gate=True)
        q = ("Find the entrance to the Red Vale", 845, 230)
        wrong = ("The Grim Tangle", 480, 193)
        right = ("The Red Vale", 500, 190)
        for i, row in enumerate([[q, wrong]] * 3 + [[q, wrong, right]] * 2
                                + [[q, right], [q], [q, ("The Red Vale", 801, 216)]]):
            self.assertNotEqual(self.step(i, im, row).action, "move_click")
        self.assertIn("Grim Tangle", self.nav.summary()["gates"])
        self.assertNotEqual(self.step(15, im, [q, right]).action, "move_click")
        act = self.step(17, im, [q, right])
        self.assertEqual((act.action, act.x, act.y), ("move_click", 500, 190))
        self.assertEqual(self.step(18, im, [q, right]).action, "wait")
        self.step(19, im, [], is_loading=True)
        self.assertIsNone(self.nav.destination)
        self.assertFalse(self.nav.pending)

    def test_first_frame_exit_holds_until_reconfirmed(self):
        """Do not walk past an exit between OCR reads. Chờ xác nhận cổng trước khi dùng Q."""
        im = _frame(gate=True)
        labels = [("Find the entrance to the Red Vale", 845, 230), ("The Red Vale", 500, 190)]
        actions = [self.step(i, im, labels if i in (0, 3, 4) else ()) for i in range(6)]
        self.assertEqual([a.action for a in actions], ["wait"] * 4 + ["move_click", "wait"])
        self.assertEqual((actions[4].x, actions[4].y), (500, 190))
        self.assertNotIn("steps", self.nav.summary())

    def test_partial_ocr_needs_a_matching_plate(self):
        """Never move on a fragment alone. Không dùng chữ thiếu để tự xác nhận cổng."""
        a = np.asarray(_frame(gate=True)).copy()
        partial = [("THE", 468, 193)]
        self.assertEqual(_doors(a, partial), [])
        a[193, 460:524, 1] = np.repeat(_PLATES["Grelwood"], 2)
        self.assertEqual(_doors(a, partial), [("Grelwood", (492, 193))])
        self.assertEqual(_doors(a, [("Grim Tang", 490, 193)]), [])

    def test_red_vale_typo_requires_visual_confirmation(self):
        """A plausible OCR typo alone cannot select an exit. Cần xác nhận nhãn dù OCR đọc gần đúng."""
        a = np.asarray(_frame(gate=True)).copy()
        label = ("THE REO VALE", 530, 201)
        self.assertEqual(_doors(a, [label]), [])
        a[201, 502:558, 1] = np.repeat(_PLATES["Red Vale"], 2)
        self.assertEqual(_doors(a, [label]), [("Red Vale", (530, 201))])
        self.assertEqual(_doors(a, [("THE", 530, 201)]), [])
        im = Image.fromarray(a)
        lines = [label, ("Find the entrance to the Red Vale", 840, 229),
                 ("Search the Red Vak for Obelisks of Rust", 831, 238), ("Travel to Mud Burrow", 890, 198)]
        acts = [self.step(i, im, lines) for i in range(4)]
        self.assertEqual([(a.x, a.y) for a in acts if a.action == "move_click"], [(530, 201)])
        self.assertEqual(self.nav.destination, "Red Vale")

    def test_search_the_vale_suppresses_secondary_exits(self):
        """Stay until the search changes. Giữ nhiệm vụ tìm kiếm khi dòng OCR bị cắt hoặc thiếu."""
        side = [("Travel to Mud Burrow", 890, 235), ("Return to Clearfell Encampment", 850, 269)]
        search = "Search the Red Vale for Obelisks of Rust"
        self.assertIsNone(quest_destination(search + " Travel to Mud Burrow", "Red Vale"))
        im = _frame(gate=True)
        for i in range(6):
            lines = side + [("Mud Burrow", 510, 198)]
            if i == 0:
                lines.append(("Search the Red Vale for oD", 847, 191))
            if i == 4:
                lines.append((search, 825, 191))
            self.assertNotEqual(self.step(i, im, lines).action, "move_click")
            self.assertIsNone(self.nav.destination)
            self.assertEqual(self.nav.summary()["local_search"], "Red Vale")
        self.step(6, im, [], is_loading=True)
        self.step(7, im, side)
        self.assertEqual(self.nav.destination, "Mud Burrow")
        self.assertIsNone(self.nav.summary()["local_search"])

    def test_search_template_and_dim_marker_need_steady_terrain(self):
        """Only explore on a stable, corroborated marker. Chỉ đi khi dấu mờ có bằng chứng bổ sung."""
        side = [("Travel to Mud Burrow", 890, 238)]
        a = np.asarray(_frame()).copy()
        a[96:102, 885:893] = 38
        a[98:100, 888:890] = (72, 67, 63)
        for i in range(4):
            self.assertEqual(self.step(i, Image.fromarray(a), side).action, "wait")
        y, label, ref = next(row for row in _TRACKER if "Obelisks" in row[1])
        a[y, 934-4*len(ref):934, 1] += np.repeat(ref, 4).astype(np.uint8)
        self.assertIn(label, _tracker(a))
        for i in range(4, 8):
            shifted = a.copy()
            shifted[40:95, 823:955] = np.roll(a[40:95, 823:955], 7*i, axis=1)
            self.assertEqual(self.step(i, Image.fromarray(shifted), side).action, "wait")
        acts = [self.step(i, Image.fromarray(a), side) for i in range(8, 16)]
        self.assertTrue(any(act.key == "q" for act in acts))
        self.assertFalse(any(act.action == "move_click" for act in acts))
        self.assertIsNone(self.nav.destination)
        self.assertEqual(self.nav.summary()["local_search"], "Red Vale")
        a[506:525, 767:789] = 0
        for i in range(16, 20):
            self.assertEqual(self.step(i, Image.fromarray(a), side).action, "wait")

    def test_rune_objectives_survive_missed_ocr_and_combat(self):
        """The Vale tracker supersedes secondary exits. Giữ nhiệm vụ tại chỗ dù OCR chỉ đọc nhiệm vụ phụ."""
        side = [("Travel to Mud Burrow", 891, 229)]
        for step in ("Defeat the monsters guarding the Rune of Power", "Investigate the Obelisks of Rust",
                     "Collect the Rune of Power", "Collect all 3 Runes of Power"):
            with self.subTest(step=step):
                self.nav.reset()
                self.assertIsNone(quest_destination(f"{step} Travel to Mud Burrow", "Red Vale"))
                self.step(0, labels=side)
                self.assertEqual(self.nav.destination, "Mud Burrow")
                y, _, ref = next(row for row in _TRACKER if row[1] == step)
                a = np.asarray(_frame()).copy()
                a[y, 934-4*len(ref):934, 1] += np.repeat(ref, 4).astype(np.uint8)
                self.assertIn(step, _tracker(a))
                self.step(1, Image.fromarray(a), side, detected_state=GameState.COMBAT)
                self.assertIsNone(self.nav.destination)
                a[98:100, 888:890] = 35
                self.assertEqual(self.step(9, Image.fromarray(a), side).action, "wait")
                self.step(12, labels=side)
                self.assertEqual(self.nav.summary()["local_search"], "Red Vale")
                self.assertIsNone(self.nav.destination)
                self.step(15, labels=side)
                self.assertEqual(self.nav.destination, "Mud Burrow")
        self.assertIsNone(quest_destination("Defeat the monsters guarding the Rane of Power Travel to Mud Burrow"))

    def test_last_rune_does_not_select_mud_burrow(self):
        """Keep the last rune local. Không theo nhiệm vụ phụ khi còn phải nhặt rune cuối."""
        step = "Collect the last Rune of Power"
        side = [("Travel to Mud Burrow", 895, 229), ("Travel to Clearfell Encampment", 880, 260)]
        self.step(0, labels=side)
        self.assertEqual(self.nav.destination, "Mud Burrow")
        self.step(1, labels=[(step, 890, 199)] + side)
        self.assertEqual(self.nav.summary()["local_search"], "Red Vale")
        self.step(3, labels=side)
        self.assertIsNone(self.nav.destination)
        self.assertEqual(quest_destination("Rune of Power Travel to Mud Burrow"), "Mud Burrow")
        self.assertEqual(quest_destination(f"{step} Travel to the Red Vale"), "Red Vale")

    def test_rust_king_objective_blocks_secondary_travel_until_death(self):
        """Read the boss objective again after death. Đọc lại nhiệm vụ sau khi hồi sinh."""
        quest = "Defeat the Rust King to obtain the final Rune of Power"
        side = [("Travel to Mud Burrow", 891, 229)]
        self.step(0, labels=side)
        self.assertEqual(self.nav.destination, "Mud Burrow")
        self.step(1, labels=[(quest, 845, 199)] + side, detected_state=GameState.COMBAT)
        self.assertIsNone(self.nav.destination)
        self.assertEqual(self.nav.summary()["local_search"], "Red Vale")
        self.step(3, labels=side, detected_state=GameState.DEAD)
        self.assertIsNone(self.nav.summary()["local_search"])
        self.assertEqual(quest_destination("The Rust King Travel to Mud Burrow"), "Mud Burrow")

    def test_respawn_marker_needs_both_icons_and_a_pillar(self):
        """A weak marker by itself is unsafe. Dấu tương phản thấp cần xác nhận trụ và hai biểu tượng."""
        a = np.asarray(_frame()).copy()
        y, _, ref = next(row for row in _TRACKER if "Obelisks" in row[1])
        a[y, 934-4*len(ref):934, 1] += np.repeat(ref, 4).astype(np.uint8)
        a[96:102, 885:893] = 48
        a[98:100, 888:890] = (70, 60, 52)
        a[103:106, 893:896] = (25, 70, 150)
        a[95:99, 875:879] = (25, 70, 150)
        for i in range(4):
            self.assertEqual(self.step(i, Image.fromarray(a)).action, "wait")
        a[266:294, 540:544] = (25, 95, 165)
        acts = [self.step(i, Image.fromarray(a)) for i in range(4, 10)]
        self.assertTrue(any(act.key == "q" for act in acts))
        a[95:99, 875:879] = 35
        for i in range(10, 14):
            self.assertEqual(self.step(i, Image.fromarray(a)).action, "wait")

    def test_changed_quest_or_expired_label_clears_pending_gate(self):
        """The second reading must agree with a current quest. Hủy khi đổi nhiệm vụ hoặc chữ quá cũ."""
        im = _frame(gate=True)
        red = ("Find the entrance to the Red Vale", 845, 230)
        mud = ("Travel to Mud Burrow", 845, 198)
        gate = ("The Red Vale", 501, 196)
        self.step(0, im)
        self.step(1, im)
        self.step(2, im)
        self.step(3, im, [red, gate])
        self.assertIsNotNone(self.nav.pending)
        self.assertNotEqual(self.step(4, im, [mud, gate]).action, "move_click")
        self.assertIsNone(self.nav.pending)
        self.step(5, im, [red, gate])
        self.assertNotEqual(self.step(12, im, [red, gate]).action, "move_click")
        self.assertNotEqual(self.step(13, im, [gate]).action, "move_click")
        self.assertNotEqual(self.step(14, im, [red, gate], frame_age_ms=900).action, "move_click")

    def test_detour_and_rejoin_by_terrain(self):
        """Restart only reuses matching layouts. Chỉ dùng lại sơ đồ có địa hình khớp."""
        acts = [self.step(i, labels=[("PRIVATE_TEXT", 820, 220)]) for i in range(8)]
        self.assertEqual(acts[0].action, "wait")
        steps = [a for a in acts if a.key == "q"]
        self.assertGreaterEqual(len(steps), 4)
        self.assertGreater(len(set((a.x, a.y) for a in steps)), 1)
        self.assertGreater(self.nav.summary()["detours"], 0)
        self.step(8, _frame(17))
        self.assertGreater(self.nav.summary()["visited"], 1)
        self.nav.save()
        raw = self.nav.path.read_text()
        self.assertNotIn("PRIVATE_TEXT", raw)
        self.assertEqual(len(json.loads(raw)["charts"]), 1)
        self.nav = RouteMemory(self.root, True)
        self.step(9)
        self.step(10)
        self.assertEqual(self.nav.summary()["rejoined"], 1)
        self.nav.reset()
        self.step(11, _frame(seed=4))
        self.step(12, _frame(seed=4))
        self.assertEqual(self.nav.summary()["maps"], 2)
        self.assertEqual(len(self.nav.chart.visits), 1)
        self.nav = RouteMemory(self.root, False)
        self.assertEqual(self.nav.summary()["maps"], 0)
        self.nav.save()
        self.assertEqual(self.nav.path.read_text(), raw)

    def test_devourer_fight_does_not_send_player_back_to_red_vale(self):
        """Separate travel and boss stages. Tách bước tìm lối khỏi bước hạ boss."""
        q = [("Kill the Devourer", 880, 199), ("Travel to The Red Vale", 889, 227),
             ("Travel to Clearfell Encampment", 860, 280)]
        self.step(0, labels=q, detected_state=GameState.COMBAT)
        self.step(1, labels=q[1:])
        self.assertEqual(self.nav.summary()["local_search"], "Mud Burrow")
        self.assertEqual(self.nav.summary()["quest_step"], "Kill the Devourer")
        self.assertIsNone(self.nav.destination)
        self.step(7, labels=q[1:])
        self.assertIsNone(self.nav.summary()["quest_step"])
        self.assertEqual(self.nav.destination, "Red Vale")
        self.assertEqual(quest_destination("Travel to Mud Burrow. Kill the Devourer."), "Mud Burrow")

    def test_death_avoids_only_a_confirmed_branch_on_matching_terrain(self):
        """Rejoin the same map after loading. Nhận lại mốc sau hồi sinh, không áp sang vùng khác."""
        loc = dict(zone_name="The Red Vale", zone_confidence=.99)
        steps = [self.step(n, **loc) for n in range(3)]
        self.assertEqual(steps[-1].key, "q")
        original = self.nav.last_direction
        self.nav.confirmed(steps[-1], 2.25)
        self.step(3, detected_state=GameState.COMBAT, **loc)
        for n in (4, 5):
            dead = HudTelemetry(n, 960, 568, 0, 45, is_dead=True, detected_state=GameState.DEAD, **loc)
            self.nav.observe(dead, _frame(), [], n)
        self.assertEqual(self.nav.summary()["death_marks"], 1)
        self.assertEqual(self.nav.summary()["hazards"], 1)
        self.nav.save()
        self.nav = RouteMemory(self.root, True)
        self.step(6, is_loading=True)
        for n in range(7, 10):
            action = self.step(n, **loc)
        self.assertEqual(action.key, "q")
        distance = abs(self.nav.last_direction - original)
        self.assertGreater(min(distance, 16 - distance), 1)
        self.assertEqual(self.nav.summary()["danger_detours"], 0)
        self.nav.confirmed(action, 9.1)
        self.assertGreater(self.nav.summary()["danger_detours"], 0)
        for n in (11, 12):
            self.step(n, zone_name="Mud Burrow", zone_confidence=.99)
        self.assertFalse(self.nav.chart.hazards)
        for n in (13, 14):
            self.step(n, _frame(seed=4), **loc)
        self.assertFalse(self.nav.chart.hazards)
        self.assertEqual(self.nav.summary()["hazards"], 1)

    def test_ignore_stale_or_unconfirmed_death_location(self):
        """Do not learn from an unseen death. Bỏ đề xuất chưa gửi và ô cũ khi màn hình thay đổi."""
        for why in ("not_sent", "stale", "modal", "other_session", "weak", "blocked"):
            with self.subTest(why):
                self.nav = RouteMemory(self.root, False)
                for i in range(3):
                    step = self.step(i, map_session_id="a")
                if why != "not_sent":
                    self.nav.confirmed(step, 2.2)
                dead = HudTelemetry(4, 960, 568, 0, 20, detected_state=GameState.DEAD, is_dead=why != "weak",
                                    is_modal_open=why == "modal", captcha_detected=why == "blocked",
                                    map_session_id="b" if why == "other_session" else "a")
                self.nav.observe(dead, _frame(), [], 12 if why == "stale" else 4)
                self.assertEqual(self.nav.summary()["death_marks"], 0)

    def test_local_hazards_are_bounded_and_expire_on_real_steps(self):
        """Bound cache and widen a repeated failure. Giới hạn kho và tránh rộng hơn nếu chết lặp."""
        old = _Chart.read(dict(zone="", visits=[], gates={}, anchors=[]))
        self.assertFalse(old.hazards)
        for x in range(44):
            old.mark((x, 0), 0)
        old.mark((0, 0), 15)
        self.assertEqual(len(old.hazards), 32)
        self.assertEqual(old.risk((0, 0), (1, 1), 1), 0)
        old.mark((0, 0), 15)
        self.assertEqual(old.risk((0, 0), (1, 1), 1), 2)
        self.assertEqual(old.risk((0, 0), (-1, 0), 8), 0)
        self.assertEqual(old.risk((-1, 0), (1, 0), 0), 2)
        payload = old.public()
        payload["hazards"] += [[1, 1, 16, 2, 90], [1, 2], [-1, 0, 1, 2, 0], [True, 0, 1, 1, 96]]
        self.assertTrue(all(0 <= k[2] < 16 and v[1] > 0 for k, v in _Chart.read(payload).hazards.items()))
        for i in range(3):
            step = self.step(i)
        self.nav.chart.hazards[(0, 0, 4)] = 1, 1
        self.nav.confirmed(AgentAction("wait"), 2.15)
        self.assertEqual(self.nav.summary()["hazards"], 1)
        step = self.step(3)
        self.nav.confirmed(step, 3.15)
        self.assertFalse(self.nav.chart.hazards)

    def test_no_safe_exit_stops_repeated_retries(self):
        """Request review when every ray is unsafe. Nhường điều khiển khi mọi hướng đều nguy hiểm."""
        for i in range(3):
            self.step(i)
        for heading in range(0, 16, 2):
            self.nav.chart.mark((0, 0), heading)
        blocked = [self.step(i) for i in (3, 4, 5)]
        self.assertEqual([a.action for a in blocked], ["wait", "wait", "pause_human"])
        self.assertTrue(blocked[-1].safety_hold)

    def test_objective_requires_matching_plate_and_current_tracker(self):
        """No interaction from a name or color alone. Không bấm chỉ vì thấy tên hay màu."""
        a = np.asarray(_frame()).copy()
        a[192:199, 490:550:2] = (60, 120, 35)
        im = Image.fromarray(a)
        for label, task in (("Obelisk of Rust", "Investigate the Obelisks of Rust"),
                            ("Rune of Power", "Collect the last Rune of Power")):
            with self.subTest(label):
                self.nav.reset()
                obj = (label, 520, 195)
                tracker = (task, 867, 199)
                labels = [obj, tracker]
                for i in range(4):
                    self.assertNotEqual(self.step(i, _frame(), labels).action, "move_click")
                for i in range(4, 7):
                    self.assertNotEqual(self.step(i, im, [obj]).action, "move_click")
                self.assertEqual(self.step(7, im, labels).action, "wait")
                self.assertNotEqual(self.step(8, im, [tracker]).action, "move_click")
                self.assertEqual(self.step(9, im, labels).action, "wait")
                selected = self.step(10, im, labels)
                self.assertEqual((selected.action, selected.x, selected.y), ("move_click", 520, 195))
                self.assertNotEqual(self.step(11, im, labels).action, "move_click")
                self.assertNotEqual(self.step(12, im, labels).action, "move_click")

    def test_objective_is_blocked_under_threat_or_without_resources(self):
        """Block dim, covered, unsafe and ambiguous plates. Hủy khi nhãn bị che hoặc thiếu bình."""
        a = np.asarray(_frame()).copy()
        a[192:199, 490:550:2] = (60, 120, 35)
        im = Image.fromarray(a)
        labels = [("Obelisk of Rust", 520, 195), ("Investigate the Obelisks of Rust", 854, 199)]
        for more, conditions in (([], {"life_flask_pct": 15}), ([], {"hp_delta": -.5}),
                                 ([], {"incoming_threat": (1, 0, .95)}), ([], {"is_modal_open": True}),
                                 ([], {"ocr_age_ms": 702}),
                                 ([], {"frame_age_ms": 701}), ([], {"localization_status": "UNKNOWN"}),
                                 ([], {"zone_name": "Mud Burrow", "zone_confidence": .99}),
                                 ([("Obelisk of Rust", 462, 240)], {}), ([("Chest", 523, 196)], {})):
            self.nav.reset()
            actions = [self.step(i, im, labels + more, **conditions) for i in range(6)]
            self.assertFalse(any(action.action == "move_click" for action in actions))

    def test_death_mark_blocks_click_near_a_matched_exit(self):
        """Do not click around the hazard. Không dùng nhãn cổng để đi xuyên ô nguy hiểm."""
        im = _frame(gate=True)
        for n in range(3):
            self.step(n, im)
        self.nav.chart.mark((1, 0), 0)
        labels = [("Find the entrance to the Red Vale", 835, 224), ("The Red Vale", 507, 195)]
        for n in range(3, 8):
            self.assertNotEqual(self.step(n, im, labels).action, "move_click")
        self.assertIsNone(self.nav.pending)

    def test_safety_checks_for_q_and_loot(self):
        """Do not bypass the final movement gate. Không bỏ kiểm duyệt khi dùng Q."""
        gate = FinalActionSafetyGate()
        proposal = AgentAction(action="aim_and_key", key="q", x=562, y=289)
        tel = HudTelemetry(1, 960, 568, hp_pct=90, resource_pct=90, localization_status="UNKNOWN")
        self.assertEqual(gate.validate(proposal, tel, is_poe2=True).action, "wait")
        for n in range(4):
            self.step(n)
        for n, condition in enumerate(("is_dead", "pause_menu_open", "is_loading", "tab_overlay_open",
                                       "captcha_detected", "is_modal_open", "checkpoints_modal_open"), 4):
            self.assertEqual(self.step(n, detected_state=GameState.LOOT, **{condition: True}).action, "wait")
        blank = Image.new("RGB", (960, 568), (45, 45, 45))
        self.assertEqual(self.step(20, blank).action, "wait")
        for n in range(21, 25):
            no_marker = np.asarray(_frame()).copy()
            no_marker[98:100, 888:890] = 35
            self.assertEqual(self.step(n, Image.fromarray(no_marker)).action, "wait")
