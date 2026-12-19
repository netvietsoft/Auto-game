"""Local English OCR for PoE 2. Đọc chữ trong cửa sổ game ngay trên Mac."""

from __future__ import annotations

import importlib
import sys
import time
from pathlib import Path
from typing import Any, List, Tuple

from PIL import Image, ImageOps

from .poe2_fights import BOSS_NAMES, _MOBS
from .poe2_route import _quest_plan, _VALE_SEARCH, _VALE_STEPS


Labels = List[Tuple[str, int, int]]


class HudReader:
    """One offline engine per session. Chỉ trả kết quả của đúng ảnh được yêu cầu."""

    def __init__(self) -> None:
        """Lazy load the optional wheel. Chỉ mở bộ đọc khi cần dùng."""
        self.status = "idle"
        self.api: Any = None
        self.module: Any = None
        self.reads = 0
        self.failures = 0

    def _ready(self) -> bool:
        """Share one optional reader. Dùng chung một bộ đọc cục bộ."""
        if self.status == "unavailable":
            return False
        if self.api is None:
            try:
                self.module = importlib.import_module("tesserocr")
                self.api = self.module.PyTessBaseAPI(
                    path=str(Path(sys.prefix) / "share" / "tessdata"),
                    lang="eng", psm=self.module.PSM.SPARSE_TEXT,
                )
                self.status = "ready"
            except (ImportError, OSError, RuntimeError):
                self.status = "unavailable"
                return False
        return True

    def vale_step(self, frame: Image.Image) -> str:
        """Read only the tracker in the tested wide layout. Chỉ trả bước chính có trong danh sách."""
        width, height = frame.size
        if width != 1920 or not 969 <= height <= 972 or frame.mode != "RGB" or not self._ready():
            return ""
        # Full-frame OCR missed the rune line above Mud Burrow. Tách dòng chữ sáng trên nền tối.
        side = frame.crop((1460, 131, 1877, 550)).getchannel("G")
        view = side.resize((1251, 1257), Image.Resampling.LANCZOS)
        try:
            self.api.SetImage(view.point(lambda v: 255 - max(0, min(255, (v - 46) * 4))))
            self.api.SetSourceResolution(210)
            text = self.api.GetUTF8Text()
            if not text or self.api.MeanTextConf() < 60:
                return ""
            target, step = _quest_plan(text, None)
            if target == "Red Vale":
                return "Travel to The Red Vale"
            if step and (step in _VALE_STEPS or step == _VALE_SEARCH):
                return step
            return ""
        except (RuntimeError, OSError, ValueError, UnicodeError):
            return ""
        finally:
            self.api.Clear()

    def read(self, frame: Image.Image, *, compact: bool = False) -> Labels:
        """Read in memory, mask chat, and scale centers back. Che chat và trả tọa độ gốc."""
        if not self._ready():
            return []
        start = time.monotonic()
        w, h = frame.size
        gray = frame.convert("L")
        gray.paste(0, (0, int(h * .51), int(w / 3), int(h * .81)))
        gray.paste(0, (0, 0, w, max(0, h - round(w * 9 / 16))))
        view = gray.point(lambda x: 255 - min(255, max(0, int(2.8 * (x - 34)))))
        # Town uses independent glyph checks and cropped counters. Trại đã kiểm riêng biểu tượng và số.
        width = 1440 if compact and frame.size == (960, 568) else 2880
        view = view.resize((width, round(width * h / w)), Image.Resampling.LANCZOS)
        labels: Labels = []
        self.reads += 1
        try:
            self.api.SetImage(view)
            self.api.SetSourceResolution(210)
            self.api.Recognize()
            it = self.api.GetIterator()
            if it:
                level = self.module.RIL.TEXTLINE
                for line in self.module.iterate_level(it, level):
                    try:
                        if line.Confidence(level) < 50:
                            continue
                        raw = line.GetUTF8Text(level).strip()
                        x, y, right, bottom = line.BoundingBox(level)
                    except (RuntimeError, UnicodeError):
                        continue
                    if 1 < len(raw) <= 160:
                        labels.append((raw, (x + right) * w // (2 * view.width),
                                       (y + bottom) * h // (2 * view.height)))
        except (RuntimeError, OSError, ValueError):
            self.failures += 1
            return []
        finally:
            self.api.Clear()
        if not compact and frame.size == (960, 568) and time.monotonic() - start < 1.4:
            self._read_boss_title(frame, labels)
        if time.monotonic() - start > 1.5:
            self.failures += 1
            return []
        return labels

    def target(self, frame: Image.Image) -> Labels:
        """Refresh just the enemy title between full reads. Đọc mới tên quái giữa các lần OCR toàn ảnh."""
        if self.api is None or frame.size != (960, 568) or "G" not in frame.getbands():
            return []
        labels: Labels = []
        self._read_boss_title(frame, labels, wide=True)
        return labels

    def _read_boss_title(self, frame: Image.Image, labels: Labels, *, wide: bool = False) -> None:
        """Recover a small title missed by sparse OCR. Đọc lại tên nhỏ bị OCR toàn khung bỏ sót."""
        if "G" not in frame.getbands() or any(
            365 <= x < 595 and 0 < y < 68 and " ".join(s.lower().split()) in BOSS_NAMES.values()
            for s, x, y in labels
        ):
            return
        # Green separates gold letters from the red bar. Kênh lục tách chữ vàng khỏi thanh đỏ.
        half = 90 if wide else 38
        title = frame.crop((480-half, 40, 480+half, 50)).getchannel("G")
        samples = title.tobytes()
        if max(samples) - min(samples) < 35:
            return
        view = title.resize((half*8, 40), Image.Resampling.LANCZOS)
        view = view.point(lambda v: 255 - max(0, min(255, (v - 30) * 5)))
        try:
            self.api.SetImage(ImageOps.expand(view, 12, fill=255))
            self.api.SetSourceResolution(210)
            text = " ".join(self.api.GetUTF8Text().lower().split())
            allowed = text == BOSS_NAMES["rust_king"] or (wide and text and (text in BOSS_NAMES.values() or text in _MOBS))
            if allowed and self.api.MeanTextConf() >= 80:
                labels.append((text, 480, 45))
        except (RuntimeError, OSError, ValueError, UnicodeError):
            # Keep all main OCR labels. Giữ nguyên nhãn của lượt đọc chính.
            return
        finally:
            self.api.Clear()

    def close(self) -> None:
        """Release OCR state. Giải phóng bộ nhớ ảnh và mô hình."""
        if self.api is not None:
            self.api.End()
            self.api = None
