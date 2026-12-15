"""
Local Distilled Student Policy (Behavior-Cloning 2-Layer ReLU MLP in Pure NumPy + ONNX Adapter).
Mô hình Student cục bộ đã chưng cất (MLP 2 tầng ReLU viết thuần NumPy, suy luận <0.5ms trên CPU,
tương thích mở rộng ONNX Runtime) dùng kết hợp định tuyến DAgger với Teacher VLM (TASK-048).

Safety Design / Nguyên tắc an toàn:
- Hard survival reflexes (Q potion, Space evade) and CAPTCHA safety hold ALWAYS execute BEFORE the Student.
- Grounding step maps predicted tactical classes onto LIVE screen targets (enemy/loot/minimap vector),
  never reverting to static fixed-coordinate clicking.
"""

from __future__ import annotations

import json
import math
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from .models import AgentAction, GameProfile, GameState, HudTelemetry
from .recorder import FEATURE_NAMES, STUDENT_ACTION_CLASSES, extract_state_features, load_demonstrations


def _softmax(logits: np.ndarray) -> np.ndarray:
    shifted = logits - np.max(logits, axis=-1, keepdims=True)
    exps = np.exp(shifted)
    return exps / np.maximum(1e-12, np.sum(exps, axis=-1, keepdims=True))


