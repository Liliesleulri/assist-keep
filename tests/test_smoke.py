# -*- coding: utf-8 -*-
"""离线冒烟测试：不需要设备 / 游戏 / frida。

运行：
    python -m unittest -v tests.test_smoke
"""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from assist_keep import __version__          # noqa: E402
from assist_keep.adb import Adb              # noqa: E402
from assist_keep.cli import main             # noqa: E402
from assist_keep.config import Config, detect_adb  # noqa: E402


class TestConfig(unittest.TestCase):
    def test_defaults(self):
        cfg = Config()
        self.assertTrue(cfg.device)
        self.assertTrue(cfg.package)
        self.assertTrue(cfg.adb)
        self.assertTrue(str(cfg.agent).endswith("agent.js"))
        self.assertGreaterEqual(len(cfg.frida_server_candidates), 1)

    def test_env_override(self):
        os.environ["ASSIST_KEEP_DEVICE"] = "127.0.0.1:7555"
        try:
            cfg = Config()
            self.assertEqual(cfg.device, "127.0.0.1:7555")
        finally:
            del os.environ["ASSIST_KEEP_DEVICE"]

    def test_detect_adb_returns_str(self):
        self.assertIsInstance(detect_adb(), str)


class TestAgent(unittest.TestCase):
    def setUp(self):
        self.src = (ROOT / "assist_keep" / "agent.js").read_text(encoding="utf-8")

    def test_no_unreplaced_placeholder(self):
        rendered = self.src.replace("__REMOTE_LOG__", "/tmp/x.log")
        self.assertNotIn("__REMOTE_LOG__", rendered)

    def test_lua_api_used(self):
        for sym in ("luaL_loadstring", "lua_pcall", "lua_gettop", "lua_settop"):
            self.assertIn(sym, self.src)

    def test_patch_targets_clear_assist(self):
        self.assertIn("clearAssist", self.src)
        self.assertIn("ResultView", self.src)

    def test_safe_stack_restore(self):
        # 必须恢复栈顶，且不得出现 settop(L, 0)
        self.assertIn("topBefore", self.src)
        compact = self.src.replace(" ", "")
        self.assertNotIn("fnSet(L,0)", compact)
        self.assertIn("detach", self.src)


class TestAdb(unittest.TestCase):
    def test_construct(self):
        adb = Adb("adb", "127.0.0.1:16384")
        self.assertEqual(adb.device, "127.0.0.1:16384")
        self.assertIn("adb", adb.path)

    def test_missing_binary_is_reported(self):
        adb = Adb("definitely-not-adb-xyz", "127.0.0.1:16384")
        rc, out = adb.run(["devices"], timeout=3)
        self.assertNotEqual(rc, 0)


class TestCli(unittest.TestCase):
    def test_version(self):
        with self.assertRaises(SystemExit) as ctx:
            main(["--version"])
        self.assertEqual(ctx.exception.code, 0)

    def test_no_args_prints_help(self):
        self.assertEqual(main([]), 2)

    def test_version_string(self):
        self.assertRegex(__version__, r"^\d+\.\d+\.\d+$")


class TestPackaging(unittest.TestCase):
    def test_required_files(self):
        for rel in ("README.md", "LICENSE", "requirements.txt", "pyproject.toml",
                    "run.cmd", "run.sh", "docs/HOW-IT-WORKS.md"):
            self.assertTrue((ROOT / rel).exists(), "missing: %s" % rel)


if __name__ == "__main__":
    unittest.main(verbosity=2)
