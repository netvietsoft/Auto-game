"""Read client events locally without exporting character names or chat.
Đọc sự kiện game trên máy, không đưa tên nhân vật hay chat vào kết quả.
"""
from __future__ import annotations

import hashlib
import os
import re
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, BinaryIO, Dict, Optional, Tuple

LOGS = Path.home() / "Library/Application Support/Path of Exile 2/Cache/Logs"
TOWN = "Clearfell Encampment"
# Only accept full client records. Không nhận lệnh hoặc trích dẫn từ chat.
_HEADER = re.compile(r"^(\d{4}/\d\d/\d\d \d\d:\d\d:\d\d) \d+ [0-9a-fA-F]+ \[(INFO|DEBUG) Client (\d+)\] (.*)$")
_LEVEL = re.compile(r": ([\w'-]{1,40})(?: \([\w '-]{1,40}\))? is now level ([1-9]\d{0,2})[.!]?")
_DEATH = re.compile(r": ([\w'-]{1,40}) has been slain[.!]?")
_GENERATE = re.compile(r'Generating level \d+ area "[A-Za-z0-9_]+" with seed \d+')
# Ignore internal scene IDs before the human-readable source. Bỏ mã nội bộ trước tên khu.
_SCENE = re.compile(r"\[SCENE\] Set Source \[([A-Za-z][A-Za-z '–-]{1,55})\]")
# Only game areas are eligible for the report. Chỉ hiện tên vùng đã kiểm tra.
ZONES = frozenset((TOWN, "Clearfell", "Mud Burrow", "The Grelwood", "The Red Vale", "The Grim Tangle",
                   "The Vile Nest", "Cemetery of the Eternals", "The Eternal Mausoleum", "The Tomb of the Consort",
                   "The Hunting Grounds", "Freythorn", "Ogham Farmlands", "Ogham Village", "The Manor Ramparts",
                   "Ogham Manor"))
_FORMAT = "%Y/%m/%d %H:%M:%S"


