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
from nextai_macos.poe2_route import RouteMemory, quest_destination, _tracker, _TRACKER, _PLATES, _doors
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
