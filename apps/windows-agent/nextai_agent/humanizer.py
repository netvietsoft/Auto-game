"""
Humanized Mouse & Timing Math Engine (Cubic Bezier Trajectories + Biological Jitter).
Bộ sinh quỹ đạo chuột tự nhiên (Đường cong Cubic Bézier + độ trễ sinh học)
đồng bộ thuật toán với `apps/android/.../domain/GestureHumanizer.kt`.
"""

from __future__ import annotations

import math
import random
from typing import List, Optional, Tuple


class MouseHumanizer:
    """Generates smooth, curved Cubic Bezier mouse paths and natural delay jitter.
    Sinh đường di chuyển chuột cong mượt theo Bézier bậc 3 và biến thiên thời gian tự nhiên.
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
        """Add bounded circular micro-jitter around target point.
        Thêm độ lệch vi mô hình tròn trong bán kính cho phép quanh điểm đích.
        """
        if jitter_radius_px <= 0:
            x, y = int(base_x), int(base_y)
        else:
            angle = self._rng.uniform(0.0, 2.0 * math.pi)
            dist = self._rng.uniform(0.0, float(jitter_radius_px))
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
    ) -> List[Tuple[int, int]]:
        """Generate an S-curve eased Cubic Bezier mouse trajectory from start to end.
        Tạo chuỗi tọa độ đường cong Bézier bậc 3 kèm gia tốc mượt (ease-in-out) từ điểm đầu đến cuối.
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

        points: List[Tuple[int, int]] = []
        for i in range(1, num_steps + 1):
            u = i / float(num_steps)
            # Smoothstep ease-in-out timing curve / Hàm mượt hóa vận tốc đầu-cuối
            t = u * u * (3.0 - 2.0 * u)
            mt = 1.0 - t
            px = (mt ** 3) * x0 + 3 * (mt ** 2) * t * cp1x + 3 * mt * (t ** 2) * cp2x + (t ** 3) * x3
            py = (mt ** 3) * y0 + 3 * (mt ** 2) * t * cp1y + 3 * mt * (t ** 2) * cp2y + (t ** 3) * y3
            ix, iy = int(round(px)), int(round(py))
            if bounds is not None:
                ix = max(0, min(bounds[0] - 1, ix))
                iy = max(0, min(bounds[1] - 1, iy))
            points.append((ix, iy))
        return points

    def humanize_delay_ms(self, base_ms: int, variance_pct: float = 0.14) -> int:
        """Apply biological delay variance / Áp dụng độ lệch thời gian tự nhiên quanh mức cơ sở."""
        base = max(10, int(base_ms))
        span = max(4.0, base * float(variance_pct))
        return max(10, int(round(base + self._rng.uniform(-span, span))))
