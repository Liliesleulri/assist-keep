# -*- coding: utf-8 -*-
"""核心流程：连设备 → 找进程 → 注入一次。"""
from __future__ import print_function

import io
import json
import time
from datetime import datetime, timezone

from .adb import Adb
from .config import Config

CST = timezone.utc
OK_RESULTS = ("patched", "already")


class AssistKeeper(object):
    def __init__(self, cfg=None, log_path=None):
        self.cfg = cfg or Config()
        self.adb = Adb(self.cfg.adb, self.cfg.device)
        self.log_path = log_path or self.cfg.local_log

    # ---------------------------------------------------------------- logging
    def _log(self, obj):
        rec = dict(obj)
        rec.setdefault("ts", datetime.now().isoformat(timespec="seconds"))
        try:
            with io.open(str(self.log_path), "a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        except Exception:
            pass

    # ----------------------------------------------------------------- doctor
    def doctor(self):
        """检查环境，返回可读的状态字典（不改任何东西）。"""
        self.adb.connect()
        online = self.adb.is_online()
        pid = self.adb.game_pid(self.cfg.package) if online else None
        fserver = self.adb.frida_server_pid() if online else None
        try:
            import frida
            frida_version = frida.__version__
        except Exception as exc:
            frida_version = "missing: %s" % exc
        return {
            "adb": self.cfg.adb,
            "device": self.cfg.device,
            "device_online": online,
            "game_package": self.cfg.package,
            "game_pid": pid,
            "frida_server_pid": fserver,
            "frida_python": frida_version,
        }

    # ---------------------------------------------------------------- install
    def install(self, keep_frida=False, wait_game=0.0, timeout=20.0):
        """一次性注入。keep_frida=True 时保留 frida-server，否则注入后杀掉。"""
        self.adb.connect()
        if not self.adb.is_online():
            return {"ok": False, "error": "设备未连接：%s" % self.cfg.device}

        deadline = time.time() + wait_game
        pid = self.adb.game_pid(self.cfg.package)
        while pid is None and time.time() < deadline:
            time.sleep(2.0)
            pid = self.adb.game_pid(self.cfg.package)
        if pid is None:
            return {"ok": False, "error": "游戏未运行（%s）" % self.cfg.package}

        preexisting = self.adb.frida_server_pid() is not None
        if not preexisting:
            if not self.adb.ensure_frida_server(self.cfg.frida_server_candidates,
                                                su=self.cfg.su):
                return {"ok": False, "error": "frida-server 无法启动（需要 root / su）"}

        try:
            result = self._inject(pid, timeout)
        finally:
            if not keep_frida and not preexisting:
                self.adb.kill_frida_server(su=self.cfg.su)

        ok = str(result.get("result", "")).split(":")[0] in OK_RESULTS
        out = {"ok": ok, "pid": pid, "result": result.get("result", ""),
               "events": result.get("events", [])}
        self._log({"t": "install", **out})
        return out

    # ----------------------------------------------------------------- inject
    def _inject(self, pid, timeout):
        import frida

        source = self.cfg.agent.read_text(encoding="utf-8")
        source = source.replace("__REMOTE_LOG__", self.cfg.remote_log)

        events = []
        state = {"result": "", "done": False, "error": None}

        try:
            dev = frida.get_device_manager().get_device(self.cfg.device, timeout=8)
        except Exception as exc:
            return {"result": "", "events": events, "error": "frida 设备不可用: %r" % (exc,)}

        try:
            session = dev.attach(pid)
        except Exception as exc:
            return {"result": "", "events": events, "error": "attach 失败: %r" % (exc,)}

        def on_message(message, data):
            if message.get("type") == "error":
                state["error"] = message.get("description")
                return
            payload = message.get("payload") or {}
            events.append(payload)
            if payload.get("t") == "inject":
                state["result"] = payload.get("result", "")
                state["done"] = True
            elif payload.get("t") == "error":
                state["error"] = payload.get("err")

        try:
            script = session.create_script(source)
            script.on("message", on_message)
            script.load()
            deadline = time.time() + timeout
            while time.time() < deadline and not state["done"] and not state["error"]:
                time.sleep(0.1)
        finally:
            try:
                session.detach()
            except Exception:
                pass

        return {"result": state["result"], "events": events, "error": state["error"]}

