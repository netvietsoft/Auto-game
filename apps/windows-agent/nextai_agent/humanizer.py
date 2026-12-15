"""
Humanized Mouse, Timing & Session Pacing Engine (Cubic Bezier + Micro-Overshoot + Log-Normal Reaction).
Bộ sinh quỹ đạo chuột, độ trễ sinh học (phân phối log-normal) và nhịp độ phiên chơi tự nhiên,
đồng bộ thuật toán với `apps/android/.../domain/GestureHumanizer.kt` và chia sẻ cho cả Windows & macOS.

Compliance Notice / Nguyên tắc tuân thủ:
- Designed for natural, ergonomic, believable Game AI motion (offline/sandbox games, QA testing, accessibility).
- Zero anti-cheat bypass, zero process cloaking, zero CAPTCHA bypass.
"""

from __future__ import annotations

import math
import random
import time
from typing import Dict, List, Optional, Tuple


class MouseHumanizer:
    """Generates smooth Cubic Bezier mouse paths with optional subtle wrist overshoot and log-normal timings.
    Sinh đường di chuyển chuột cong Bézier bậc 3 (kèm chỉnh nhẹ micro-overshoot) và thời gian trễ log-normal.
    """

    def __init__(self, seed: Optional[int] = None):
        self._rng = random.Random(seed)

    def humanize_point(
        self,
        base_x: int,
        base_y: int,
        jitter_radius_px: float = 5.0,
        bounds: Optional[Tuple[int, int]] = None,
    ) -> Tuple[int, int]:
        """Add bounded circular micro-jitter around target point (Gaussian-weighted toward center).
        Thêm độ lệch vi mô hình tròn tập trung quanh tâm mục tiêu trong bán kính cho phép.
        """
        if jitter_radius_px <= 0:
            x, y = int(base_x), int(base_y)
        else:
            angle = self._rng.uniform(0.0, 2.0 * math.pi)
            # Triangular radial weight feels more natural than hard-edge uniform ring
            dist = self._rng.triangular(0.0, float(jitter_radius_px), float(jitter_radius_px) * 0.35)
            x = int(round(base_x + math.cos(angle) * dist))
            y = int(round(base_y + math.sin(angle) * dist))
        if bounds is not None:
            w, h = bounds
            x = max(0, min(w - 1, x))
            y = max(0, min(h - 1, y))
        return x, y

    def cubic_bezier_path(
        self,
        start: Tuple[int, int],
        end: Tuple[int, int],
        steps: Optional[int] = None,
        curvature: float = 0.16,
        bounds: Optional[Tuple[int, int]] = None,
        allow_overshoot: bool = True,
        overshoot_prob: float = 0.18,
    ) -> List[Tuple[int, int]]:
        """Generate an S-curve eased Cubic Bezier mouse trajectory with optional micro-overshoot & settle.
        Tạo chuỗi tọa độ đường cong Bézier bậc 3 kèm gia tốc mượt (ease-in-out) và micro-overshoot tự nhiên.
        """
        x0, y0 = float(start[0]), float(start[1])
        x3, y3 = float(end[0]), float(end[1])
        dx = x3 - x0
        dy = y3 - y0
        dist = math.hypot(dx, dy)

        if dist < 2.0:
            return [(int(round(x3)), int(round(y3)))]

        num_steps = steps if steps is not None else max(8, min(32, int(dist / 22.0) + 6))
        side = 1.0 if self._rng.random() >= 0.5 else -1.0
        bend = curvature * self._rng.uniform(0.65, 1.35) * side
        normal_x = -dy * bend
        normal_y = dx * bend

        cp1x = x0 + dx * 0.33 + normal_x + self._rng.uniform(-4.0, 4.0)
        cp1y = y0 + dy * 0.33 + normal_y + self._rng.uniform(-4.0, 4.0)
        cp2x = x0 + dx * 0.66 + normal_x * 0.55 + self._rng.uniform(-4.0, 4.0)
        cp2y = y0 + dy * 0.66 + normal_y * 0.55 + self._rng.uniform(-4.0, 4.0)

        def _clamp(ix: int, iy: int) -> Tuple[int, int]:
            if bounds is not None:
                return (max(0, min(bounds[0] - 1, ix)), max(0, min(bounds[1] - 1, iy)))
            return (ix, iy)

        points: List[Tuple[int, int]] = []
        for i in range(1, num_steps + 1):
            u = i / float(num_steps)
            # Smoothstep ease-in-out timing curve / Hàm mượt hóa vận tốc đầu-cuối
            t = u * u * (3.0 - 2.0 * u)
            mt = 1.0 - t
            px = (mt ** 3) * x0 + 3 * (mt ** 2) * t * cp1x + 3 * mt * (t ** 2) * cp2x + (t ** 3) * x3
            py = (mt ** 3) * y0 + 3 * (mt ** 2) * t * cp1y + 3 * mt * (t ** 2) * cp2y + (t ** 3) * y3
            points.append(_clamp(int(round(px)), int(round(py))))

        # Subtle wrist micro-overshoot & corrective settle on longer sweeps (>140px)
        # Lướt nhẹ qua đích 3-7px rồi chỉnh mượt về tâm như chuyển động cổ tay tự nhiên
        if allow_overshoot and dist >= 140.0 and self._rng.random() < max(0.0, min(1.0, overshoot_prob)):
            ux, uy = dx / dist, dy / dist
            over_px = self._rng.uniform(3.0, 7.0)
            ox = int(round(x3 + ux * over_px + self._rng.uniform(-2.0, 2.0)))
            oy = int(round(y3 + uy * over_px + self._rng.uniform(-2.0, 2.0)))
            mid_x = int(round((ox + x3) * 0.5))
            mid_y = int(round((oy + y3) * 0.5))
            points.append(_clamp(ox, oy))
            points.append(_clamp(mid_x, mid_y))
            points.append(_clamp(int(round(x3)), int(round(y3))))

        return points

    def humanize_delay_ms(self, base_ms: int, variance_pct: float = 0.16) -> int:
        """Apply bounded right-skewed log-normal biological delay variance around base_ms.
        Áp dụng biến thiên thời gian giữ phím/chuột theo phân phối log-normal tự nhiên.
        """
        base = max(10, int(base_ms))
        sigma = max(0.04, min(0.35, float(variance_pct)))
        factor = self._rng.lognormvariate(0.0, sigma)
        low = max(10, int(round(base * (1.0 - sigma))))
        high = max(low + 2, int(round(base * (1.0 + sigma * 1.45))))
        return max(low, min(high, int(round(base * factor))))

    def humanize_reaction_ms(self, base_ms: int = 225, min_ms: int = 145, max_ms: int = 420) -> int:
        """Sample a realistic human visual reaction time in milliseconds (log-normal right-skewed).
        Sinh độ trễ phản xạ thị giác tự nhiên của con người (thường 180-340ms theo phân phối log-normal).
        """
        factor = self._rng.lognormvariate(0.0, 0.20)
        val = int(round(max(60, int(base_ms)) * factor))
        return max(int(min_ms), min(int(max_ms), val))


