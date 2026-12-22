"""Local Git round trips only. Đồng bộ thử giữa hai kho tạm, không dùng mạng hay khóa thật."""
from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nextai_macos import poe2_sync
from nextai_macos.core_loader import StagePlaybookStore
from nextai_macos.poe2_fights import METRICS
from nextai_macos.poe2_sync import BRANCH, FIGHTS, HUD, REMOTE, SUBJECT, UPSTREAM, ExperienceSync


class ExperienceSyncTests(unittest.TestCase):
    """Use the production Git checks with a local transport. Thử các chốt kiểm tra bằng Git cục bộ."""

    def setUp(self):
        """Use isolated Git identity and file transport only. Tách cấu hình, cấm giao thức mạng."""
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        base = Path(directory.name).resolve()
        self.work = base / "work"
        self.bare = base / "remote.git"
        self.work.mkdir()
        self.ref = "refs/heads/" + BRANCH
        self.network = []
        self.offline = False
        (base / ".gitconfig").write_text("[protocol]\n allow = never\n[protocol \"file\"]\n allow = always\n",
                                         encoding="utf-8")
        # Keep user hooks, aliases and credentials out of this test. Không sử dụng cấu hình Git của người chạy.
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(HOME=str(base), XDG_CONFIG_HOME=str(base / "config"))
        sandbox = patch.dict(os.environ, env, clear=True)
        sandbox.start()
        self.addCleanup(sandbox.stop)
        self.git("init", "-b", BRANCH)
        self.git("config", "core.autocrlf", "false")
        self.git("config", "user.name", "AutoGame")
        self.git("config", "user.email", "autogame@localhost")
        self.git("remote", "add", "origin", UPSTREAM + ".git")
        self.hud = self.work / HUD
        self.fights = self.work / FIGHTS
        self.store = StagePlaybookStore(self.hud.parent.parent)
        self.record()
        self.fights.write_text(json.dumps({"fights": {}, "version": 1}, indent=2) + "\n", encoding="utf-8", newline="\n")
        self.git("add", "--", HUD, FIGHTS)
        self.git("commit", "-m", "Fixture")
        self.base = self.git("rev-parse", "HEAD")
        self.git("init", "--bare", "-b", BRANCH, str(self.bare))
        self.git("push", str(self.bare), "HEAD:" + self.ref)
        self.sync = ExperienceSync(self.work)
        self.real_git = self.sync._git
        mock_git = patch.object(self.sync, "_git", self.local_transport)
        mock_git.start()
        self.addCleanup(mock_git.stop)

    def git(self, *args, remote=False):
        """Run fixtures inside the temporary checkout. Chỉ tạo dữ liệu thử trong kho tạm."""
        root = self.bare if remote else self.work
        return subprocess.run(["git", *args], cwd=root, capture_output=True, check=True, timeout=10,
                              text=True).stdout.strip()

    def local_transport(self, *args, network=False):
        """Only substitute the authorized transport URL. Chỉ thay địa chỉ đích đã được duyệt."""
        if not network:
            self.assertFalse(args[0] in ("push", "fetch") or (args[0] == "ls-remote" and "--get-url" not in args))
            return self.real_git(*args)
        self.assertIn(args[0], ("push", "fetch", "ls-remote"))
        self.assertEqual(args.count(REMOTE), 1)
        self.assertTrue(any(self.ref in a for a in args))
        self.assertFalse(any(a.startswith(("--force", "+")) for a in args))
        self.network.append(args[0])
        if args[0] == "push" and self.offline:
            raise subprocess.CalledProcessError(128, ["git", "push"], stderr=b"private value")
        return self.real_git(*(str(self.bare) if a == REMOTE else a for a in args))

    def record(self):
        """Use real sanitized counters. Ghi theo đúng đường chưng cất HUD."""
        self.store.distill_episode_reflection("poe2_click_to_move", [{"state": "COMBAT", "hp_pct": 30}] * 3, True)

    def test_publishes_only_counters_once_and_leaves_unrelated_edits(self):
        """Exercise push and a repeated call. Đẩy một lần, không gom thay đổi khác."""
        self.assertFalse(self.sync.enabled())
        self.git("config", "--local", "autogame.syncExperience", "true")
        self.assertTrue(self.sync.enabled())
        (self.work / "private.txt").write_text("unrelated")
        self.record()
        metrics = dict.fromkeys(METRICS, 0)
        metrics.update(wins=1, r_wins=1)
        data = {"version": 1, "fights": {"brambleghast": metrics}}
        self.fights.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        result = self.sync.publish()
        self.assertEqual(result["status"], "published", result)
        self.assertEqual(result["head"], self.git("rev-parse", self.ref, remote=True))
        self.assertEqual(self.git("rev-parse", "refs/remotes/origin/" + BRANCH), result["head"])
        changed = self.git("diff", "--name-only", self.base, self.ref, remote=True).splitlines()
        self.assertEqual(set(changed), {HUD, FIGHTS})
        self.assertEqual(self.git("status", "--porcelain"), "?? private.txt")
        self.assertEqual(self.sync.publish()["status"], "current")
        self.assertEqual(self.network.count("push"), 1)

    def test_offline_commit_retried_without_duplicate(self):
        """Retain a local commit across failures. Thử lại dùng đúng commit đang chờ."""
        self.record()
        self.offline = True
        res = self.sync.publish()
        self.assertEqual(res["status"], "blocked")
        self.assertNotIn("private value", str(res))
        self.assertEqual(self.git("rev-parse", self.ref, remote=True), self.base)
        head = self.git("rev-parse", "HEAD")
        self.assertNotEqual(self.base, head)
        self.offline = False
        res = self.sync.publish()
        self.assertEqual(res["status"], "published", res)
        self.assertEqual(self.git("rev-parse", self.ref, remote=True), head)
        self.assertEqual(self.git("rev-list", "--count", self.base + "..HEAD"), "1")

    def test_refuses_unrelated_staged_changes_and_wrong_targets(self):
        """Preserve the exact index. Giữ nguyên vùng chờ commit và từ chối sai đích."""
        self.record()
        (self.work / "private.txt").write_text("local draft")
        self.git("add", "private.txt")
        staged = self.git("write-tree")
        self.assertEqual(self.sync.publish()["reason"], "staged_changes")
        self.assertEqual(staged, self.git("write-tree"))
        self.git("switch", "-c", "unrelated")
        self.assertEqual(self.sync.publish()["reason"], "wrong_target")
        self.git("switch", BRANCH)
        self.git("remote", "set-url", "origin", "https://invalid.example/owner/repo")
        self.assertEqual(self.sync.publish()["reason"], "wrong_target")
        self.assertEqual(self.git("rev-parse", "HEAD"), self.base)
        self.assertFalse(self.network)

    def test_edits_to_lesson_text_or_unknown_fields_never_publish(self):
        """Reject additional or disguised text. Chặn chuỗi tự do và khóa trùng."""
        self.record()
        original = self.hud.read_text(encoding="utf-8")
        row = json.loads(original)
        row["errors_to_avoid"][0]["summary"] = "user chat"
        for raw in (json.dumps(row, ensure_ascii=False, indent=2) + "\n",
                    original.replace("{", '{\n  "chat": "sensitive",', 1),
                    original.replace("{", '{\n  "sessions": "private",', 1)):
            self.hud.write_text(raw, encoding="utf-8", newline="\n")
            self.assertEqual(self.sync.publish()["reason"], "invalid_data")
        self.hud.write_text(original, encoding="utf-8", newline="\n")
        self.fights.write_text(json.dumps({"version": 1, "fights": {}, "name": "hidden"}, indent=2,
                                         sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        self.assertEqual(self.sync.publish()["reason"], "invalid_data")
        self.assertFalse(self.network)
        self.assertEqual(self.git("rev-parse", "HEAD"), self.base)

    def test_history_with_hidden_unrelated_file_is_rejected(self):
        """Review even files absent at HEAD. Kiểm cả dữ liệu đã bị xóa ở commit cuối."""
        private = self.work / "private.txt"
        private.write_text("must stay local")
        self.git("add", "private.txt")
        self.git("commit", "-m", SUBJECT)
        private.unlink()
        self.git("commit", "--only", "-m", SUBJECT, "--", "private.txt")
        self.record()
        self.assertEqual(self.sync.publish()["reason"], "other_history")
        self.assertNotIn("push", self.network)
        self.assertEqual(self.git("rev-parse", self.ref, remote=True), self.base)

    def test_history_with_reverted_private_hud_text_is_rejected(self):
        """A clean final snapshot cannot authorize earlier raw logs. Chặn lịch sử từng chứa dữ liệu riêng."""
        original = self.hud.read_text(encoding="utf-8")
        self.hud.write_text('{"chat":"private"}', encoding="utf-8", newline="\n")
        self.git("commit", "--only", "-m", SUBJECT, "--", HUD)
        self.hud.write_text(original, encoding="utf-8", newline="\n")
        self.assertEqual(self.sync.publish()["reason"], "other_history")
        self.assertNotIn("push", self.network)
        self.assertEqual(self.git("rev-parse", self.ref, remote=True), self.base)

    def test_never_rewrites_divergent_remote(self):
        """Remote changes block a stale publish. Giữ nguyên nhánh khi hai đầu khác lịch sử."""
        sibling = self.git("commit-tree", "HEAD^{tree}", "-p", self.base, "-m", "Another session")
        self.git("push", str(self.bare), sibling + ":" + self.ref)
        self.record()
        result = self.sync.publish()
        self.assertEqual(result["status"], "blocked")
        self.assertNotIn("push", self.network)
        self.assertEqual(self.git("rev-parse", self.ref, remote=True), sibling)
        self.assertNotEqual(self.git("rev-parse", "HEAD"), sibling)

    def test_symlinked_experience_is_rejected(self):
        """Do not read a redirected file. Không theo đường dẫn tới ngoài nơi lưu dữ liệu."""
        other = self.work.parent / "unrelated.json"
        self.hud.rename(other)
        try:
            self.hud.symlink_to(other)
        except OSError as exc:
            if os.name == "nt" and getattr(exc, "winerror", None) == 1314:
                self.skipTest("Symlinks require Developer Mode or Admin privilege on Windows")
            raise
        self.assertEqual(self.sync.publish()["reason"], "unexpected_file")
        self.assertFalse(self.network)
        self.assertEqual(self.git("rev-parse", "HEAD"), self.base)

    def test_private_commit_metadata_cannot_be_synced(self):
        """A permitted subject and paths cannot authorize personal metadata. Kiểm tra riêng tác giả."""
        self.record()
        self.git("commit", "--author=Private Author <author@example.invalid>", "-m", SUBJECT, "--", HUD)
        self.assertEqual(self.sync.publish()["status"], "blocked")
        self.assertNotIn("push", self.network)
        self.assertEqual(self.git("rev-parse", self.ref, remote=True), self.base)

    def test_push_only_rewrite_is_blocked(self):
        """Push rewriting can differ from fetch. Từ chối cấu hình chuyển đích riêng khi đẩy."""
        self.record()
        # Use only a local temporary path for the redirect. Đích thay thế vẫn thuộc thư mục tạm.
        alt = self.work.parent / "wrong.git"
        self.git("config", "url." + str(alt) + ".pushInsteadOf", REMOTE)
        self.assertEqual(self.sync.publish()["status"], "blocked")
        self.assertNotIn("push", self.network)
        self.assertFalse(alt.exists())
        self.assertEqual(self.git("rev-parse", self.ref, remote=True), self.base)

    def test_network_wrapper_pins_ssh_and_ignores_inherited_git_settings(self):
        """Inspect the command without starting SSH. Kiểm tra cấu hình khi không phát kết nối."""
        key = self.work / "dummy key"
        hosts = self.work / "dummy hosts"
        with patch.object(poe2_sync, "KEY", key), patch.object(poe2_sync, "HOSTS", hosts), \
                patch.dict(os.environ, {"GIT_DIR": "wrong", "GIT_SSH_COMMAND": "unexpected"}), \
                patch.object(poe2_sync.subprocess, "run") as run:
            run.return_value.stdout = b""
            self.real_git("ls-remote", str(self.bare), self.ref, network=True)
        run.assert_called_once()
        env = run.call_args.kwargs["env"]
        self.assertNotIn("GIT_DIR", env)
        self.assertEqual(env["GIT_TERMINAL_PROMPT"], "0")
        arguments = shlex.split(env["GIT_SSH_COMMAND"])
        self.assertEqual(arguments[0], "/usr/bin/ssh")
        self.assertEqual(arguments[arguments.index("-i") + 1], str(key))
        for required in ("BatchMode=yes", "IdentitiesOnly=yes", "IdentityAgent=none",
                         "StrictHostKeyChecking=yes", "UserKnownHostsFile=" + str(hosts)):
            self.assertIn(required, arguments)
