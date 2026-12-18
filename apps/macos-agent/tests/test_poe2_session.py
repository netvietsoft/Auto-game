"""PoE 2 session regression tests. Kiểm tra hồi quy nhận diện và chưng cất PoE 2."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nextai_macos.core_loader import GameState, StagePlaybookStore, load_macos_profile
from nextai_macos.macos_runner import MacOSGameAgentRunner
from nextai_macos.poe2_memory import _CHECKPOINT_TEXT, _DEATH_TEXT, briefing, passive_death, read_observations
from nextai_agent.models import DetectedTarget, HudTelemetry
from nextai_agent.perception import Tier1VisionPerception
from nextai_agent.tactical_brain import HybridTacticalBrain


class SessionTests(unittest.TestCase):
    """No live input. Không phát sự kiện hệ điều hành."""

    def setUp(self):
        """Isolate each book. Mỗi bài thử dùng một sổ tay tạm."""
        self.profile = load_macos_profile("poe2_click_to_move")
        self.pid = self.profile.profile_id
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.store = StagePlaybookStore(self.root)
        self.path = self.root / "episodes" / (self.pid + ".json")

    def test_passive_review_needs_empty_life_both_texts_and_the_right_layout(self):
        """Only measured deaths enter the log. Đối chiếu cả nút và tiêu đề, loại cảnh tải."""
        a = np.zeros((568, 960, 3), dtype=np.uint8)
        a[390:407, 412:548, 0] = np.repeat(_DEATH_TEXT, 2) * 2
        sample = dict(state="COMBAT", hp_pct=0.0)
        self.assertFalse(passive_death(sample, Image.fromarray(a)))
        a[423:438, 428:548, 0] = np.repeat(_CHECKPOINT_TEXT, 2) * 3
        a[423:438, 428:548, 1] = np.repeat(_CHECKPOINT_TEXT, 2) * 2
        frame = Image.fromarray(a)
        self.assertTrue(passive_death(sample, frame))
        for key, value in (("state", "LOADING"), ("is_loading", True), ("is_modal_open", True), ("hp_pct", 1)):
            self.assertFalse(passive_death({**sample, key: value}, frame))
        self.assertFalse(passive_death(sample, frame.resize((1920, 972))))
        self.assertFalse(passive_death(sample, frame.convert("L")))
        a[390:407, 412:548] = a[390:407, 412:548][:, ::-1].copy()
        self.assertFalse(passive_death(sample, Image.fromarray(a)))

    def test_candidates_promote_without_duplicates_or_cross_profile_leaks(self):
        """Count real evidence, never prescribe the Diablo key. Không lẫn phím của Diablo."""
        row = {"state": "COMBAT", "hp_pct": 30}
        self.store.distill_episode_reflection(self.pid, [row], persist=True)
        self.assertEqual(briefing(self.store, self.pid), [])
        self.store.distill_episode_reflection(self.pid, [row, row], persist=True)
        self.assertIn("phím 1", " ".join(briefing(self.store, self.pid)))
        self.assertEqual(briefing(self.store, "poe2_campaign_wasd"), [])
        self.store.distill_episode_reflection(self.pid, [row], persist=True)
        data = json.loads(self.path.read_text())
        self.assertEqual((data["sessions"], data["totals"]["low_hp"]), (3, 4))
        self.assertEqual(len(data["errors_to_avoid"]), 1)
        self.assertFalse(data["candidates"])
        self.assertFalse((self.root / (self.pid + ".json")).exists())

    def test_no_false_victory_no_false_low_life(self):
        """Loading, death and idle frames cannot imply a win. Không bịa kết quả khi tải hoặc chết."""
        rows = [{"state": "COMBAT", "hp_pct": 90}] * 6 + [{"state": "LOADING", "hp_pct": 0}] * 5
        self.assertEqual(self.store.distill_episode_reflection(self.pid, rows), [])
        self.assertFalse(self.path.exists())
        self.store.distill_episode_reflection(self.pid, rows + [{"state": "DEAD"}] * 7, True)
        data = json.loads(self.path.read_text())
        self.assertEqual((data["totals"]["deaths"], data["totals"]["low_hp"]), (1, 0))
        self.assertEqual(data["verified_rules"], [])

    def test_fast_respawn_is_not_a_confirmed_death(self):
        """Treat a missed banner as uncertain. Không gộp suy đoán vào số lần chết."""
        empty = {"state": "COMBAT", "hp_pct": 0}
        full = {"state": "NAVIGATION", "hp_pct": 98}
        load = {"state": "LOADING"}
        rows = [empty, empty, load, load, full, full, load, full, empty, load, full]
        rows += [empty, empty, load, *read_observations(['{"state":"navigation"}'])]
        self.assertFalse(self.store.distill_episode_reflection(self.pid, rows, True))
        counts = json.loads(self.path.read_text())["last_session"]
        self.assertEqual((counts["deaths"], counts["possible_respawns"]), (0, 1))
        dead = {"state": "DEAD"}
        self.store.distill_episode_reflection(self.pid, [dead, empty, dead, empty, empty, load, full], True)
        counts = json.loads(self.path.read_text())["last_session"]
        self.assertEqual((counts["deaths"], counts["possible_respawns"]), (1, 0))

    def test_no_stuck_lesson_from_damage(self):
        """Require sustained stationary navigation. Bỏ mẫu đứng ngắn hoặc mất máu."""
        rows = [dict(state="NAVIGATION", hp_pct=hp, is_stuck=True) for hp in (90, 65, 32, 32, 6.8, 6.8, 6.8, 6.8)]
        self.assertFalse(self.store.distill_episode_reflection(self.pid, rows, True))
        self.assertEqual(json.loads(self.path.read_text())["last_session"]["stuck"], 0)
        self.store.distill_episode_reflection(self.pid, [rows[0]] * 4, True)
        self.assertEqual(json.loads(self.path.read_text())["last_session"]["stuck"], 4)

    def test_bridge_accepts_only_hud_fields(self):
        """Keep free text out of shared memory. Loại nội dung tự do trước khi ghi kho."""
        rows = read_observations(['{"state":"combat","hp_pct":24,"ocr":"private","key":"q"}'])
        self.assertEqual(rows[0]["state"], "COMBAT")
        self.assertNotIn("ocr", rows[0])
        with self.assertRaises(ValueError):
            read_observations(['{"state":"combat","hp_pct":-3}'])

    def test_load_and_use_verified_constraints_before_offline_decisions(self):
        """One read per run, never use Q to attack in the observed setup. Chỉ dùng ô đã kiểm tra."""
        brain = HybridTacticalBrain(self.profile, enable_backend_vlm=False)
        brain.load_session_lessons(mac_live=True)
        tel = HudTelemetry(1, 960, 568, hp_pct=57, resource_pct=90, hp_delta=-5,
                           ready_skills=["q", "w", "t"], detected_state=GameState.COMBAT)
        with patch.object(brain.playbook_store, "load_playbook", side_effect=AssertionError("hot path I/O")):
            self.assertEqual(brain.decide(tel, now_s=10).key, "1")
            tel.hp_pct = 85
            tel.enemies = [DetectedTarget("enemy", 570, 311, label="enemy_healthbar")]
            self.assertEqual(brain.decide(tel, now_s=13).key, "w")
            self.assertIn("Miller", str(brain.stage_context(GameState.COMBAT)))
            self.assertEqual(tel.ready_skills, ["q", "w", "t"])
        self.assertNotIn("Miller", str(StagePlaybookStore().retrieve_stage_context("macos_poe2_farm", "COMBAT")))

    def test_thin_hp_bars_survive_grid_seams_and_exclude_fire(self):
        """Synthetic window coordinates. Thanh ngắn, sát lưới và cạnh lửa."""
        arr = np.full((568, 960, 3), 22, dtype=np.uint8)
        arr[:28] = 230
        arr[42:51, 390:531] = (136, 33, 23)
        arr[182:184, 521:545] = (90, 29, 22)
        arr[280:282, 420:434] = (87, 24, 20)
        arr[240:252, 400:425] = (190, 24, 17)
        arr[223:225, 520:553] = (230, 161, 20)
        # A lit wooden beam can resemble a faint red bar. Gỗ gần lửa có thể trông như vạch máu.
        arr[300:302, 551:575] = (88, 44, 39)
        arr[302:308, 551:575] = (104, 78, 49)
        arr[104:106, 725:749] = (148, 28, 20)
        for scale in (1, 2):
            vision = Tier1VisionPerception(self.profile)
            tel = vision.analyze(Image.fromarray(arr.repeat(scale, axis=0).repeat(scale, axis=1)))
            self.assertEqual([(e.x, e.y) for e in tel.enemies], [(433*scale, 312*scale), (534*scale, 214*scale)])
            self.assertTrue(tel.debug_meta["active_target_visible"])
        arr[90:] = 22
        tel = vision.analyze(Image.fromarray(arr))
        self.assertFalse(tel.enemies)
        self.assertEqual(tel.detected_state, GameState.COMBAT)

    def test_map_displacement_rejects_weak_evidence(self):
        """Test both move directions. Kiểm tra dấu độ lệch và bản đồ không khớp."""
        a = np.zeros((568, 960, 3), dtype=np.uint8)
        b = np.zeros_like(a)
        rng = np.random.default_rng(81)
        pattern = rng.integers(25, 80, (28, 44, 3), dtype=np.uint8)
        a[68:96, 870:914] = pattern
        b[80:108, 841:885] = pattern
        b[0:28] = 240
        signature = Tier1VisionPerception.poe2_map_signature
        register = Tier1VisionPerception.match_poe2_map
        left, right = signature(a), signature(b)
        self.assertEqual(register(left, right)[1:], (29, -12))
        self.assertEqual(register(right, left)[1:], (-29, 12))
        self.assertIsNone(register(left, signature(np.zeros_like(b))))
        b[40:162, 822:956] = rng.integers(0, 80, (122, 134, 3), dtype=np.uint8)
        self.assertIsNone(register(left, signature(b)))
        with self.assertRaises(ValueError):
            signature(a[28:])

    def test_black_wall_below_enemy_bar(self):
        """Ignore hidden bodies, retain visible neighbours. Loại quái khuất, giữ quái cạnh bên."""
        frame = np.full((568, 960, 3), 23, dtype=np.uint8)
        frame[235:237, 567:593] = frame[235:237, 447:473] = (88, 23, 22)
        frame[249:290, 557:612] = (5, 4, 6)
        for scale in (1, 2):
            targets = Tier1VisionPerception._window_enemy_bars(frame.repeat(scale, 0).repeat(scale, 1))
            self.assertEqual([(e.x, e.y) for e in targets], [(460*scale, 267*scale)])

    def test_dark_title_keeps_life_and_target_calibration(self):
        """A theme change must not hide targets. Giữ số đo khi Mac tự đổi giao diện."""
        arr = np.full((568, 960, 3), 23, dtype=np.uint8)
        arr[479:552, 52:77] = (97, 25, 19)
        arr[182:184, 521:545] = (90, 29, 22)
        for color, ink in ((238, 48), (51, 190)):
            arr[:28] = color
            arr[10:18, 441:519:3] = ink
            for scale in (1, 2):
                image = Image.fromarray(arr.repeat(scale, 0).repeat(scale, 1))
                tel = Tier1VisionPerception(self.profile).analyze(image)
                self.assertGreater(tel.hp_pct, 94)
                self.assertEqual([(e.x, e.y) for e in tel.enemies], [(534*scale, 214*scale)])
        for color in (0, 51):
            arr[:28] = color
            self.assertFalse(Tier1VisionPerception._poe2_title_bar(arr[:28]))

    def test_blue_loot_has_a_dark_nameplate(self):
        """Blue ground labels and shrine glow. Phân biệt nhãn xanh với trụ phát sáng."""
        arr = np.full((568, 960, 3), 13, dtype=np.uint8)
        arr[305:310, 441:536:2] = (78, 83, 126)
        arr[144:175, 290:360] = (63, 73, 181)
        arr[199:205, 810:908:2] = (78, 83, 126)
        items = Tier1VisionPerception._window_magic_loot(arr)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].label, "magic_ground_label")
        self.assertLess(abs(items[0].x - 488), 3)
        self.assertLess(abs(items[0].y - 307), 3)

    def test_no_blind_slams_and_skill_recovery(self):
        """Reacquire instead of aiming at a phantom boss. Không tự đoán vị trí từ thanh trên."""
        brain = HybridTacticalBrain(self.profile, enable_backend_vlm=False)
        brain.load_session_lessons(mac_live=True)
        tel = HudTelemetry(1, 960, 568, hp_pct=91, resource_pct=88, hp_delta=-4,
                           ready_skills=["q", "w", "e", "r"], detected_state=GameState.COMBAT)
        self.assertEqual(brain.decide(tel, now_s=10).action, "wait")
        tel.enemies = [DetectedTarget("boss", 499, 238, label="active_target_bar")]
        self.assertEqual(brain.decide(tel, now_s=11).action, "wait")
        tel.enemies = [DetectedTarget("enemy", 448, 302, label="enemy_healthbar")]
        first = brain.decide(tel, now_s=12)
        self.assertEqual((first.key, first.x, first.y), ("r", 448, 302))
        self.assertEqual(brain.decide(tel, now_s=12.2).action, "wait")
        self.assertEqual(brain.decide(tel, now_s=13).key, "e")
        self.assertEqual(brain.decide(tel, now_s=14.2).key, "w")
        tel.hp_pct = 40
        self.assertEqual(brain.decide(tel, now_s=14.3).key, "1")
        tel.enemies.clear()
        tel.hp_pct = 92
        tel.incoming_threat = (433, 250, 600)
        self.assertEqual(brain.decide(tel, now_s=17).key, "r")

    def test_earthquake_without_a_body_stays_near_player(self):
        """Hit direction is not a body. Không đuổi một vệt chuyển động trên màn hình."""
        brain = HybridTacticalBrain(self.profile, enable_backend_vlm=False)
        brain.load_session_lessons(mac_live=True)
        tel = HudTelemetry(1, 960, 568, hp_pct=89, resource_pct=88, hp_delta=-6,
                           ready_skills=["q", "w", "e", "r"], detected_state=GameState.COMBAT)
        tel.incoming_threat = (676, 355, 550)
        action = brain.decide(tel, now_s=12)
        self.assertEqual(action.key, "r")
        self.assertLessEqual(np.hypot(action.x - 480, action.y - 267), 28)
        self.assertGreater(action.x, 480)
        self.assertEqual(brain.decide(tel, now_s=13.9).action, "wait")
        tel.hp_delta = 0
        self.assertEqual(brain.decide(tel, now_s=18).action, "wait")

    def test_surrounded_warrior_avoids_charging(self):
        """Aim into the pack. Khi bị vây, tránh lao đi trong lúc đợi R."""
        brain = HybridTacticalBrain(self.profile, enable_backend_vlm=False)
        brain.load_session_lessons(mac_live=True)
        tel = HudTelemetry(1, 960, 568, hp_pct=93, resource_pct=90,
                           ready_skills=["w", "e", "r"], detected_state=GameState.COMBAT)
        tel.enemies = [DetectedTarget("enemy", x, y, label="enemy_healthbar")
                       for x, y in ((443, 285), (507, 306), (490, 240), (670, 344))]
        action = brain.decide(tel, now_s=12)
        self.assertEqual((action.key, action.x, action.y), ("r", 480, 277))
        self.assertEqual(brain.decide(tel, now_s=13.9).action, "hold_attack")
        tel.enemies = [DetectedTarget("enemy", 723, 353, label="enemy_healthbar")]
        self.assertEqual(brain.decide(tel, now_s=19).action, "wait")

    def test_bramble_body_requires_label_and_roll_needs_a_flash(self):
        """No attack on a bar or violet light alone. Cần cả tên và cụm thân để nhắm."""
        frame = np.zeros((568, 960, 3), dtype=np.uint8)
        frame[209:238, 534:568] = (63, 45, 87)
        detect = Tier1VisionPerception.bramble_signals
        self.assertEqual(detect(frame), (None, None))
        frame[42, 442:518, 1] = np.repeat(Tier1VisionPerception._BRAMBLE_LABEL, 2)
        body, flash = detect(frame)
        self.assertIsNone(flash)
        assert body is not None
        self.assertEqual((body.label, body.x, body.y), ("brambleghast_body", 550, 232))
        brain = HybridTacticalBrain(self.profile, enable_backend_vlm=False)
        brain.load_session_lessons(mac_live=True)
        tel = HudTelemetry(1, 960, 568, hp_pct=92, resource_pct=85, enemies=[body],
                           ready_skills=["w", "e", "r"], detected_state=GameState.COMBAT)
        first = brain.decide(tel, now_s=12)
        self.assertEqual((first.key, first.x, first.y), ("r", body.x, body.y))
        frame[209:238, 534:568] = 0
        self.assertEqual(detect(frame), (None, None))
        frame[189:202, 511:526] = (103, 49, 203)
        self.assertEqual(detect(frame), (None, (518, 195)))
        tel.enemies.clear()
        tel.debug_meta["bramble_flash"] = detect(frame)[1]
        evade = brain.decide(tel, now_s=12.3)
        self.assertEqual((evade.action, evade.key), ("aim_and_key", "space"))
        self.assertGreater(evade.y, 265)
        self.assertEqual(brain.decide(tel, now_s=12.6).action, "wait")
        self.assertEqual(detect(frame[::2, ::2]), (None, None))
        frame[40:50] = 0
        self.assertEqual(detect(frame), (None, None))

    def test_frontier_needs_a_consistent_direction(self):
        """Skip small icons and opposing edges. Không theo chấm xanh hoặc hai viền đối xứng."""
        img = np.zeros((568, 960, 3), dtype=np.uint8)
        direction = Tier1VisionPerception.poe2_frontier_heading
        img[95:104, 925:934] = [49, 63, 76]
        self.assertIsNone(direction(img))
        img[81:120, 925:928] = [49, 63, 76]
        east = direction(img)
        self.assertIsNotNone(east)
        assert east is not None
        self.assertGreater(east[0], .95)
        img[81:120, 850:853] = [49, 63, 76]
        self.assertIsNone(direction(img))
        self.assertIsNone(direction(img[::2, ::2]))
        img[40:160, 823:955] = [49, 63, 76]
        self.assertIsNone(direction(img))

    def test_two_handed_mace_recovery(self):
        """Changing sets alters the animation time. Đổi bộ vũ khí phải tính lại thời gian hồi chiêu đánh."""
        img = np.zeros((540, 960, 3), dtype=np.uint8)
        icon = np.array([[117, 200, 248, 220], [210, 134, 172, 202],
                         [169, 227, 138, 173], [129, 177, 201, 194]])
        img[479:495, 769:785, 0] = icon.repeat(4, 0).repeat(4, 1)
        self.assertTrue(Tier1VisionPerception._mac_slow_mace(img))
        self.assertFalse(Tier1VisionPerception._mac_slow_mace(img // 2))
        self.assertFalse(Tier1VisionPerception._mac_slow_mace(img[::2]))
        brain = HybridTacticalBrain(self.profile, enable_backend_vlm=False)
        brain.load_session_lessons(mac_live=True)
        tel = HudTelemetry(1, 960, 568, hp_pct=96, resource_pct=85, ready_skills=["r", "e", "w"],
                           enemies=[DetectedTarget("enemy", 430, 240, label="enemy_healthbar")],
                           debug_meta={"slow_mace": True}, detected_state=GameState.COMBAT)
        for time_s, key in [(10., "r"), (11.2, "e"), (12.6, "w")]:
            self.assertEqual(brain.decide(tel, now_s=time_s).key, key)
            self.assertEqual(brain.decide(tel, now_s=time_s + 1.0).action, "wait")
        tel.hp_pct = 46
        self.assertEqual(brain.decide(tel, now_s=14).key, "1")

    def test_fire_warning_with_damage(self):
        """Ignore gold buffs and menu frames. Bỏ qua hiệu ứng tốt và màn hình tạm dừng."""
        hud = np.zeros((540, 960, 3), dtype=np.uint8)
        hud[6:24, 9:25] = [180, 72, 21]
        self.assertFalse(Tier1VisionPerception._mac_fire_warning(hud))
        hud[51:65, 8:22] = [175, 78, 21]
        self.assertTrue(Tier1VisionPerception._mac_fire_warning(hud))
        self.assertFalse(Tier1VisionPerception._mac_fire_warning(hud[::2]))
        brain = HybridTacticalBrain(self.profile, enable_backend_vlm=False)
        brain.load_session_lessons(mac_live=True)
        tel = HudTelemetry(1, 960, 568, hp_pct=77, hp_delta=-8, resource_pct=87,
                           enemies=[DetectedTarget("enemy", 538, 261, label="enemy_healthbar")],
                           ready_skills=["w", "e"], detected_state=GameState.COMBAT,
                           debug_meta={"fire_warning": True})
        tel.pause_menu_open = True
        self.assertEqual(brain.decide(tel, now_s=9).action, "wait")
        tel.pause_menu_open = False
        self.assertEqual(brain.decide(tel, now_s=10).key, "1")
        roll = brain.decide(tel, now_s=10.15)
        self.assertEqual((roll.action, roll.key), ("aim_and_key", "space"))
        self.assertLess(roll.x, 480)
        self.assertEqual(brain.decide(tel, now_s=10.9).action, "wait")
        tel.hp_delta = 0
        self.assertEqual(brain.decide(tel, now_s=13).action, "wait")

    def test_mana_occluded_by_skill_tooltip(self):
        """Don't waste charges outside combat. Giữ bình mana khi đang xem kỹ năng."""
        brain = HybridTacticalBrain(self.profile, enable_backend_vlm=False)
        brain.load_session_lessons(mac_live=True)
        tel = HudTelemetry(1, 960, 568, hp_pct=96, resource_pct=6, detected_state=GameState.NAVIGATION)
        self.assertNotEqual(brain.decide(tel, now_s=5).key, "2")
        tel.detected_state = GameState.COMBAT
        self.assertEqual(brain.decide(tel, now_s=6).key, "2")

    def test_briefing_respects_the_observed_controls(self):
        """Avoid conflicting skill instructions. Không trộn phím của hồ sơ WASD."""
        book = StagePlaybookStore()
        lines = briefing(book, self.pid)
        self.assertEqual(len(lines), len(set(lines)))
        self.assertIn("Q chỉ đi", str(book.retrieve_stage_context(self.pid, "combat", max_errors=1)))
        notes = "\n".join(lines)
        for tip in ("Q chỉ đi", "W Rolling Slam", "Miller", "Mud Burrow", "Mana Flask", "Control + Space", "Out of Flasks",
                    "Mud Simulacrum", "Travel to Mud Burrow", "R Earthquake", "Well", "Scroll of Wisdom",
                    "Varric", "Forest Outpost", "Wretched Rattler", "Straw Sandals", "Oak Greathammer", "Red Vale"):
            self.assertIn(tip, notes)
        for key in ("WASD", "W/A/S/D", "Q/E/R/T", "Rolling Slam (Q)"):
            self.assertNotIn(key, notes)
        self.assertIn("WASD", str(book.session_playbook("poe2_campaign_wasd")))

    def test_handoff_includes_every_verified_profile_lesson(self):
        """Retain older zone notes at handoff. Giữ cả bài cũ khi cùng vùng có thêm chiến thuật."""
        store = StagePlaybookStore()
        snapshot = store.session_playbook(self.pid)
        lines = briefing(store, self.pid)
        for bucket in ("verified_rules", "errors_to_avoid", "stage_tactics"):
            for item in snapshot[bucket]:
                if self.pid in item.get("profile_ids", []):
                    with self.subTest(lesson=item["lesson_id"]):
                        self.assertEqual(sum(item["summary"] in line for line in lines), 1)
        for stage, text in (("brambleghast", "chớp tím"), ("new_recruits", "Ezomyte"),
                            ("grelwood_supplies", "14 Supplies")):
            ctx = store.retrieve_stage_context(self.pid, stage, snapshot=snapshot)
            self.assertIn(text, " ".join(ctx["best_practices"]))
            self.assertNotIn(text, " ".join(briefing(store, "poe2_campaign_wasd")))
        self.assertLessEqual(len(store.retrieve_stage_context(self.pid, "clearfell")["best_practices"]), 4)

    def test_mac_runner_writes_session_when_active_only(self):
        """Exercise the production lifecycle with mock input. Thử vòng đời thật bằng đầu vào giả."""
        runner = MacOSGameAgentRunner(self.profile, mode="live", enable_backend=False,
                                      quartz_backend=Mock(), target_fps=60)
        runner.playbook_store = runner.brain.playbook_store = self.store
        runner.takeover.poll_events = Mock(return_value=dict(emergency_triggered=False,
                                             toggle_triggered=False, human_moved_mouse=False))
        runner.focus_guard.activate_target_window = Mock()
        runner.focus_guard.is_target_foreground = Mock(return_value=(True, {"rect": (0, 0, 960, 568)}))
        runner.controller.sync_cursor_from_os = Mock()
        runner.execute_action = Mock()
        runner.perception.analyze = Mock(return_value=HudTelemetry(
            1, 960, 568, hp_pct=35, resource_pct=50, detected_state=GameState.COMBAT))
        capture = Mock()
        capture.grab.return_value = Image.new("RGB", (960, 568))
        args = dict(skip_permission_check=True, capture_override=capture)
        runner.run_live(start_active=False, max_cycles=1, **args)
        self.assertFalse(self.path.exists())
        report = runner.run_live(start_active=True, max_cycles=3, **args)
        self.assertEqual(report["errors"], 0)
        self.assertTrue(report["distilled_reflections"][0]["promoted"])
        self.assertEqual(json.loads(self.path.read_text())["totals"]["low_hp"], 3)
        runner.run_live(start_active=False, max_cycles=1, **args)
        self.assertIn("phím 1", str(runner.brain.stage_context(GameState.COMBAT)))

    def test_missing_hud_vs_real_checkpoint(self):
        """Deny blind revival. Không bấm hồi sinh chỉ vì một mảng đỏ."""
        vision = Tier1VisionPerception(self.profile)
        arr = np.zeros((568, 960, 3), dtype=np.uint8)
        arr[:28] = 235
        arr[28:460] = 50
        arr[388:401, 405:550] = (155, 24, 31)
        t = vision.analyze(Image.fromarray(arr), frame_index=0)
        self.assertTrue(t.is_loading)
        self.assertFalse(t.is_dead)
        arr[29:] //= 3
        arr[480:550, 875:929] = (20, 30, 190)
        arr[388:401, 405:550] = (153, 20, 19)
        t = vision.analyze(Image.fromarray(arr), frame_index=1)
        self.assertFalse(t.is_dead or t.is_loading or t.is_modal_open)
        arr[428:433, 427:551:2] = (185, 164, 112)
        t = vision.analyze(Image.fromarray(arr), frame_index=2)
        self.assertTrue(t.is_dead)
        act = HybridTacticalBrain(self.profile, enable_backend_vlm=False).decide(t)
        self.assertEqual((act.x, act.y), (480, 430))

    def test_atomic_failure_preserves_book(self):
        """Reject invalid metrics safely. Không mất tệp cũ khi dữ liệu sai."""
        fp = self.store.save_playbook(self.pid, {"ok": True})
        with self.assertRaises(ValueError):
            self.store.save_playbook(self.pid, {"bad": float("nan")})
        self.assertEqual(json.loads(fp.read_text()), {"ok": True})
