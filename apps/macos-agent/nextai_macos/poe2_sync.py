"""Commit sanitized PoE counters on a dedicated Git branch. Chỉ đồng bộ bộ đếm đã lọc."""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, Optional

from .core_loader import WINDOWS_AGENT_ROOT
from .poe2_fights import valid_fights
from nextai_agent.knowledge_distiller import POE2_PATTERNS

BRANCH = "feat/ai-game-agent-hybrid"
REMOTE = "git@github.com:netvietsoft/Auto-game.git"
UPSTREAM = "https://github.com/netvietsoft/Auto-game"
SUBJECT = "chore(poe2): sync verified experience (TASK-060)"
DIRECTORY = "apps/windows-agent/playbooks/episodes/"
HUD = DIRECTORY + "poe2_click_to_move.json"
FIGHTS = DIRECTORY + "poe2_fights.json"
FILES = (HUD, FIGHTS)
KEY = Path.home() / ".ssh" / "netvietsoft_auto_game_deploy_ed25519"
HOSTS = KEY.with_name("netvietsoft_auto_game_known_hosts")
COUNTERS = {"frames", "combat", "low_hp", "stuck", "deaths", "possible_respawns"}


def _valid_hud(obj: Any) -> bool:
    """Reject unknown fields and arbitrary lesson text. Chặn dữ liệu ngoài lược đồ và văn bản tự do."""
    if not isinstance(obj, dict) or set(obj) != {
        "profile_id", "sessions", "totals", "last_session", "verified_rules", "stage_tactics",
        "errors_to_avoid", "candidates"
    }:
        return False
    if obj["profile_id"] != "poe2_click_to_move" or obj["verified_rules"] != [] or obj["stage_tactics"] != []:
        return False
    if type(obj["sessions"]) is not int or not 0 <= obj["sessions"] < 10**9:
        return False
    for key in ("last_session", "totals"):
        row = obj[key]
        if not isinstance(row, dict) or set(row) != COUNTERS:
            return False
        if any(type(v) is not int or not 0 <= v <= 10**12 for v in row.values()):
            return False
        if max(row.values()) > row["frames"] or row["low_hp"] > row["combat"]:
            return False
    if any(obj["last_session"][k] > obj["totals"][k] for k in COUNTERS):
        return False
    permitted = {"poe2_episode_" + name: (name, tag, title, action)
                 for name, tag, title, action in POE2_PATTERNS}
    seen = set()
    for key in ("errors_to_avoid", "candidates"):
        if not isinstance(obj[key], list):
            return False
        for item in obj[key]:
            if not isinstance(item, dict):
                return False
            lid = item.get("lesson_id")
            if not isinstance(lid, str) or lid not in permitted or lid in seen:
                return False
            seen.add(lid)
            name, tag, title, action = permitted[lid]
            stamp = item.get("created_at")
            if not isinstance(stamp, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", stamp):
                return False
            if type(item.get("evidence_frames")) is not int or type(item.get("verified")) is not bool:
                return False
            if item != dict(lesson_id=lid, kind="error_to_avoid", stage_tags=[tag], summary=title,
                            recommended_action=action, source="episode_reflection", created_at=stamp,
                            evidence_frames=obj["totals"][name], verified=(key == "errors_to_avoid")):
                return False
    return True


def _checked(path: str, raw: bytes) -> bool:
    """Canonical JSON prevents hidden duplicate fields. Yêu cầu đúng mã hóa của bộ ghi."""
    if path not in FILES or len(raw) > 32768:
        return False
    obj = json.loads(raw)
    if path == HUD:
        return _valid_hud(obj) and raw == (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode()
    return valid_fights(obj) and raw == (json.dumps(obj, indent=2, sort_keys=True) + "\n").encode()


class ExperienceSync:
    """No shell, force, reset or arbitrary remotes. Chỉ cập nhật tiến trên nhánh cho phép."""

    def __init__(self, root: Optional[Path] = None):
        """Resolve from this checkout, never cwd. Xác định kho từ mã đang chạy."""
        self.root = (root or WINDOWS_AGENT_ROOT.parents[1]).resolve()

    def _git(self, *args: str, network: bool = False) -> bytes:
        """Keep diagnostics free of credentials. Không xuất lệnh chứa thông tin riêng."""
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env["GIT_TERMINAL_PROMPT"] = "0"
        env["GIT_NO_REPLACE_OBJECTS"] = "1"
        if network:
            import shlex
            env["GIT_SSH_COMMAND"] = shlex.join([
                "/usr/bin/ssh", "-F", "/dev/null", "-i", str(KEY), "-o", "BatchMode=yes",
                "-o", "IdentitiesOnly=yes", "-o", "IdentityAgent=none", "-o", "ConnectTimeout=8",
                "-o", "HostKeyAlgorithms=ssh-ed25519", "-o", "StrictHostKeyChecking=yes",
                "-o", "UserKnownHostsFile=" + str(HOSTS), "-o", "GlobalKnownHostsFile=/dev/null",
            ])
        return subprocess.run(["git", *args], cwd=self.root, check=True, env=env, capture_output=True,
                              timeout=35 if network else 10).stdout

    def enabled(self) -> bool:
        """Read the local installation preference. Mặc định tắt với bản sao khác."""
        try:
            return self._git("config", "--local", "--bool", "autogame.syncExperience").strip() == b"true"
        except (OSError, subprocess.SubprocessError):
            return False

    def _pending_safe(self, base: str, head: str) -> bool:
        """Review all unpushed commits, including retries. Kiểm cả lịch sử chưa đẩy."""
        commits = self._git("rev-list", "--reverse", base + ".." + head).decode().splitlines()
        parent = base
        for revision in commits:
            expected = parent + "\nAutoGame <autogame@localhost>\nAutoGame <autogame@localhost>\n" + SUBJECT
            if self._git("log", "-1", "--format=%P%n%an <%ae>%n%cn <%ce>%n%B", revision).decode().strip() != expected:
                return False
            names = self._git("diff", "--name-only", "--no-renames", parent, revision).decode().splitlines()
            if not names or not set(names).issubset(FILES):
                return False
            for name in names:
                if not self._git("ls-tree", revision, "--", name).startswith(b"100644 blob "):
                    return False
                if not _checked(name, self._git("show", revision + ":" + name)):
                    return False
            parent = revision
        return parent == head

    def publish(self) -> Dict[str, Any]:
        """Commit locally first, retry offline work later. Giữ commit trên máy nếu mạng lỗi."""
        result: Dict[str, Any] = {"status": "blocked"}
        try:
            git = self._git
            rewrites = any(k.startswith(b"url.") and k.endswith((b".insteadof", b".pushinsteadof"))
                           for k in git("config", "--name-only", "--list").lower().splitlines())
            if (rewrites or git("branch", "--show-current").decode().strip() != BRANCH
                    or git("remote", "get-url", "origin").decode().strip().removesuffix(".git") != UPSTREAM
                    or git("ls-remote", "--get-url", REMOTE).decode().strip() != REMOTE):
                return dict(result, reason="wrong_target")
            if git("diff", "--cached", "--name-only"):
                return dict(result, reason="staged_changes")
            paths = []
            for name in FILES:
                path = self.root / name
                if path.resolve() != path or not path.is_file() or path.stat().st_size > 32768:
                    return dict(result, reason="unexpected_file")
                data = path.read_bytes()
                if not _checked(name, data):
                    return dict(result, reason="invalid_data")
                if git("show", "HEAD:" + name) != data:
                    paths.append(name)
            if paths:
                git("-c", "user.name=AutoGame", "-c", "user.email=autogame@localhost",
                    "commit", "--only", "-m", SUBJECT, "--", *paths)
            head = git("rev-parse", "HEAD").decode().strip()
            result["head"] = head
            ref = "refs/heads/" + BRANCH
            remote = git("ls-remote", "--exit-code", REMOTE, ref, network=True).decode().split()[0]
            if remote == head:
                return dict(result, status="current")
            if not self._pending_safe(remote, head):
                return dict(result, reason="other_history")
            git("push", "--no-follow-tags", "--recurse-submodules=no", REMOTE, head + ":" + ref, network=True)
            actual = git("ls-remote", "--exit-code", REMOTE, ref, network=True).decode().split()[0]
            if actual != head:
                return dict(result, reason="head_mismatch")
            result["status"] = "published"
            # Fast-forward tracking metadata only. Không tác động các tệp đang sửa.
            git("fetch", "--no-tags", "--no-recurse-submodules", REMOTE,
                ref + ":refs/remotes/origin/" + BRANCH, network=True)
            return result
        except (OSError, ValueError, IndexError, RecursionError, subprocess.SubprocessError) as exc:
            result["reason"] = type(exc).__name__
            return result
