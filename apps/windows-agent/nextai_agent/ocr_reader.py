"""
Zero-Dependency Local Windows WinRT OCR HUD Reader for Zone, Quest Step & Minimap Labels (TASK-055 P2).
Bộ đọc OCR cục bộ dùng sẵn Windows.Media.Ocr (không cần cài Tesseract/API Key) để đọc chính xác:
- Tên khu vực & nhãn trên Minimap (ví dụ: 'Besieged Encampment', 'Clearfell Encampment')
- Khung nhiệm vụ bên phải màn hình (ví dụ: 'Reaching Clearfell' -> 'Kill the Bloated Miller and end his rage')
- Thanh tên Boss / Mục tiêu đỉnh màn hình (ví dụ: 'THE BLOATED MILLER')
Lưu cả văn bản gốc (raw_text) lẫn độ tin cậy (confidence) cho P2 TargetDisambiguator & ZoneProgressTracker.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import time
from dataclasses import asdict, dataclass, field
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from PIL import Image


@dataclass
class OcrHudReading:
    """Structured OCR reading extracted from dedicated HUD regions (P0/P2).
    Kết quả đọc OCR có cấu trúc từ các vùng HUD riêng biệt (kèm mã lượt đọc ocr_read_id, mã phiên session_id & tuổi dữ liệu).
    """

    zone_name: str = ""
    zone_confidence: float = 0.0
    quest_title: str = ""
    quest_step: str = ""
    quest_confidence: float = 0.0
    boss_name: str = ""
    minimap_labels: List[str] = field(default_factory=list)
    raw_regions: Dict[str, str] = field(default_factory=dict)
    raw_text: str = ""
    latency_ms: float = 0.0
    available: bool = True
    ocr_read_id: Optional[int] = None
    source_frame_id: Optional[int] = None
    session_id: str = ""
    captured_monotonic_s: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def ocr_label_similarity(observed: str, expected: str) -> float:
    """Compute case-insensitive fuzzy similarity [0..1] tolerant of 1-2 character OCR noise on translucent HUD fonts.
    Tính độ tương đồng mờ [0..1] chịu được 1-2 ký tự nhiễu OCR trên phông chữ trong suốt của minimap/HUD.
    """
    a = " ".join(observed.strip().lower().split())
    b = " ".join(expected.strip().lower().split())
    if not a or not b:
        return 0.0
    if b in a or a in b:
        return 0.96
    # Sliding window best match if observed contains extra surrounding words
    if len(a) > len(b) + 4:
        best = SequenceMatcher(None, a, b).ratio()
        words = a.split()
        exp_words = max(1, len(b.split()))
        for i in range(max(1, len(words) - exp_words + 1)):
            cand = " ".join(words[i:i + exp_words])
            best = max(best, SequenceMatcher(None, cand, b).ratio())
        return round(best, 3)
    return round(SequenceMatcher(None, a, b).ratio(), 3)


def parse_poe2_ocr_regions(
    raw_regions: Dict[str, str],
    latency_ms: float = 0.0,
    ocr_read_id: Optional[int] = None,
    source_frame_id: Optional[int] = None,
    session_id: str = "",
    captured_monotonic_s: Optional[float] = None,
) -> OcrHudReading:
    """Parse raw OCR text from dedicated PoE 2 HUD ROIs into structured zone/quest/boss/minimap fields.
    Phân tích chuỗi OCR thô từ 4 vùng HUD PoE 2 (zone_header, quest_tracker, boss_header, minimap_labels).
    Không bao giờ lấy tên cổng thay cho tên khu khi zone_header trống/bị che (TASK-056 P0).
    """
    quest_raw = (raw_regions.get("quest_tracker") or "").strip()
    boss_raw = (raw_regions.get("boss_header") or "").strip()
    mm_raw = (raw_regions.get("minimap_labels") or "").strip()
    zone_raw = (raw_regions.get("zone_header") or "").strip()

    quest_title = ""
    quest_step = ""
    quest_conf = 0.0
    if quest_raw:
        # Typical PoE 2 quest tracker: "Reaching Clearfell Kill the Bloated Miller and end his rage"
        lines = [ln.strip() for ln in quest_raw.splitlines() if ln.strip()]
        if len(lines) >= 2:
            quest_title = lines[0]
            quest_step = " ".join(lines[1:])
        else:
            quest_step = quest_raw
            quest_title = " ".join(quest_raw.split()[:2])
        quest_conf = 0.90 if len(quest_step) >= 8 else 0.72

    # Minimap labels (e.g. "Besieged Encampment", "Checkpoint", "Clearfell Encampment")
    mm_labels: List[str] = []
    if mm_raw:
        for ln in mm_raw.splitlines():
            clean = ln.strip()
            if len(clean) >= 4:
                mm_labels.append(clean)

    # Zone name comes STRICTLY from dedicated zone_header (NEVER substitute gate/minimap label when obscured!)
    zone_name = ""
    zone_conf = 0.0
    if zone_raw:
        z_lines = [ln.strip() for ln in zone_raw.splitlines() if len(ln.strip()) >= 3]
        if z_lines:
            zone_name = z_lines[0]
            zone_conf = 0.90

    combined_parts = [p for p in (zone_name, quest_raw, boss_raw, mm_raw) if p]
    return OcrHudReading(
        zone_name=zone_name,
        zone_confidence=zone_conf,
        quest_title=quest_title,
        quest_step=quest_step,
        quest_confidence=quest_conf,
        boss_name=boss_raw,
        minimap_labels=mm_labels,
        raw_regions=dict(raw_regions),
        raw_text=" | ".join(combined_parts)[:400],
        latency_ms=round(latency_ms, 1),
        available=True,
        ocr_read_id=ocr_read_id,
        source_frame_id=source_frame_id,
        session_id=session_id,
        captured_monotonic_s=time.monotonic() if captured_monotonic_s is None else float(captured_monotonic_s),
    )


_PS_BATCH_OCR_SCRIPT = r"""
param([string]$ManifestPath)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
})[0]
function Await($WinRtTask, $ResultType) {
    $asTask = $asTaskGeneric.MakeGenericMethod($ResultType)
    $netTask = $asTask.Invoke($null, @($WinRtTask))
    $netTask.Wait(-1) | Out-Null
    $netTask.Result
}
[Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime] | Out-Null
[Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime] | Out-Null
[Windows.Graphics.Imaging.BitmapDecoder,Windows.Foundation,ContentType=WindowsRuntime] | Out-Null
$ocr = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
$manifest = Get-Content -Raw -Encoding UTF8 $ManifestPath | ConvertFrom-Json
$out = @{}
if ($ocr -ne $null) {
    foreach ($prop in $manifest.PSObject.Properties) {
        $key = $prop.Name
        $fp = [string]$prop.Value
        try {
            $sf = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($fp)) ([Windows.Storage.StorageFile])
            $st = Await ($sf.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
            $dec = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($st)) ([Windows.Graphics.Imaging.BitmapDecoder])
            $bmp = Await ($dec.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
            $res = Await ($ocr.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
            $lines = @($res.Lines | ForEach-Object { $_.Text })
            $out[$key] = ($lines -join "`n")
            $st.Dispose()
        } catch {
            $out[$key] = ""
        }
    }
}
$out | ConvertTo-Json -Compress
"""


class WindowsNativeOcrReader:
    """Reads PoE 2 HUD regions (quest tracker, minimap labels, boss header) via built-in Windows.Media.Ocr.
    Đọc văn bản thật trên 3 vùng HUD của Path of Exile 2 bằng Windows.Media.Ocr tích hợp sẵn trên Windows 10/11.
    Supports custom `backend_fn` injection for fast deterministic unit tests (<1ms).
    """

    # Dedicated normalized [x1, y1, x2, y2] ROIs for 16:9 PoE 2 HUD (now includes explicit zone_header! TASK-056 P0)
    POE2_ROIS: Dict[str, Tuple[float, float, float, float]] = {
        "zone_header": (0.800, 0.012, 0.995, 0.075),
        "quest_tracker": (0.730, 0.245, 0.995, 0.440),
        "boss_header": (0.340, 0.010, 0.660, 0.062),
        "minimap_labels": (0.785, 0.015, 0.995, 0.255),
    }

    def __init__(
        self,
        enabled: bool = True,
        backend_fn: Optional[Callable[[Image.Image], Dict[str, str]]] = None,
        timeout_s: float = 8.0,
    ):
        self.enabled = bool(enabled)
        self._backend_fn = backend_fn
        self.timeout_s = float(timeout_s)
        self._read_counter: int = 0

    @property
    def status_label(self) -> str:
        """Explicit OCR availability status (ENABLED | DISABLED | UNAVAILABLE)."""
        if not self.enabled:
            return "DISABLED"
        if self._backend_fn is not None or os.name == "nt":
            return "ENABLED"
        return "UNAVAILABLE"

    def read_hud(
        self,
        rgb_image: Image.Image,
        source_frame_id: Optional[int] = None,
        session_id: str = "",
        captured_monotonic_s: Optional[float] = None,
    ) -> OcrHudReading:
        """Crop dedicated HUD ROIs, upscale cleanly for OCR legibility, and return parsed OcrHudReading with unique ocr_read_id.
        Cắt 4 vùng HUD riêng biệt (gồm zone_header), gắn mã lượt đọc ocr_read_id duy nhất & mã phiên session_id.
        """
        t0 = time.perf_counter()
        cap_ts = time.monotonic() if captured_monotonic_s is None else float(captured_monotonic_s)
        if not self.enabled:
            return OcrHudReading(available=False, session_id=session_id, source_frame_id=source_frame_id)

        if self._backend_fn is not None:
            self._read_counter += 1
            raw_regions = self._backend_fn(rgb_image)
            return parse_poe2_ocr_regions(
                raw_regions,
                latency_ms=(time.perf_counter() - t0) * 1000.0,
                ocr_read_id=self._read_counter,
                source_frame_id=source_frame_id,
                session_id=session_id,
                captured_monotonic_s=cap_ts,
            )

        if os.name != "nt":
            return OcrHudReading(available=False, session_id=session_id, source_frame_id=source_frame_id)

        w, h = rgb_image.size
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            manifest: Dict[str, str] = {}
            for key, (x1, y1, x2, y2) in self.POE2_ROIS.items():
                crop = rgb_image.crop((int(w * x1), int(h * y1), int(w * x2), int(h * y2)))
                # Upscale to ~900px width so thin PoE 2 serif fonts are crisp for Windows.Media.Ocr
                cw, ch = crop.size
                scale = max(1.0, 900.0 / max(1, cw))
                up = crop.resize((int(round(cw * scale)), int(round(ch * scale))), Image.Resampling.BICUBIC)
                out_p = td_path / f"{key}.png"
                up.save(out_p)
                manifest[key] = str(out_p)

            manifest_p = td_path / "manifest.json"
            script_p = td_path / "run_ocr.ps1"
            manifest_p.write_text(json.dumps(manifest), encoding="utf-8")
            script_p.write_text(_PS_BATCH_OCR_SCRIPT, encoding="utf-8")

            try:
                proc = subprocess.run(
                    ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script_p), str(manifest_p)],
                    capture_output=True,
                    text=True,
                    timeout=self.timeout_s,
                )
                if proc.returncode != 0 or not proc.stdout.strip():
                    return OcrHudReading(available=False, latency_ms=(time.perf_counter() - t0) * 1000.0)
                raw_regions = json.loads(proc.stdout.strip())
                if not isinstance(raw_regions, dict):
                    raw_regions = {}
                self._read_counter += 1
                return parse_poe2_ocr_regions(
                    {str(k): str(v or "") for k, v in raw_regions.items()},
                    latency_ms=(time.perf_counter() - t0) * 1000.0,
                    ocr_read_id=self._read_counter,
                    source_frame_id=source_frame_id,
                    session_id=session_id,
                    captured_monotonic_s=cap_ts,
                )
            except Exception:
                return OcrHudReading(available=False, latency_ms=(time.perf_counter() - t0) * 1000.0)