class Journal:
    """One append-only source, including a baseline from before play. Chỉ đọc một tệp, lấy mốc trước phiên."""

    def __init__(self, start: datetime, end: Optional[datetime] = None, path: Optional[Path] = None,
                 character: str = ""):
        """An explicit interval supports offline audits. Có thể đối chiếu phiên cũ theo khoảng thời gian."""
        if end and end < start:
            raise ValueError("End precedes start")
        # Timestamps have whole-second precision. Không lấy sự kiện có thể xảy ra trước lúc bắt đầu.
        self.start = (start + timedelta(seconds=bool(start.microsecond))).strftime(_FORMAT)
        self.end = end.strftime(_FORMAT) if end else None
        primary = LOGS / ("Client.txt" if end else "LatestClient.txt")
        fallback = LOGS / ("LatestClient.txt" if end else "Client.txt")
        try:
            self.path = path or (primary if primary.is_file() or not fallback.is_file() else fallback)
        except OSError:
            # Access errors are handled by poll. Để bộ đọc báo lỗi truy cập.
            self.path = primary
        self._salt = os.urandom(16)
        self._actor = self._token(character.strip().casefold().encode()) if character.strip() else None
        self._explicit_actor = self._actor is not None
        self._prior: Dict[bytes, int] = {}
        self._offset = 0
        self._inode: Optional[Tuple[int, int]] = None
        self._tail = b""
        self._last_event = self._skip_through = ""
        self._partial = False
        self._loading: Optional[Tuple[str, datetime]] = None
        self._previous: Optional[Tuple[str, datetime, str]] = None
        self._client = ""
        self._last_poll = -1e20
        self._baseline: set[str] = set()
        self.status = "waiting"
        self.zone = ""
        self._area = ""
        self.start_level: Optional[int] = None
        self.level: Optional[int] = None
        self.zones: Counter[str] = Counter()
        self.deaths: Counter[str] = Counter()
        self.transitions = 0
        self.unmapped = 0
        self._saw_event = False

    def _token(self, data: bytes) -> bytes:
        """Compare locally without retaining names or text. Không lưu tên hoặc văn bản gốc."""
        return hashlib.blake2s(data, key=self._salt, digest_size=16).digest()

    def suspend_steering(self) -> None:
        """Stop steering until the next matched load. Giữ dữ liệu thống kê khi tạm dừng chỉ đường."""
        self.zone = ""

    def invalidate_zone(self) -> None:
        """Discard all location evidence on disconnect. Bỏ cả vị trí và mốc tải khi mất kết nối."""
        self.suspend_steering()
        self._area = self._client = ""
        self._loading = self._previous = None

    def _scene(self, name: str, client: str, at: datetime, active: bool) -> None:
        """Pair one generation with one scene from the same process. Ghép đúng tiến trình và lần tải."""
        pending = self._loading
        if not pending:
            # Duplicate scene labels are common. Không giữ tên cũ khi nhãn mâu thuẫn.
            if ((self._area and (self._area != name or client != self._client))
                    or (self._previous and (self._previous[2] != name or self._previous[0] != client))):
                self.invalidate_zone()
            return
        self._loading = None
        if pending[0] != client or not 0 <= (at - pending[1]).total_seconds() <= 90:
            return
        area = name if name in ZONES else ""
        if not active:
            if area:
                self._baseline.add(area)
                self._previous = (client, at, area)
            return
        self._saw_event = True
        self._client, self._area = client, area
        # A load spanning startup is auditable, but cannot steer. Không dùng lần tải vắt qua đầu phiên để đi.
        if pending[1].strftime(_FORMAT) >= self.start:
            self.zone = area
        self.transitions += 1
        if area:
            self.zones[area] += 1
        else:
            self.unmapped += 1

    def _read_line(self, line: str) -> None:
        """No raw line survives parsing. Không lưu nội dung dòng gốc."""
        match = _HEADER.fullmatch(line)
        if not match:
            return
        stamp, kind, client, body = match.groups()
        if stamp <= self._skip_through or (self.end and stamp > self.end):
            return
        try:
            at = datetime.strptime(stamp, _FORMAT)
        except ValueError:
            return
        active = stamp >= self.start
        if kind == "DEBUG" and body.startswith("Generating level "):
            self.invalidate_zone()
            if _GENERATE.fullmatch(body):
                self._loading = (client, at)
                self._last_event = max(self._last_event, stamp)
            return
        if kind != "INFO":
            return
        scene = _SCENE.fullmatch(body)
        if scene:
            self._scene(scene[1], client, at, active)
            self._last_event = max(self._last_event, stamp)
            return
        level, dead = _LEVEL.fullmatch(body), _DEATH.fullmatch(body)
        hit = level or dead
        if not hit or (level and int(level[2]) > 100):
            return
        who = self._token(hit[1].casefold().encode())
        if not active:
            if level and (not self._actor or self._actor == who):
                self._prior[who] = int(level[2])
            return
        self._last_event = max(self._last_event, stamp)
        if self._actor is None:
            self._actor = who
        if who != self._actor:
            if not self._explicit_actor:
                self._partial = True
            return
        self._saw_event = True
        if self._client and self._client != client:
            self.invalidate_zone()
        # A nearby matching player event corroborates a starting area for reports only.
        # Khi có sự kiện cùng tiến trình gần đầu phiên, ghi khu ban đầu nhưng không cộng lượt tải.
        if self._previous:
            source, seen, area = self._previous
            self._previous = None
            if source == client and 0 <= (at - seen).total_seconds() <= 300:
                self._client, self._area = client, area
                self.zones.setdefault(area, 0)
        if self.start_level is None:
            self.start_level = self._prior.get(who)
        if level:
            self.level = int(level[2])
        else:
            self.deaths[self._area or "unknown"] += 1

    def _tail_token(self, stream: BinaryIO) -> bytes:
        """Detect a rewrite even when size increased. Phát hiện ghi đè dù kích thước tăng."""
        count = min(self._offset, 128)
        stream.seek(self._offset - count)
        return self._token(stream.read(count))

    def _consume(self, stream: BinaryIO) -> None:
        """Never parse a fragment after a short or oversized write. Không ghép mảnh dòng quá dài."""
        stream.seek(self._offset)
        while raw := stream.readline(1025):
            oversized = len(raw) > 1024
            while len(raw) > 1024 and not raw.endswith(b"\n"):
                raw = stream.readline(1025)
            if not raw.endswith(b"\n") and not self.end:
                break
            self._offset = stream.tell()
            if not oversized and (b"Set Source [" in raw or b"Generating level " in raw or
                                  b"has been slain" in raw or b"is now level" in raw):
                self._read_line(raw.rstrip(b"\r\n").decode("utf-8", "replace"))

    def poll(self, now: float, force: bool = False) -> None:
        """Handle incomplete writes and rotation without re-counting. Không đếm lại khi game đổi tệp."""
        if not force and 0 <= now - self._last_poll < .35:
            return
        self._last_poll = now
        try:
            with self.path.open("rb") as stream:
                meta = os.fstat(stream.fileno())
                identity = (meta.st_dev, meta.st_ino)
                if self._inode is not None and (identity != self._inode or meta.st_size < self._offset
                                                or self._tail != self._tail_token(stream)):
                    # Skip all previously observed seconds, marking the discontinuity.
                    # Bỏ mốc thời gian đã đọc để tránh đếm lại, báo số liệu có thể thiếu.
                    self._offset = 0
                    self._skip_through = self._last_event
                    self.invalidate_zone()
                    self._partial = True
                self._inode = identity
                self._consume(stream)
                self._tail = self._tail_token(stream)
                self.status = "partial" if self._partial else "ready" if self._saw_event else "waiting"
                if self._partial:
                    self.zone = ""
                if self._saw_event and self._actor and self.level is None:
                    self.start_level = self.level = self._prior.get(self._actor)
        except OSError:
            self.invalidate_zone()
            self._partial |= self._inode is not None
            self.status = "unavailable"

    def summary(self) -> Dict[str, Any]:
        """Only aggregated values and allowlisted names. Chỉ xuất bộ đếm và tên khu đã duyệt."""
        maps = sorted(set(self.zones) - {TOWN})
        reliable = self.status == "ready"
        return dict(status=self.status, area=self._area or None, maps=maps,
                    map_count=len(maps) if maps or (reliable and self.zones) else None,
                    loads=self.transitions if self.transitions or (reliable and self.zones) else None,
                    first_seen=[m for m in maps if m not in self._baseline],
                    area_loads=dict(self.zones), unknown_loads=self.unmapped,
                    deaths=sum(self.deaths.values()) if reliable or self.deaths else None,
                    deaths_by_area=dict(self.deaths), start_level=self.start_level, level=self.level,
                    town_loads=self.zones[TOWN] if TOWN in self.zones or (reliable and self.zones) else None)