class SessionPacingMonitor:
    """Tracks organic human session rhythm: natural micro-pauses between waves and ergonomic break reminders.
    Điều tiết nhịp độ phiên chơi tự nhiên: chèn khoảng nghỉ ngắn giữa các chặng và nhắc nghỉ giải lao hợp lý.
    """

    def __init__(
        self,
        micro_pause_every_actions: int = 28,
        micro_pause_range_s: Tuple[float, float] = (0.7, 1.9),
        max_continuous_minutes: float = 45.0,
        seed: Optional[int] = None,
    ):
        self._rng = random.Random(seed)
        self.micro_pause_every = max(5, int(micro_pause_every_actions))
        self.micro_pause_range_s = (max(0.1, float(micro_pause_range_s[0])), max(0.2, float(micro_pause_range_s[1])))
        self.max_continuous_s = max(60.0, float(max_continuous_minutes) * 60.0)
        self.session_started_at = time.monotonic()
        self._actions_since_pause = 0
        self._next_pause_threshold = self._sample_next_threshold()
        self.total_micro_pauses = 0

    def _sample_next_threshold(self) -> int:
        low = max(4, int(round(self.micro_pause_every * 0.7)))
        high = max(low + 2, int(round(self.micro_pause_every * 1.35)))
        return self._rng.randint(low, high)

    def note_action(self, is_urgent_combat: bool = False) -> Optional[float]:
        """Record an action and optionally return a brief natural pause duration (seconds) when out of danger.
        Ghi nhận một hành động và trả về thời lượng nghỉ ngắn tự nhiên (giây) khi không ở trong giao tranh khẩn.
        """
        self._actions_since_pause += 1
        if is_urgent_combat:
            return None
        if self._actions_since_pause >= self._next_pause_threshold:
            self._actions_since_pause = 0
            self._next_pause_threshold = self._sample_next_threshold()
            self.total_micro_pauses += 1
            return round(self._rng.uniform(*self.micro_pause_range_s), 2)
        return None

    def get_status(self, now_s: Optional[float] = None) -> Dict[str, object]:
        """Return pacing telemetry including ergonomic rest-break recommendation.
        Trả về trạng thái nhịp độ phiên chạy và khuyến nghị nghỉ giải lao khi chạy liên tục quá lâu.
        """
        now = time.monotonic() if now_s is None else float(now_s)
        elapsed_s = max(0.0, now - self.session_started_at)
        return {
            "elapsed_minutes": round(elapsed_s / 60.0, 2),
            "total_micro_pauses": self.total_micro_pauses,
            "needs_rest_break": elapsed_s >= self.max_continuous_s,
            "next_micro_pause_in_actions": max(0, self._next_pause_threshold - self._actions_since_pause),
        }
