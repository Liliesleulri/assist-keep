# assist-keep

让《重返未来：1999》鬃毛邮报里的**助战角色**在战斗结算后不被自动取消。
打完一场、回到关卡页面时，助战选择还在原位，不用每次都重选。

纯客户端内存补丁：**不改文件、不改客户端包、不发任何网络包**，重启游戏即恢复原状。

---

## 快速开始

```text
1. 安装 Python 3.8+（Windows 勾选 Add to PATH）
2. 启动 MuMu / 模拟器，进入游戏
3. 双击 run.cmd（Linux/macOS 用 ./run.sh install）
```

看到下面的输出就说明生效了：

```json
{
  "ok": true,
  "pid": 11207,
  "result": "patched:1",
  "events": [...]
}
```

> 每次**重启游戏**后需要再跑一次（补丁只存在于游戏进程内存里）。
> 想省事就做个快捷方式，或改用 `assist-keep daemon` 常驻模式。

---

## 环境要求

| 项 | 要求 |
|---|---|
| 系统 | Windows / Linux / macOS（只要能跑 adb + frida） |
| Python | 3.8+，并安装 `frida`（`pip install -r requirements.txt`） |
| 设备 | MuMu 等模拟器，adb 可连接，guest 内有 `frida-server` |
| 权限 | `frida-server` 需要 root（模拟器一般自带 `su`） |
| 游戏 | 反编译层是 **tolua**（`libtolua.so`），当前版本已验证 |

`frida-server` 不需要你自己准备：程序会去 `/data/local/tmp/` 下按候选路径找，找不到会提示你放一个。

---

## 命令

```text
assist-keep doctor                    # 检查环境：adb / 设备 / 游戏进程 / frida
assist-keep install                   # 注入一次（游戏已开时用）
assist-keep install --wait 120        # 先把游戏开起来，等它最多 120 秒再注入
assist-keep install --keep-frida      # 注入后保留 frida-server（默认注入完就杀掉）
assist-keep daemon --interval 6       # 常驻模式：游戏重启后自动补装（可选）
assist-keep --version
```

也可以不安装，直接：

```bash
python -m assist_keep install
```

---

## 配置（环境变量）

| 变量 | 默认 | 说明 |
|---|---|---|
| `ASSIST_KEEP_ADB` | 自动探测 | adb 可执行文件路径 |
| `ASSIST_KEEP_DEVICE` | `127.0.0.1:16384` | 设备序列号（MuMu 默认端口） |
| `ASSIST_KEEP_PACKAGE` | `com.shenlan.m.reverse1999` | 游戏包名 |
| `ASSIST_KEEP_SU` | `su 0` | 提权前缀（有的模拟器是 `su -c`） |
| `ASSIST_KEEP_REMOTE_LOG` | `/sdcard/Android/data/<pkg>/files/assist_keep.log` | 设备侧日志 |
| `ASSIST_KEEP_LOG` | `./assist_keep.log` | 本机日志 |

例：

```powershell
$env:ASSIST_KEEP_DEVICE = "127.0.0.1:7555"
$env:ASSIST_KEEP_ADB = "C:\Program Files\Netease\MuMuPlayer-12.0\shell\adb.exe"
python -m assist_keep install
```

---

## 原理（一句话版）

游戏在**结算面板关闭**时会调用 `BossRush 模型的 clearAssist()`，把本地缓存的助战选择清掉；
本工具在 Lua 里把这个函数包一层：**调用栈来自 `ResultView` 时直接跳过**，其它路径照常执行。

详细调用链与代码位置见 [docs/HOW-IT-WORKS.md](docs/HOW-IT-WORKS.md)。

---

## 常见问题

**Q：报「设备未连接」**
先 `adb connect 127.0.0.1:16384`，确认 `adb devices` 里有设备。

**Q：报「frida-server 无法启动」**
把 `frida-server` 放到 `/data/local/tmp/frida-server`，或用 `ASSIST_KEEP_SU="su -c"` 再试。

**Q：报「游戏未运行」**
先把游戏开到主界面，再跑 `install`；或加 `--wait 120`。

**Q：提示 `result: "patched:0"`**
游戏里还没有加载 BossRush 模型（不在该模式或还在加载）。进入鬃毛邮报界面后再执行一次。

**Q：注入成功但打完还是没了**
先确认游戏版本：补丁认的是 `clearAssist`；如果版本改成了别的函数名，`docs/HOW-IT-WORKS.md` 里有定位方法。

**Q：会不会改到服务端数据？**
不会。补丁只改客户端内存里的一个函数引用，队伍提交、战绩、积分全部走原有流程。

---

## 目录

```text
assist-keep/
├─ assist_keep/
│   ├─ __main__.py      python -m assist_keep 入口
│   ├─ agent.js         frida 注入脚本（含 Lua 补丁本体）
│   ├─ adb.py           adb 封装（全部带超时）
│   ├─ cli.py           命令行
│   ├─ config.py        配置（环境变量覆盖）
│   └─ core.py          核心流程
├─ docs/HOW-IT-WORKS.md 调用链 + 定位方法
├─ tests/test_smoke.py  离线冒烟测试
├─ run.cmd / run.sh     一键脚本
├─ pyproject.toml
└─ requirements.txt
```

---

## 测试

```bash
python -m unittest -v tests.test_smoke
```

不需要设备，覆盖：配置探测、agent 模板渲染、日志解析、CLI 参数。

---

## License

MIT，见 [LICENSE](LICENSE)。
