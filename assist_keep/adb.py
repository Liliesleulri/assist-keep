# -*- coding: utf-8 -*-
"""adb 封装：所有调用都带超时，输出走临时文件，避免后代进程继承管道把调用拖死。"""
from __future__ import print_function

import os
import subprocess
import tempfile
import time


class Adb(object):
    def __init__(self, path, device):
        self.path = path
        self.device = device
        self.no_window = 0x08000000 if os.name == "nt" else 0

    # ------------------------------------------------------------------ base
    def _run(self, args, timeout=15.0):
        """跑 adb，返回 (rc, stdout)。stdout 走临时文件而不是管道。"""
        fd, tmp = tempfile.mkstemp(prefix="assist_keep_adb_", suffix=".txt")
        os.close(fd)
        try:
            with open(tmp, "w", encoding="utf-8", errors="replace") as fh:
                try:
                    proc = subprocess.run(
                        [self.path] + args,
                        stdout=fh,
                        stderr=subprocess.DEVNULL,
                        stdin=subprocess.DEVNULL,
                        timeout=timeout,
                        creationflags=self.no_window,
                    )
                    rc = proc.returncode
                except Exception as exc:
                    return -1, str(exc)
            try:
                with open(tmp, "r", encoding="utf-8", errors="replace") as fh:
                    out = fh.read()
            except Exception:
                out = ""
            return rc, out
        finally:
            try:
                os.unlink(tmp)
            except Exception:
                pass

    def run(self, args, timeout=15.0):
        return self._run(args, timeout)

    def shell(self, command, timeout=15.0):
        return self._run(["-s", self.device, "shell", command], timeout)

    def shell_out(self, command, timeout=15.0):
        return (self.shell(command, timeout)[1] or "").strip()

    # --------------------------------------------------------------- helpers
    def connect(self):
        self._run(["connect", self.device], timeout=10)

    def is_online(self):
        rc, out = self._run(["devices"], timeout=10)
        for line in (out or "").splitlines():
            if self.device in line and "device" in line:
                return True
        return False

    def game_pid(self, package):
        out = self.shell_out("pidof %s" % package)
        part = out.split()
        if part and part[0].isdigit():
            return int(part[0])
        return None

    def frida_server_pid(self):
        out = self.shell_out("pidof frida-server")
        part = out.split()
        if part and part[0].isdigit():
            return int(part[0])
        return None

    def ensure_frida_server(self, candidates, su="su 0", wait=8.0):
        if self.frida_server_pid():
            return True
        for path in candidates:
            self.shell("%s ls %s" % (su, path))
            cmds = [
                "%s nohup %s -D >/dev/null 2>&1 &" % (su, path),
                "nohup %s -D >/dev/null 2>&1 &" % path,
            ]
            for cmd in cmds:
                self.shell(cmd)
                deadline = time.time() + wait / max(1, len(cmds))
                while time.time() < deadline:
                    time.sleep(0.6)
                    if self.frida_server_pid():
                        return True
        return False

    def kill_frida_server(self, su="su 0"):
        self.shell("%s killall -9 frida-server 2>/dev/null; echo ok" % su, timeout=10)
