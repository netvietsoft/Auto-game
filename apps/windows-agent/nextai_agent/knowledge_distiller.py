"""
Stage Playbook Store & Safety-Gated Knowledge Distiller (Tier-1 Declarative Distillation).
Kho Sổ tay Chiến thuật theo Ải & Bộ Chưng cất Tri thức có Cổng Kiểm định An toàn (TASK-048).

Design Principles / Nguyên tắc thiết kế:
- Stores structured per-profile/per-stage playbooks (`verified_rules`, `errors_to_avoid`, `stage_tactics`, `candidates`).
- New lessons extracted from gameplay episodes or reflection enter `candidates` first and MUST pass
  `SafetyCriticGate` (rejecting any CAPTCHA/anti-cheat bypass or conflicting unsafe rule) + evidence threshold
  before being promoted to `verified_rules` / `errors_to_avoid`.
- Selective Top-K retrieval keeps Tier-2 Vision-LLM context compact and token-efficient.
"""

from __future__ import annotations

import json
import os
import tempfile
import re
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

PLAYBOOKS_DIR = Path(__file__).resolve().parent.parent / "playbooks"

# Hard compliance filter — NEVER allow distilled lessons that attempt to bypass CAPTCHA or anti-cheat
# Bộ lọc tuân thủ tuyệt đối — không bao giờ chấp nhận bài học liên quan vượt CAPTCHA hoặc anti-cheat
UNSAFE_LESSON_PATTERNS = re.compile(
    r"(?:bypass\s+captcha|solve\s+captcha|anti[- ]?cheat\s+bypass|memory\s+inject|"
    r"hook\s+kernel|spoof\s+hwid|disable\s+defender|crack\s+license|vượt\s+captcha|phá\s+anti[- ]?cheat)",
    re.IGNORECASE,
)


