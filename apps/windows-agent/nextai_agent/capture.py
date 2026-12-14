"""
Pluggable Frame Capture Sources (Live Windows Screen, MP4 Video Replay, and Frame Folder Replay).
Nguồn chụp khung hình đa năng (Màn hình cửa sổ Windows trực tiếp, phát lại MP4, hoặc thư mục ảnh tĩnh).
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Iterator, Optional, Tuple

import numpy as np
from PIL import Image, ImageGrab

from .models import ROIBox


def apply_viewport_crop(img: Image.Image, crop_roi: ROIBox) -> Image.Image:
    """Crop image to configured normalized game viewport / Cắt ảnh theo khung hiển thị game chuẩn hóa."""
    if crop_roi.x1 <= 0.001 and crop_roi.y1 <= 0.001 and crop_roi.x2 >= 0.999 and crop_roi.y2 >= 0.999:
        return img
    x1, y1, x2, y2 = crop_roi.to_pixels(img.width, img.height)
    return img.crop((x1, y1, x2, y2))


class LiveWindowCapture:
    """Captures the target Windows client area in real time using PIL.ImageGrab.
    Chụp trực tiếp vùng hiển thị cửa sổ game trên Windows.
    """

    def __init__(self, crop_roi: ROIBox = ROIBox(0.0, 0.0, 1.0, 1.0)):
        self.crop_roi = crop_roi

    def grab(self, rect: Tuple[int, int, int, int]) -> Image.Image:
        """Grab screen region (left, top, width, height) / Chụp vùng tọa độ màn hình."""
        left, top, width, height = rect
        bbox = (int(left), int(top), int(left + max(1, width)), int(top + max(1, height)))
        raw = ImageGrab.grab(bbox=bbox, all_screens=True).convert("RGB")
        return apply_viewport_crop(raw, self.crop_roi)


class FrameFolderCapture:
    """Streams pre-extracted JPG/PNG frames for deterministic offline unit & replay tests.
    Phát tuần tự các khung hình ảnh đã trích xuất để kiểm thử tất định ngoại tuyến.
    """

    def __init__(self, folder: Path, crop_roi: ROIBox = ROIBox(0.0, 0.0, 1.0, 1.0)):
        self.folder = Path(folder)
        self.crop_roi = crop_roi
        self.files = sorted(
            p for p in self.folder.iterdir()
            if p.is_file() and p.suffix.lower() in (".jpg", ".jpeg", ".png")
        )

    def iter_frames(self, max_frames: Optional[int] = None) -> Iterator[Tuple[int, str, Image.Image]]:
        """Yield (index, label, RGB Image) / Trả về lần lượt từng khung hình đã cắt đúng viewport."""
        for idx, fp in enumerate(self.files):
            if max_frames is not None and idx >= max_frames:
                break
            img = Image.open(fp).convert("RGB")
            yield idx, fp.name, apply_viewport_crop(img, self.crop_roi)


class VideoReplayCapture:
    """Streams real RGB frames from an MP4 video via FFmpeg pipe for realistic Dry-Run evaluation.
    Đọc trực tiếp luồng khung hình RGB từ tệp MP4 qua FFmpeg để kiểm thử Dry-Run trên gameplay thật.
    """

    def __init__(
        self,
        video_path: Path,
        fps: float = 2.0,
        start_sec: float = 0.0,
        duration_sec: Optional[float] = None,
        width: int = 1280,
        height: int = 720,
        crop_roi: ROIBox = ROIBox(0.0, 0.0, 1.0, 1.0),
    ):
        self.video_path = Path(video_path)
        self.fps = max(0.2, float(fps))
        self.start_sec = max(0.0, float(start_sec))
        self.duration_sec = duration_sec
        self.width = int(width)
        self.height = int(height)
        self.crop_roi = crop_roi

    def iter_frames(self, max_frames: Optional[int] = None) -> Iterator[Tuple[int, str, Image.Image]]:
        """Decode video frames via FFmpeg rawvideo pipe / Giải mã khung hình MP4 theo tốc độ fps chỉ định."""
        if not self.video_path.is_file():
            raise FileNotFoundError(f"Replay video not found: {self.video_path}")

        cmd = ["ffmpeg", "-nostdin", "-hide_banner", "-v", "error"]
        if self.start_sec > 0:
            cmd.extend(["-ss", str(self.start_sec)])
        if self.duration_sec is not None and self.duration_sec > 0:
            cmd.extend(["-t", str(self.duration_sec)])
        cmd.extend([
            "-i", str(self.video_path),
            "-vf", f"fps={self.fps},scale={self.width}:{self.height}",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1",
        ])

        frame_bytes = self.width * self.height * 3
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        idx = 0
        try:
            assert proc.stdout is not None
            while True:
                if max_frames is not None and idx >= max_frames:
                    break
                buf = proc.stdout.read(frame_bytes)
                if len(buf) < frame_bytes:
                    break
                arr = np.frombuffer(buf, dtype=np.uint8).reshape((self.height, self.width, 3))
                img = Image.fromarray(arr, mode="RGB")
                ts_sec = self.start_sec + (idx / self.fps)
                yield idx, f"{self.video_path.name}@{ts_sec:.1f}s", apply_viewport_crop(img, self.crop_roi)
                idx += 1
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
