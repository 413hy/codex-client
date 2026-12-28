import json
from pathlib import Path
import tempfile
import unittest

from scripts.install_history import enabled, MARKER
from scripts.local_history import discovery, interactive


class HistoryTests(unittest.TestCase):
    def test_only_requested_filter_changes(self):
        for method in ("thread/list", "thread/search", "thread/search/stream"):
            params = {"currentAccountOnly": True, "cwd": "/example", "cursor": "opaque",
                      "searchTerm": "旧会话", "limit": 7, "archived": False}
            request = {"id": 20, "method": method, "params": params}
            result = json.loads(discovery(json.dumps(request)))
            params["currentAccountOnly"] = False
            self.assertEqual(result, request)

    def test_passthrough(self):
        for value in (b"bytes", "[]", "invalid currentAccountOnly", '{"method":"thread/list"}',
                      '{"method":"thread/list","params":{"currentAccountOnly":false}}',
                      '{"method":"thread/list","params":{"currentAccountOnly":1}}',
                      '{"id":1,"result":{"currentAccountOnly":true}}',
                      '{"method":"thread/resume","params":{"currentAccountOnly":true}}',
                      '{"method":"account/read","params":{"currentAccountOnly":true}}'):
            self.assertIs(discovery(value), value)

    def test_routing(self):
        for args in ([], ["resume", "--last"], ["-C", "/tmp", "resume", "--all"],
                     ["fork"], ["--model", "example", "resume"], ["a prompt"]):
            self.assertTrue(interactive(args, {}))
            self.assertFalse(interactive(args, {"CODEX_LOCAL_HISTORY": "0"}))
            self.assertFalse(interactive(args, {"CODEX_HOME": "/different/home"}))
        for args in (["login"], ["logout"], ["-m", "test", "exec"], ["app-server"],
                     ["resume", "--remote=unix://"], ["--remote", "unix://"],
                     ["resume", "--no-daemon"], ["--version"], ["resume", "--help"],
                     ["update"], ["review"], ["delete"], ["exec-server"]):
            self.assertFalse(interactive(args, {}), args)

    def test_upgrade_preserves_opt_in(self):
        with tempfile.TemporaryDirectory() as tmp:
            launcher = Path(tmp) / "codex"
            self.assertFalse(enabled(launcher, None))
            launcher.write_text("#!/bin/sh\nexec codex\n")
            self.assertFalse(enabled(launcher, None))
            self.assertTrue(enabled(launcher, True))
            launcher.write_text("#!/bin/sh\n" + MARKER + "\n")
            self.assertTrue(enabled(launcher, None))
            self.assertFalse(enabled(launcher, False))