class DistilledStudentPolicy:
    """Compact 2-layer ReLU MLP Behavior-Cloning Student (16 -> H -> 9) with <0.5ms CPU latency.
    Mạng nơ-ron Student gọn nhẹ (16 -> 32 -> 9) suy luận dưới 0.5ms trên CPU không cần GPU.
    """

    def __init__(
        self,
        hidden_dim: int = 32,
        classes: Sequence[str] = STUDENT_ACTION_CLASSES,
        profile_id: str = "diablo4_arpg_farm",
    ):
        self.input_dim = len(FEATURE_NAMES)
        self.hidden_dim = int(hidden_dim)
        self.classes = list(classes)
        self.output_dim = len(self.classes)
        self.profile_id = profile_id

        self.feat_mean = np.zeros(self.input_dim, dtype=np.float32)
        self.feat_std = np.ones(self.input_dim, dtype=np.float32)
        self.W1 = np.zeros((self.input_dim, self.hidden_dim), dtype=np.float32)
        self.b1 = np.zeros(self.hidden_dim, dtype=np.float32)
        self.W2 = np.zeros((self.hidden_dim, self.output_dim), dtype=np.float32)
        self.b2 = np.zeros(self.output_dim, dtype=np.float32)
        self.metadata: Dict[str, Any] = {"trained": False}
        self._trained = False

    @property
    def is_trained(self) -> bool:
        return self._trained

    def _forward(self, x_norm: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        z1 = x_norm @ self.W1 + self.b1
        h1 = np.maximum(0.0, z1)
        logits = h1 @ self.W2 + self.b2
        probs = _softmax(logits)
        return z1, h1, probs

    def train_from_demonstrations(
        self,
        records: Sequence[Dict[str, Any]],
        epochs: int = 220,
        learning_rate: float = 0.08,
        l2_reg: float = 1e-4,
        val_ratio: float = 0.2,
        seed: int = 42,
    ) -> Dict[str, Any]:
        """Train Student policy via class-weighted cross-entropy on recorded Teacher/Human demonstrations.
        Huấn luyện mô hình Student bằng Behavior Cloning (Cross-Entropy có cân bằng lớp + tách tập Val kiểm chứng).
        """
        t0 = time.perf_counter()
        if len(records) < 8:
            raise ValueError(f"Need at least 8 demonstration samples to train Student policy (got {len(records)})")

        class_to_idx = {c: i for i, c in enumerate(self.classes)}
        X = np.array([r["features"] for r in records], dtype=np.float32)
        y = np.array([class_to_idx[r["action_class"]] for r in records], dtype=np.int64)
        n = X.shape[0]

        rng = np.random.default_rng(seed)
        perm = rng.permutation(n)
        n_val = max(2, min(n // 3, int(round(n * val_ratio))))
        val_idx = perm[:n_val]
        train_idx = perm[n_val:]

        X_tr_raw, y_tr = X[train_idx], y[train_idx]
        X_va_raw, y_va = X[val_idx], y[val_idx]

        # Standardize features strictly from training fold (zero data leakage)
        self.feat_mean = X_tr_raw.mean(axis=0).astype(np.float32)
        self.feat_std = np.maximum(1e-3, X_tr_raw.std(axis=0)).astype(np.float32)
        X_tr = (X_tr_raw - self.feat_mean) / self.feat_std
        X_va = (X_va_raw - self.feat_mean) / self.feat_std

        # He initialization
        self.W1 = (rng.standard_normal((self.input_dim, self.hidden_dim)) * math.sqrt(2.0 / self.input_dim)).astype(np.float32)
        self.b1 = np.zeros(self.hidden_dim, dtype=np.float32)
        self.W2 = (rng.standard_normal((self.hidden_dim, self.output_dim)) * math.sqrt(2.0 / self.hidden_dim)).astype(np.float32)
        self.b2 = np.zeros(self.output_dim, dtype=np.float32)

        # Mild inverse-sqrt class weighting so rare tactical moves (skill / modal / loot) aren't drowned out
        counts = np.bincount(y_tr, minlength=self.output_dim).astype(np.float32)
        weights = np.where(counts > 0, 1.0 / np.sqrt(np.maximum(1.0, counts)), 0.0)
        if weights.sum() > 0:
            weights = weights * (len(np.where(counts > 0)[0]) / weights.sum())
        sample_w = weights[y_tr].astype(np.float32)
        w_sum = float(np.maximum(1e-6, sample_w.sum()))

        best_val_acc = -1.0
        best_weights = None
        m_tr = X_tr.shape[0]

        for ep in range(1, int(epochs) + 1):
            lr_t = learning_rate * (0.5 * (1.0 + math.cos(math.pi * ep / float(epochs)))) + 0.005
            z1, h1, probs = self._forward(X_tr)

            dlogits = probs.copy()
            dlogits[np.arange(m_tr), y_tr] -= 1.0
            dlogits *= (sample_w[:, None] / w_sum)

            dW2 = h1.T @ dlogits + l2_reg * self.W2
            db2 = np.sum(dlogits, axis=0)
            dh1 = dlogits @ self.W2.T
            dz1 = dh1 * (z1 > 0.0)
            dW1 = X_tr.T @ dz1 + l2_reg * self.W1
            db1 = np.sum(dz1, axis=0)

            self.W2 -= lr_t * dW2
            self.b2 -= lr_t * db2
            self.W1 -= lr_t * dW1
            self.b1 -= lr_t * db1

            if ep % 10 == 0 or ep == epochs:
                _, _, va_probs = self._forward(X_va)
                va_acc = float(np.mean(np.argmax(va_probs, axis=1) == y_va))
                if va_acc >= best_val_acc:
                    best_val_acc = va_acc
                    best_weights = (self.W1.copy(), self.b1.copy(), self.W2.copy(), self.b2.copy())

        if best_weights is not None:
            self.W1, self.b1, self.W2, self.b2 = best_weights

        _, _, tr_probs = self._forward(X_tr)
        _, _, va_probs = self._forward(X_va)
        train_acc = float(np.mean(np.argmax(tr_probs, axis=1) == y_tr))
        val_acc = float(np.mean(np.argmax(va_probs, axis=1) == y_va))

        # Benchmark single-frame CPU latency
        b0 = time.perf_counter()
        sample_x = X_va[:1]
        for _ in range(50):
            self._forward(sample_x)
        avg_inf_ms = ((time.perf_counter() - b0) / 50.0) * 1000.0

        self._trained = True
        classes_seen = sorted({r["action_class"] for r in records})
        self.metadata = {
            "trained": True,
            "profile_id": self.profile_id,
            "samples_total": n,
            "train_samples": int(m_tr),
            "val_samples": int(n_val),
            "train_accuracy": round(train_acc, 4),
            "val_accuracy": round(val_acc, 4),
            "classes_seen": classes_seen,
            "avg_inference_ms": round(avg_inf_ms, 4),
            "train_duration_s": round(time.perf_counter() - t0, 3),
            "trained_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
        return dict(self.metadata)

    def predict(self, telemetry: HudTelemetry) -> Tuple[str, float, Dict[str, float]]:
        """Run sub-millisecond forward inference on one HudTelemetry frame.
        Dự đoán lớp hành động chiến thuật và độ tự tin trong chưa đầy 0.5ms trên CPU.
        """
        if not self._trained:
            return "wait", 0.0, {}
        x = np.asarray(extract_state_features(telemetry), dtype=np.float32)[None, :]
        x_norm = (x - self.feat_mean) / self.feat_std
        _, _, probs = self._forward(x_norm)
        p = probs[0]
        best_i = int(np.argmax(p))
        conf = float(p[best_i])
        return self.classes[best_i], round(conf, 4), {c: round(float(p[i]), 4) for i, c in enumerate(self.classes)}

    def ground_action(
        self,
        action_class: str,
        confidence: float,
        telemetry: HudTelemetry,
        profile: GameProfile,
        skill_cursor: int = 0,
    ) -> Optional[AgentAction]:
        """Ground a predicted tactical class onto LIVE screen entities (enemies, loot, minimap heading).
        Ánh xạ lớp hành động dự đoán lên đúng tọa độ thực thể sống trên màn hình hiện tại (không click cố định).
        """
        w, h = telemetry.screen_width, telemetry.screen_height
        cx, cy = w // 2, h // 2

        if action_class == "wait":
            return AgentAction(
                action="wait",
                state=telemetry.detected_state.value,
                x=cx,
                y=cy,
                hold_ms=350,
                reason=f"Distilled Student ({confidence:.2f}): waiting cleanly for viewport",
                confidence=confidence,
                decision_source="distilled_student",
            )

        if action_class == "modal_recover":
            if telemetry.detected_state == GameState.BLACKSMITH:
                bx, by = int(w * 0.19), int(h * 0.47)
                return AgentAction(
                    action="move_click",
                    state=GameState.BLACKSMITH.value,
                    x=bx,
                    y=by,
                    button="left",
                    hold_ms=85,
                    reason=f"Distilled Student ({confidence:.2f}): Blacksmith salvage ALL JUNK ({bx},{by})",
                    confidence=confidence,
                    decision_source="distilled_student",
                )
            return AgentAction(
                action="key_tap",
                state=GameState.INVENTORY.value,
                x=cx,
                y=cy,
                key="esc",
                hold_ms=60,
                reason=f"Distilled Student ({confidence:.2f}): closing modal/map with ESC",
                confidence=confidence,
                decision_source="distilled_student",
            )

        if action_class == "combat_skill":
            if not telemetry.enemies or not telemetry.ready_skills:
                return None
            target = telemetry.enemies[0]
            chosen = telemetry.ready_skills[skill_cursor % len(telemetry.ready_skills)]
            return AgentAction(
                action="aim_and_key",
                state=GameState.COMBAT.value,
                x=target.x,
                y=target.y,
                key=chosen,
                hold_ms=75,
                reason=f"Distilled Student ({confidence:.2f}): skill '{chosen}' on {target.label} ({target.x},{target.y})",
                confidence=confidence,
                decision_source="distilled_student",
            )

        if action_class in ("combat_spender_r", "combat_generator_l"):
            if not telemetry.enemies:
                return None
            target = telemetry.enemies[0]
            btn = "right" if action_class == "combat_spender_r" else "left"
            return AgentAction(
                action="hold_attack",
                state=GameState.COMBAT.value,
                x=target.x,
                y=target.y,
                button=btn,
                hold_ms=260 if btn == "right" else 240,
                reason=f"Distilled Student ({confidence:.2f}): {btn.upper()} attack on {target.label} ({target.x},{target.y})",
                confidence=confidence,
                decision_source="distilled_student",
            )

        if action_class == "loot_pickup":
            if not telemetry.loot_items:
                return None
            item = telemetry.loot_items[0]
            return AgentAction(
                action="move_click",
                state=GameState.LOOT.value,
                x=item.x,
                y=item.y,
                button="left",
                hold_ms=80,
                reason=f"Distilled Student ({confidence:.2f}): picking up {item.label} ({item.x},{item.y})",
                confidence=confidence,
                decision_source="distilled_student",
            )

        if action_class == "anti_stuck":
            # P0/P3 Safety Rule: NEVER emit blind frame_index*1.1 spin in PoE 2 — wait for relocalization/replan!
            if profile.genre == "POE2_ARPG":
                return AgentAction(
                    action="wait",
                    state=GameState.NAVIGATION.value,
                    hold_ms=150,
                    reason=f"Distilled Student ({confidence:.2f}): PoE2 safe hold instead of blind anti-stuck spin",
                    confidence=confidence,
                    decision_source="distilled_student",
                )
            ang = (telemetry.frame_index * 1.1) % (2.0 * math.pi)
            ux = max(40, min(w - 40, int(cx + math.cos(ang) * w * 0.24)))
            uy = max(40, min(h - 40, int(cy + math.sin(ang) * h * 0.24)))
            return AgentAction(
                action="move_click",
                state=GameState.NAVIGATION.value,
                x=ux,
                y=uy,
                key=profile.hotkeys.get("evade", "space"),
                button="left",
                hold_ms=130,
                reason=f"Distilled Student ({confidence:.2f}): anti-stuck maneuver toward ({ux},{uy})",
                confidence=confidence,
                decision_source="distilled_student",
            )

        if action_class == "nav_minimap" and telemetry.minimap_heading is not None:
            if profile.genre == "POE2_ARPG" and (
                telemetry.localization_status != "OK"
                or telemetry.target_status in ("WAIT_TARGET", "NO_TARGET")
            ):
                return None
            vx, vy = telemetry.minimap_heading
            if profile.genre == "POE2_ARPG" and telemetry.verified_move_xy is not None:
                nx, ny = telemetry.verified_move_xy
            else:
                nx = max(40, min(w - 40, int(round(cx + vx * w * 0.28))))
                ny = max(40, min(h - 40, int(round(cy + vy * h * 0.28))))
            return AgentAction(
                action="hold_move",
                state=GameState.NAVIGATION.value,
                x=nx,
                y=ny,
                button="left",
                hold_ms=300,
                reason=f"Distilled Student ({confidence:.2f}): minimap vector ({vx:+.2f},{vy:+.2f}) -> ({nx},{ny})",
                confidence=confidence,
                decision_source="distilled_student",
            )

        if action_class == "nav_patrol":
            # P0 Safety Rule: NEVER emit blind frame_index*0.35 patrol drift in PoE 2!
            if profile.genre == "POE2_ARPG":
                return AgentAction(
                    action="wait",
                    state=GameState.WAIT_TARGET.value,
                    hold_ms=150,
                    reason=f"Distilled Student ({confidence:.2f}): PoE2 safe wait instead of blind patrol",
                    confidence=confidence,
                    decision_source="distilled_student",
                )
            ang = (telemetry.frame_index * 0.35) % (2.0 * math.pi)
            px = max(50, min(w - 50, int(cx + math.cos(ang) * w * 0.20)))
            py = max(50, min(h - 50, int(cy + math.sin(ang) * h * 0.16)))
            return AgentAction(
                action="hold_move",
                state=GameState.NAVIGATION.value,
                x=px,
                y=py,
                button="left",
                hold_ms=260,
                reason=f"Distilled Student ({confidence:.2f}): dynamic sweep patrol ({px},{py})",
                confidence=confidence,
                decision_source="distilled_student",
            )

        return None

    def save(self, out_path: Path) -> Path:
        """Save trained model weights & standardization stats cleanly to portable JSON.
        Lưu trọng số mô hình Student và thông số chuẩn hóa ra tệp JSON đa nền tảng (Windows/macOS).
        """
        fp = Path(out_path)
        fp.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "format": "nextai_distilled_student_mlp_v1",
            "profile_id": self.profile_id,
            "input_dim": self.input_dim,
            "hidden_dim": self.hidden_dim,
            "classes": self.classes,
            "feature_names": list(FEATURE_NAMES),
            "metadata": self.metadata,
            "feat_mean": self.feat_mean.tolist(),
            "feat_std": self.feat_std.tolist(),
            "W1": self.W1.tolist(),
            "b1": self.b1.tolist(),
            "W2": self.W2.tolist(),
            "b2": self.b2.tolist(),
        }
        fp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return fp

    @classmethod
    def load(cls, model_path: Path) -> "DistilledStudentPolicy":
        """Load a saved DistilledStudentPolicy from disk / Nạp mô hình Student đã huấn luyện từ ổ đĩa."""
        raw = json.loads(Path(model_path).read_text(encoding="utf-8-sig"))
        policy = cls(
            hidden_dim=int(raw["hidden_dim"]),
            classes=list(raw["classes"]),
            profile_id=str(raw.get("profile_id") or "unknown"),
        )
        policy.feat_mean = np.asarray(raw["feat_mean"], dtype=np.float32)
        policy.feat_std = np.asarray(raw["feat_std"], dtype=np.float32)
        policy.W1 = np.asarray(raw["W1"], dtype=np.float32)
        policy.b1 = np.asarray(raw["b1"], dtype=np.float32)
        policy.W2 = np.asarray(raw["W2"], dtype=np.float32)
        policy.b2 = np.asarray(raw["b2"], dtype=np.float32)
        policy.metadata = dict(raw.get("metadata") or {})
        policy._trained = True
        return policy


def train_student_from_jsonl(
    jsonl_paths: Sequence[Path],
    out_model_path: Path,
    profile_id: str = "diablo4_arpg_farm",
    epochs: int = 220,
) -> Dict[str, Any]:
    """Convenience CLI/pipeline helper: load JSONL demonstrations -> train -> save model -> return metrics.
    Hàm tiện ích huấn luyện trọn gói từ JSONL -> lưu mô hình Student -> trả về chỉ số kiểm chứng.
    """
    rows = load_demonstrations(jsonl_paths)
    policy = DistilledStudentPolicy(profile_id=profile_id)
    metrics = policy.train_from_demonstrations(rows, epochs=epochs)
    saved = policy.save(out_model_path)
    return {**metrics, "model_path": str(saved)}
