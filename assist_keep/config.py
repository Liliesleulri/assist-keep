# -*- coding: utf-8 -*-
"""配置：全部可用环境变量覆盖，方便别人下载后直接改一行就能用。"""
from __future__ import print_function

import os
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent


def _first_existing(paths):
    for p in paths:
        if not p:
            continue
        if os.path.exists(p):
            return p
    return None


def detect_adb():
    """按顺序找 adb：环境变量 → PATH → 常见模拟器路径。"""
    env = os.environ.get("ASSIST_KEEP_ADB")
    if env and os.path.exists(env):
        return env
    found = shutil.which("adb")
    if found:
        return found
    candidates = [
        r"C:\Program Files\Netease\MuMuPlayer-12.0\shell\adb.exe",
        r"C:\Program Files\Netease\MuMu Player 12\shell\adb.exe",
        r"C:\Program Files\Netease\MuMuPlayer-12.0\shell\adb.exe",
        r"C:\Program Files\BlueStacks_nxt\HD-Player.exe",
        "/usr/bin/adb",
        "/usr/local/bin/adb",
    ]
    return _first_existing(candidates) or "adb"


class Config(object):
    """所有外部依赖都集中在这里。"""

    def __init__(self):
        self.device = os.environ.get("ASSIST_KEEP_DEVICE", "127.0.0.1:16384")
        self.package = os.environ.get("ASSIST_KEEP_PACKAGE", "com.shenlan.m.reverse1999")
        self.adb = detect_adb()
        # frida-server 在设备上的位置，按顺序尝试
        self.frida_server_candidates = [
            "/data/local/tmp/frida-server",
            "/data/local/tmp/frida-server-16.5.6",
            "/data/local/tmp/frida/frida-server",
        ]
        self.remote_log = os.environ.get(
            "ASSIST_KEEP_REMOTE_LOG",
            "/sdcard/Android/data/%s/files/assist_keep.log" % self.package,
        )
        self.local_log = Path(os.environ.get("ASSIST_KEEP_LOG", str(PROJECT / "assist_keep.log")))
        self.agent = HERE / "agent.js"
        self.su = os.environ.get("ASSIST_KEEP_SU", "su 0")

    def summary(self):
        return {
            "adb": self.adb,
            "device": self.device,
            "package": self.package,
            "agent": str(self.agent),
            "frida_server_candidates": self.frida_server_candidates,
        }
