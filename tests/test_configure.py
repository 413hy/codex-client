from contextlib import redirect_stdout
import io
from pathlib import Path
import tempfile
import unittest

from configure import RESUME, configure, parser_module
from scripts.local_history import session_args


class ProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.toml = parser_module()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.path = self.home / "config.toml"

    def run_profile(self, full=True, apply=True):
        with redirect_stdout(io.StringIO()):
            return configure(self.home, self.toml, full, apply)

    def test_merge_and_backup(self):
        original = b'''# keep this
model = "existing"
approval_policy = "on-request"
[projects."/work"]
trust_level = "trusted"
[tui]
alternate_screen = "always"
[tui.extra]
foo = true
'''
        self.path.write_bytes(original)
        self.assertEqual(self.run_profile(apply=False), 1)
        self.assertEqual(self.path.read_bytes(), original)
        self.assertFalse((self.home / "backups").exists())
        self.assertEqual(self.run_profile(), 0)
        content = self.path.read_bytes()
        result = self.toml.parse(content).unwrap()
        self.assertIn(b"# keep this", content)
        self.assertEqual(result["model"], "existing")
        self.assertEqual(result["projects"]["/work"]["trust_level"], "trusted")
        self.assertTrue(result["tui"]["extra"]["foo"])
        self.assertEqual(result["approval_policy"], "never")
        self.assertEqual(result["sandbox_mode"], "danger-full-access")
        self.assertEqual(result["history"]["persistence"], "save-all")
        self.assertEqual(result["tui"]["resume_cwd"], "session")
        self.assertEqual(result["tui"]["alternate_screen"], "never")
        self.assertEqual(self.run_profile(apply=False), 0)
        self.assertEqual(self.run_profile(), 0)
        self.assertEqual(content, self.path.read_bytes())
        backup, = self.home.glob("backups/*/config.toml")
        self.assertEqual(backup.read_bytes(), original)

    def test_new_home_without_full_access(self):
        self.run_profile(full=False)
        settings = self.toml.parse(self.path.read_bytes())
        self.assertNotIn("approval_policy", settings)
        self.assertNotIn("sandbox_mode", settings)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)

    def test_conflicts_leave_file_untouched(self):
        for original in (b"tui = 7", b"[invalid"):
            self.path.write_bytes(original)
            with self.assertRaises(ValueError):
                self.run_profile()
            self.assertEqual(self.path.read_bytes(), original)

    def test_symlink_untouched(self):
        target = self.home / "actual.toml"
        target.write_bytes(b"")
        self.path.symlink_to(target)
        with self.assertRaises(ValueError):
            self.run_profile()
        self.assertEqual(target.read_bytes(), b"")

    def test_full_access_applies_to_new_and_resumed_sessions(self):
        self.run_profile()
        for args in ([], ["resume"], ["resume", "--last", "-C", "/tmp"],
                     ["resume", "--all"], ["resume", "old-id"], ["fork"]):
            self.assertEqual(session_args(args, self.home),
                             ["--ask-for-approval", "never", "--sandbox", "danger-full-access", *args])
        for args in (["resume", "-s", "read-only"], ["--sandbox=workspace-write"],
                     ["-sread-only"], ["-a", "on-request"], ["--approve-for-me"],
                     ["--profile", "custom"], ["-c", "sandbox_mode=read-only"],
                     ["--ask-for-approval=on-request"]):
            self.assertEqual(session_args(args, self.home), args)

    def test_upgrade_without_rewriting_config(self):
        self.run_profile()
        original = self.path.stat().st_ino
        (self.home / RESUME).unlink()
        self.assertEqual(session_args(["resume"], self.home), ["resume"])
        self.assertEqual(self.run_profile(apply=False), 1)
        self.assertEqual(self.run_profile(), 0)
        self.assertEqual(self.path.stat().st_ino, original)
        self.assertIn("danger-full-access", session_args(["resume"], self.home))

    def test_permission_reduction_is_respected(self):
        self.run_profile()
        original = self.path.read_text()
        for key, value in (("danger-full-access", "read-only"), ("never", "on-request")):
            self.path.write_text(original.replace(key, value))
            self.assertEqual(session_args(["resume"], self.home), ["resume"])
        self.path.unlink()
        self.assertEqual(session_args(["resume"], self.home), ["resume"])
