# -*- coding: utf-8 -*-
"""命令行入口：assist-keep doctor|install|daemon|version"""
from __future__ import print_function

import argparse
import json
import sys
import time

from . import __version__
from .config import Config
from .core import AssistKeeper


def _print(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def cmd_doctor(args):
    keeper = AssistKeeper(Config())
    info = keeper.doctor()
    _print(info)
    problems = []
    if not info["device_online"]:
        problems.append("设备未连接，先 adb connect %s" % info["device"])
    if not info["game_pid"]:
        problems.append("游戏未运行")
    if info["frida_python"].startswith("missing"):
        problems.append("本机缺少 frida 包：pip install frida")
    if problems:
        for p in problems:
            print("[!] %s" % p, file=sys.stderr)
        return 1
    print("[ok] 环境就绪")
    return 0


def cmd_install(args):
    keeper = AssistKeeper(Config())
    res = keeper.install(keep_frida=args.keep_frida, wait_game=args.wait)
    _print(res)
    if not res.get("ok"):
        print("[!] %s" % res.get("error", "注入失败"), file=sys.stderr)
        return 1
    print("[ok] 助战保留补丁已生效（本局有效，重启游戏后需重跑）")
    return 0


def cmd_daemon(args):
    """可选：常驻模式（游戏重启后自动补装）。默认不推荐，仅按需使用。"""
    keeper = AssistKeeper(Config())
    installed_for = None
    print("[daemon] interval=%ss，Ctrl+C 退出" % args.interval)
    try:
        while True:
            info = keeper.doctor()
            pid = info.get("game_pid")
            if pid and pid != installed_for:
                res = keeper.install(keep_frida=True, timeout=15)
                print("[daemon] pid=%s result=%s" % (pid, res.get("result") or res.get("error")))
                if res.get("ok"):
                    installed_for = pid
            elif not pid:
                installed_for = None
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\n[daemon] stopped")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="assist-keep",
        description="让《重返未来：1999》鬃毛邮报的助战角色在战斗结算后不被清空",
    )
    ap.add_argument("--version", action="version", version="assist-keep " + __version__)
    sub = ap.add_subparsers(dest="cmd")

    p_doc = sub.add_parser("doctor", help="检查环境（adb / 设备 / 游戏 / frida）")
    p_doc.set_defaults(func=cmd_doctor)

    p_ins = sub.add_parser("install", help="注入一次（推荐日常用法）")
    p_ins.add_argument("--wait", type=float, default=0.0,
                       help="等游戏进程出现的秒数（默认 0，游戏已开时用）")
    p_ins.add_argument("--keep-frida", action="store_true",
                       help="注入后保留 frida-server（默认注入完就杀掉）")
    p_ins.set_defaults(func=cmd_install)

    p_dae = sub.add_parser("daemon", help="常驻模式（可选）")
    p_dae.add_argument("--interval", type=float, default=6.0)
    p_dae.set_defaults(func=cmd_daemon)

    args = ap.parse_args(argv)
    if not getattr(args, "cmd", None):
        ap.print_help()
        return 2
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
