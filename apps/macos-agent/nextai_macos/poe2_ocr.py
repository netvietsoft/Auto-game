"""Local English OCR for PoE 2. Đọc chữ trong cửa sổ game ngay trên Mac."""

from __future__ import annotations

import importlib
import sys
import time
from pathlib import Path
from typing import Any, List, Tuple

from PIL import Image, ImageOps

from .poe2_fights import BOSS_NAMES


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

    def read(self, frame: Image.Image) -> Labels:
        """Read in memory, mask chat, and scale centers back. Che chat và trả tọa độ gốc."""
        if self.status == "unavailable":
            return []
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
                return []
        start = time.monotonic()
        w, h = frame.size
        gray = frame.convert("L")
        gray.paste(0, (0, int(h * .51), int(w / 3), int(h * .81)))
        gray.paste(0, (0, 0, w, max(0, h - round(w * 9 / 16))))
        view = gray.point(lambda x: 255 - min(255, max(0, int(2.8 * (x - 34)))))
        view = view.resize((2880, round(2880 * h / w)), Image.Resampling.LANCZOS)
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
        if frame.size == (960, 568) and time.monotonic() - start < 1.4:
            self._read_boss_title(frame, labels)
        if time.monotonic() - start > 1.5:
            self.failures += 1
            return []
        return labels

    def _read_boss_title(self, frame: Image.Image, labels: Labels) -> None:
        """Recover a small title missed by sparse OCR. Đọc lại tên nhỏ bị OCR toàn khung bỏ sót."""
        if "G" not in frame.getbands() or any(
            365 <= x < 595 and 0 < y < 68 and " ".join(s.lower().split()) in BOSS_NAMES.values()
            for s, x, y in labels
        ):
            return
        # Green separates gold letters from the red bar. Kênh lục tách chữ vàng khỏi thanh đỏ.
        title = frame.crop((442, 40, 518, 50)).getchannel("G")
        samples = title.tobytes()
        if max(samples) - min(samples) < 35:
            return
        view = title.resize((304, 40), Image.Resampling.LANCZOS)
        view = view.point(lambda v: 255 - max(0, min(255, (v - 30) * 5)))
        try:
            self.api.SetImage(ImageOps.expand(view, 12, fill=255))
            self.api.SetSourceResolution(210)
            text = " ".join(self.api.GetUTF8Text().lower().split())
            if text == BOSS_NAMES["rust_king"] and self.api.MeanTextConf() >= 80:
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