@dataclass
class DistilledLesson:
    """One structured lesson distilled from gameplay experience or human video analysis.
    Một bài học có cấu trúc được chưng cất từ kinh nghiệm chơi game hoặc phân tích video.
    """

    lesson_id: str
    kind: str  # "best_practice" | "error_to_avoid" | "stage_tactic"
    stage_tags: List[str]
    summary: str
    recommended_action: str
    evidence_frames: int = 1
    source: str = "episode_reflection"  # "video_analysis" | "episode_reflection" | "human_demo" | "teacher_vlm"
    verified: bool = False
    created_at: str = field(default_factory=lambda: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class SafetyCriticGate:
    """Independent verification gate preventing unverified or non-compliant lessons from polluting knowledge.
    Cổng phản biện & kiểm định độc lập: ngăn bài học chưa kiểm chứng hoặc vi phạm an toàn lọt vào kho chuẩn.
    """

    def __init__(self, min_evidence_frames: int = 3):
        self.min_evidence_frames = max(1, int(min_evidence_frames))

    def review(self, lesson: DistilledLesson) -> Tuple[bool, str]:
        """Return (approved_for_promotion, reason) / Trả về (đạt chuẩn thăng hạng hay không, lý do)."""
        blob = f"{lesson.summary} {lesson.recommended_action}"
        if UNSAFE_LESSON_PATTERNS.search(blob):
            return False, "REJECTED_COMPLIANCE: Unsafe anti-cheat or CAPTCHA bypass instruction detected"
        if len(lesson.summary.strip()) < 10:
            return False, "REJECTED_QUALITY: Lesson summary too short to be actionable"
        if lesson.kind not in ("best_practice", "error_to_avoid", "stage_tactic"):
            return False, f"REJECTED_SCHEMA: Unsupported lesson kind '{lesson.kind}'"
        if lesson.evidence_frames < self.min_evidence_frames:
            return (
                False,
                f"HELD_CANDIDATE: Needs >= {self.min_evidence_frames} evidence frames (has {lesson.evidence_frames})",
            )
        return True, "APPROVED: Passed compliance, quality, and evidence thresholds"


# Source of the only prose accepted for automatic sync. Chỉ đồng bộ các thông điệp cố định này.
POE2_PATTERNS = (
    ("low_hp", "combat", "Máu xuống thấp khi giao tranh.",
     "Kiểm tra bình máu phím 1 và né bằng Space khi gặp đòn mạnh."),
    ("stuck", "navigation", "Chuyển động thấp khi dò đường.",
     "Dừng lặp hướng cũ, đối chiếu vật cản và nhánh chưa khám phá trên bản đồ."),
    ("deaths", "dead", "Đã gặp màn hình tử vong.",
     "Chỉ hồi sinh khi thấy nút checkpoint. Đợi tải xong rồi kiểm tra lại máu."),
)


class StagePlaybookStore:
    """Loads, queries, reflects, and updates verified per-game/per-stage playbooks on disk.
    Quản lý nạp, truy xuất chọn lọc Top-K và cập nhật Sổ tay chiến thuật cho từng game/ải.
    """

    def __init__(self, playbooks_dir: Optional[Path] = None, min_evidence_frames: int = 3):
        self.playbooks_dir = Path(playbooks_dir) if playbooks_dir else PLAYBOOKS_DIR
        self.critic = SafetyCriticGate(min_evidence_frames=min_evidence_frames)

    def _playbook_path(self, profile_id: str) -> Path:
        safe_id = re.sub(r"[^a-zA-Z0-9_-]+", "_", profile_id).strip("_") or "default"
        return self.playbooks_dir / f"{safe_id}.json"

    def load_playbook(self, profile_id: str) -> Dict[str, Any]:
        """Load playbook JSON for profile_id (falling back to alias or empty structured shell).
        Nạp sổ tay chiến thuật cho hồ sơ (hỗ trợ ánh xạ tên replay -> hồ sơ gốc).
        """
        candidates = [profile_id]
        if "diablo4" in profile_id.lower() and profile_id != "diablo4_arpg_farm":
            candidates.append("diablo4_arpg_farm")
        if "poe2" in profile_id.lower() and profile_id != "poe2_campaign_wasd":
            candidates.append("poe2_campaign_wasd")
        if "news_reader" in profile_id.lower() and profile_id != "web_news_reader":
            candidates.append("web_news_reader")

        for pid in candidates:
            fp = self._playbook_path(pid)
            if fp.is_file():
                return json.loads(fp.read_text(encoding="utf-8-sig"))

        return {
            "profile_id": profile_id,
            "version": "1.0",
            "verified_rules": [],
            "errors_to_avoid": [],
            "stage_tactics": [],
            "candidates": [],
        }

    def save_playbook(self, profile_id: str, data: Dict[str, Any]) -> Path:
        """Persist playbook atomically in UTF-8 JSON / Lưu sổ tay chiến thuật dưới dạng JSON chuẩn."""
        self.playbooks_dir.mkdir(parents=True, exist_ok=True)
        fp = self._playbook_path(profile_id)
        # Readers see either complete version. Không để lần ghi lỗi làm hỏng sổ tay.
        # Close temp handle before unlink/replace & force LF for Windows/macOS canonical byte parity.
        tmp = tempfile.NamedTemporaryFile(dir=fp.parent, delete=False, mode="w", encoding="utf-8", newline="\n")
        tmp_path = Path(tmp.name)
        try:
            with tmp:
                json.dump(data, tmp, indent=2, ensure_ascii=False, allow_nan=False)
                tmp.write("\n")
            os.replace(tmp_path, fp)
        finally:
            tmp_path.unlink(missing_ok=True)
        return fp

    def propose_lesson(
        self,
        profile_id: str,
        lesson: DistilledLesson,
        auto_promote: bool = True,
        persist: bool = True,
    ) -> Dict[str, Any]:
        """Submit a newly distilled lesson through SafetyCriticGate; promote only if verified.
        Đưa bài học mới chưng cất qua Cổng kiểm định an toàn; chỉ đưa vào kho chuẩn khi đạt đủ bằng chứng.
        """
        pb = self.load_playbook(profile_id)
        approved, verdict = self.critic.review(lesson)

        if verdict.startswith("REJECTED_"):
            return {"accepted": False, "promoted": False, "verdict": verdict, "lesson_id": lesson.lesson_id}

        target_bucket = "candidates"
        if approved and auto_promote:
            lesson.verified = True
            target_bucket = (
                "errors_to_avoid" if lesson.kind == "error_to_avoid"
                else "stage_tactics" if lesson.kind == "stage_tactic"
                else "verified_rules"
            )
        else:
            lesson.verified = False

        bucket = pb.setdefault(target_bucket, [])
        # Deduplicate by lesson_id or identical summary
        if not any(
            (item.get("lesson_id") == lesson.lesson_id or item.get("summary") == lesson.summary)
            for item in bucket
        ):
            bucket.append(lesson.to_dict())

        if persist:
            self.save_playbook(profile_id, pb)

        return {
            "accepted": True,
            "promoted": lesson.verified,
            "bucket": target_bucket,
            "verdict": verdict,
            "lesson_id": lesson.lesson_id,
        }

    def session_playbook(self, profile_id: str) -> Dict[str, Any]:
        """Merge the shared book and verified profile experience once per session.
        Nạp sổ tay chung và kinh nghiệm đã kiểm chứng của đúng hồ sơ vào đầu phiên.
        """
        book = self.load_playbook(profile_id)
        history: Dict[str, Any] = {}
        if "poe2" in profile_id.lower():
            path = self.playbooks_dir / "episodes" / self._playbook_path(profile_id).name
            if path.is_file():
                history = json.loads(path.read_text(encoding="utf-8-sig"))
        for bucket in ("verified_rules", "errors_to_avoid", "stage_tactics"):
            book[bucket] = [
                row for row in history.get(bucket, []) + book.get(bucket, [])
                if row.get("verified") is True
                and (not row.get("profile_ids") or profile_id in row["profile_ids"])
                and profile_id not in row.get("excluded_profile_ids", [])
            ]
        return book

    def retrieve_stage_context(
        self,
        profile_id: str,
        state_name: str,
        max_rules: int = 4,
        max_errors: int = 3,
        *,
        snapshot: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, List[str]]:
        """Selectively retrieve top-K verified rules & errors_to_avoid relevant to the current game state.
        Truy xuất chọn lọc Top-K quy tắc và lỗi cần tránh phù hợp trạng thái hiện tại để tiết kiệm token VLM.
        """
        pb = snapshot if snapshot is not None else self.session_playbook(profile_id)
        tag = state_name.strip().lower()

        def _score_and_pick(items: Sequence[Dict[str, Any]], limit: int) -> List[str]:
            scored: List[Tuple[int, str]] = []
            for it in items:
                tags = [str(t).lower() for t in (it.get("stage_tags") or [])]
                score = 2 if tag in tags else (1 if ("global" in tags or not tags) else 0)
                if score > 0:
                    # Prefer observed controls over generic tactics for other zones.
                    # Ưu tiên bộ phím đã thấy trong đúng hồ sơ, rồi mới đến mẹo chung.
                    if profile_id in it.get("profile_ids", []) and tag in tags:
                        score += 2
                        # Keep the observed bindings visible even as more boss notes arrive.
                        # Giữ bộ phím đã kiểm tra ở đầu danh sách khi có thêm bài về boss.
                        if it.get("verified") and (it.get("mac_attack_slots") or it.get("combat_guard")):
                            score += 3
                    text = f"{it.get('summary', '')} -> {it.get('recommended_action', '')}".strip(" ->")
                    if text:
                        scored.append((score, text))
            scored.sort(key=lambda x: -x[0])
            return [text for _, text in scored[:limit]]

        # Rank tactics with rules so generic tips do not hide the current stage.
        # Xếp chung chiến thuật và quy tắc để mẹo chung không che mất bài học đúng ải.
        rules = _score_and_pick((pb.get("stage_tactics") or []) + (pb.get("verified_rules") or []), max_rules)
        errors = _score_and_pick(pb.get("errors_to_avoid") or [], max_errors)
        return {
            "best_practices": rules,
            "errors_to_avoid": errors[:max_errors],
        }

    def distill_episode_reflection(
        self,
        profile_id: str,
        episode_records: Iterable[Dict[str, Any]],
        persist: bool = False,
    ) -> List[Dict[str, Any]]:
        """Analyze a completed episode's timeline records and propose evidence-backed lessons.
        Phân tích nhật ký một chặng chơi vừa xong để tự động rút ra bài học có bằng chứng.
        """
        if not episode_records:
            return []

        if 'poe2' in profile_id.lower():
            return self._reflect_poe2(profile_id, episode_records, persist)

        # Replay non-PoE generators for every metric. Dùng lại cùng dữ liệu để tính từng chỉ số.
        if not isinstance(episode_records, Sequence):
            episode_records = list(episode_records)
        low_hp_hits = sum(1 for r in episode_records if float(r.get("hp_pct", 100.0)) <= 45.0)
        stuck_hits = sum(1 for r in episode_records if bool(r.get("is_stuck", False)))
        modal_hits = sum(1 for r in episode_records if str(r.get("state", "")).upper() in ("INVENTORY", "BLACKSMITH"))
        combat_hits = sum(1 for r in episode_records if str(r.get("state", "")).upper() == "COMBAT")

        proposed: List[Dict[str, Any]] = []
        if low_hp_hits >= 3:
            res = self.propose_lesson(
                profile_id,
                DistilledLesson(
                    lesson_id=f"reflect_low_hp_{low_hp_hits}",
                    kind="error_to_avoid",
                    stage_tags=["combat", "global"],
                    summary=f"Observed {low_hp_hits} frames below 45% HP during combat wave",
                    recommended_action="Trigger Q potion earlier at <=55% HP and Space evade before taking burst damage",
                    evidence_frames=low_hp_hits,
                    source="episode_reflection",
                ),
                persist=persist,
            )
            proposed.append(res)

        if stuck_hits >= 3:
            res = self.propose_lesson(
                profile_id,
                DistilledLesson(
                    lesson_id=f"reflect_stuck_{stuck_hits}",
                    kind="stage_tactic",
                    stage_tags=["navigation"],
                    summary=f"Detected {stuck_hits} low-motion obstacle frames during navigation",
                    recommended_action="Pivot 60-90 degrees off minimap heading with Space dash to clear terrain corner",
                    evidence_frames=stuck_hits,
                    source="episode_reflection",
                ),
                persist=persist,
            )
            proposed.append(res)

        if modal_hits >= 3:
            res = self.propose_lesson(
                profile_id,
                DistilledLesson(
                    lesson_id=f"reflect_modal_{modal_hits}",
                    kind="error_to_avoid",
                    stage_tags=["inventory", "blacksmith", "global"],
                    summary=f"Fullscreen map or inventory modal occluded HP orb for {modal_hits} frames",
                    recommended_action="Check modal state before HP orb thresholds; tap ESC to close map/bag cleanly",
                    evidence_frames=modal_hits,
                    source="episode_reflection",
                ),
                persist=persist,
            )
            proposed.append(res)

        if combat_hits >= 5 and low_hp_hits == 0:
            res = self.propose_lesson(
                profile_id,
                DistilledLesson(
                    lesson_id=f"reflect_clean_clear_{combat_hits}",
                    kind="best_practice",
                    stage_tags=["combat"],
                    summary=f"Cleared {combat_hits} combat frames with healthy HP discipline",
                    recommended_action="Maintain resource-gated R core spender (>=30%) and L basic generator (<30%) rotation",
                    evidence_frames=combat_hits,
                    source="episode_reflection",
                ),
                persist=persist,
            )
            proposed.append(res)

        return proposed

    def _reflect_poe2(
        self, profile_id: str, records: Iterable[Dict[str, Any]], persist: bool
    ) -> List[Dict[str, Any]]:
        """Store counters and reviewed tips only. Chỉ lưu bộ đếm và bài học đã qua kiểm định."""
        # Separate file per profile. Không sao chép sổ tay chung vào tệp riêng làm mất bản cập nhật.
        history = StagePlaybookStore(self.playbooks_dir / "episodes", self.critic.min_evidence_frames)
        path = history._playbook_path(profile_id)
        data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {
            "profile_id": profile_id, "sessions": 0, "totals": {},
            "verified_rules": [], "stage_tactics": [], "errors_to_avoid": [], "candidates": [],
        }
        counts = dict(frames=0, combat=0, low_hp=0, stuck=0, deaths=0, possible_respawns=0)
        was_dead = False
        empty_combat_frames = 0
        possible_respawn = False
        stationary_frames = 0
        previous_hp: Optional[float] = None
        for row in records:
            state = str(row.get("state", "")).upper()
            counts["frames"] += 1
            # A fast revival can skip the banner. Keep this signal out of verified deaths.
            # Hồi sinh nhanh có thể mất ảnh báo chết. Chỉ ghi nghi vấn, không dạy agent bấm.
            if row.get("is_loading") or state == "LOADING":
                possible_respawn |= empty_combat_frames >= 2 and not was_dead
                empty_combat_frames = stationary_frames = 0
                previous_hp = None
                continue
            if state in ("INVENTORY", "BLACKSMITH", "CAPTCHA_HOLD"):
                empty_combat_frames = stationary_frames = 0
                possible_respawn = False
                previous_hp = None
                continue
            if row.get("is_dead") or state == "DEAD":
                counts["deaths"] += int(not was_dead)
                was_dead = True
                possible_respawn = False
                empty_combat_frames = stationary_frames = 0
                previous_hp = None
                continue
            if row.get("is_modal_open") or state not in ("COMBAT", "NAVIGATION", "LOOT", "WAIT_TARGET"):
                empty_combat_frames = stationary_frames = 0
                possible_respawn = False
                previous_hp = None
                continue
            hp = float(row.get("hp_pct", 100))
            counts["combat"] += int(state == "COMBAT")
            counts["low_hp"] += int(state == "COMBAT" and 0 < hp <= 45)
            if hp <= 0:
                empty_combat_frames = empty_combat_frames + 1 if state == "COMBAT" else 0
                stationary_frames = 0
                previous_hp = None
                continue
            counts["possible_respawns"] += int(possible_respawn and hp >= 85 and "hp_pct" in row)
            was_dead = possible_respawn = False
            empty_combat_frames = 0
            # A single hit can stop motion. Không tính đứng yên do trúng đòn là kẹt đường.
            still = (state == "NAVIGATION" and row.get("is_stuck") and hp > 45
                     and (previous_hp is None or hp >= previous_hp))
            stationary_frames = stationary_frames + 1 if still else 0
            if stationary_frames >= 3:
                counts["stuck"] += 3 if stationary_frames == 3 else 1
            previous_hp = hp

        if not counts["frames"]:
            return []
        data["sessions"] += 1
        data["last_session"] = counts
        for name, count in counts.items():
            data["totals"][name] = data["totals"].get(name, 0) + count
        # Frame counts cannot prove a kill. Số khung hình không chứng minh đã hạ quái.
        results = []
        for name, tag, summary, tip in POE2_PATTERNS:
            if not counts[name]:
                continue
            lid = "poe2_episode_" + name
            lesson = DistilledLesson(lid, "error_to_avoid", [tag], summary, tip, data["totals"][name])
            lesson.verified, verdict = self.critic.review(lesson)
            if verdict.startswith("REJECTED_"):
                continue
            bucket = "errors_to_avoid" if lesson.verified else "candidates"
            # Promote in place across sessions. Thăng hạng theo bằng chứng tích lũy, tránh bản sao.
            for key in ("candidates", "errors_to_avoid"):
                data[key] = [item for item in data[key] if item["lesson_id"] != lid]
            data[bucket].append(lesson.to_dict())
            results.append(dict(lesson_id=lid, accepted=True, promoted=lesson.verified, bucket=bucket,
                                verdict=verdict, evidence_frames=lesson.evidence_frames))
        if persist:
            history.save_playbook(profile_id, data)
        return results
