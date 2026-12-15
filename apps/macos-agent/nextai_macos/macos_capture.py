"""
Native macOS Window Screen Capture with Automatic Retina (2x HiDPI) Logical-Point Normalization.
Bộ chụp cửa sổ trực tiếp trên macOS (dùng `screencapture`) kèm tự động chuẩn hóa tỷ lệ Retina 2x về logical points.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path
from typing import Tuple

from PIL import Image

from .core_loader import ROIBox, apply_viewport_crop


def normalize_retina_frame(img: Image.Image, logical_width: int, logical_height: int) -> Tuple[Image.Image, float]:
    """Scale a HiDPI/Retina screenshot (e.g. 2880x1800) back to logical points (1440x900)
    so Tier-1 CV coordinates align 1:1 with macOS Quartz CGEvent coordinates.
    Chuẩn hóa ảnh chụp màn hình Retina 2x về đúng hệ tọa độ logical points của Quartz CGEvent.
    """
    lw = max(1, int(logical_width))
    lh = max(1, int(logical_height))
    scale_x = img.width / float(lw)
    scale_y = img.height / float(lh)
    scale = round((scale_x + scale_y) / 2.0, 2)
    if abs(img.width - lw) > 2 or abs(img.height - lh) > 2:
        resized = img.resize((lw, lh), Image.Resampling.BILINEAR)
        return resized, scale
    return img, 1.0


class MacOSWindowCapture:
    """Captures the target macOS window region using native `/usr/sbin/screencapture -x -R`.
    Chụp trực tiếp vùng cửa sổ mục tiêu trên macOS bằng công cụ hệ thống `screencapture` (im lặng, không âm thanh).
    """

    def __init__(self, crop_roi: ROIBox = ROIBox(0.0, 0.0, 1.0, 1.0)):
        self.crop_roi = crop_roi
        self.last_retina_scale = 1.0

    def grab(self, rect: Tuple[int, int, int, int]) -> Image.Image:
        """Capture logical screen rect (x, y, width, height) and return normalized RGB Image.
        Chụp vùng tọa độ (x, y, w, h) trên macOS và chuẩn hóa về đúng kích thước logical points.
        """
        left, top, width, height = int(rect[0]), int(rect[1]), max(1, int(rect[2])), max(1, int(rect[3]))
        fd, tmp_path = tempfile.mkstemp(prefix="nextai_mac_cap_", suffix=".png")
        os.close(fd)
        try:
            region = f"{left},{top},{width},{height}"
            proc = subprocess.run(
                ["/usr/sbin/screencapture", "-x", "-R", region, tmp_path],
                capture_output=True,
                timeout=3.0,
                check=False,
            )
            if proc.returncode != 0 or not Path(tmp_path).is_file():
                raise RuntimeError(
                    "macOS screencapture failed — verify Screen Recording permission in "
                    "System Settings -> Privacy & Security -> Screen & System Audio Recording."
                )
            with Image.open(tmp_path) as raw_im:
                rgb = raw_im.convert("RGB")
            norm_img, scale = normalize_retina_frame(rgb, width, height)
            self.last_retina_scale = scale
            return apply_viewport_crop(norm_img, self.crop_roi)
        finally:
            try:
                Path(tmp_path).unlink(missing_ok=True)
            except OSError:
                pass
