# 工作原理

## 1. 现象

鬃毛邮报里选好助战角色 → 打完一场 → 回到关卡页面，助战被取消，需要重选。

## 2. 调用链（客户端 Lua）

```text
战斗结束 → 结算面板关闭
  modules/logic/bossrush/view/v3a2/V3a2_BossRush_ResultView.lua:200
    └─ BossRushModel:clearAssist()        -- 纯本地内存清理，不发 RPC
         ├─ _assistMos[actId][stage] = nil
         └─ _editorAssistMos[actId][stage] = nil   （仅当 isClearEditor）
```

返回关卡页面时，界面从本地缓存取助战：

```text
BossRushBossDetailMO:onRefresh(msg)
  └─ actModeTeam:refreshTeamInfo(msg.actModeTeam)
       └─ 只有 uid ~= "0" and isFriend and assistHeroInfo 都成立才重建 _assistMo
```

缓存已被清空 + 服务端回包不保证带 `assistHeroInfo` → 显示为「未选助战」。

## 3. 补丁做了什么

```lua
local cls = <BossRushModel>.instance.class
local orig = cls.clearAssist
cls.clearAssist = function(self, isClearEditor)
    local tb = debug.traceback()
    if tb:find("ResultView") then
        return              -- 结算面板的自动清理：跳过
    end
    return orig(self, isClearEditor)   -- 其它路径（手动取消）照常
end
```

- 只拦截「结算面板关闭」这一条调用
- 玩家自己取消/更换助战不受影响
- 不碰服务端数据，队伍提交仍走原有逻辑

## 4. 注入通道（tolua + frida）

游戏 Lua VM 是 tolua，`libtolua.so` 导出了标准 Lua C API：

| 符号 | 用途 |
|---|---|
| `luaL_loadstring` | 载入补丁代码 |
| `lua_pcall` | 执行；同时用它捕获 `lua_State*` |
| `lua_gettop` / `lua_settop` | 注入前记录栈顶，注入后恢复 |
| `lua_tolstring` | 读取返回值 |

关键约束：

```text
1. 只在 lua_pcall 的 onEnter 里执行（游戏线程 + 调用边界）
2. topBefore = lua_gettop(L) → 结束后 lua_settop(L, topBefore)
3. 绝不允许 lua_settop(L, 0)：会清空游戏 Lua 栈，界面直接失去响应
4. 注入成功后立刻 detach，不常驻、不轮询
```

## 5. 换版本后怎么重新定位

1. 反编译客户端 Lua，全局搜 `clearAssist`
2. 找哪个 `*Model` 定义了它（`function XxxModel:clearAssist(...)`）
3. 找调用方：搜 `clearAssist(`，看是否来自 `*ResultView` 的 `onCloseInternal`
4. 如果函数改名，只需改 `assist_keep/agent.js` 里 `cls.clearAssist` 三处字符串

## 6. 已验证

```text
版本：4.0.x（2026-11 抓取）
接口：libtolua.so 导出 260 个 Lua C API
实测：install → result="patched:1"，结算后助战保留
```
