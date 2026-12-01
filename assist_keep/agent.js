'use strict';

// assist-keep frida agent
// 作用：在游戏 Lua 里包一层 BossRush 模型对象上的 clearAssist，
//      让「结算面板关闭」触发的清空被跳过（助战选择因此保留），
//      其它路径（玩家手动取消助战）照常执行。
//
// 安全约束（请勿改动）：
//   * 只在 lua_pcall 的 onEnter 注入一次（游戏线程 + 调用边界）
//   * 注入前记录 lua_gettop，结束后 lua_settop 恢复；绝不 lua_settop(L, 0)
//   * 注入成功后立即 detach，不常驻、不轮询 Lua

const REMOTE_LOG = '__REMOTE_LOG__';

const SNIPPET = [
  'local LOG = "' + REMOTE_LOG + '"',
  'local function wlog(s)',
  '  local f = io and io.open and io.open(LOG, "a")',
  '  if f then f:write(os.date("%H:%M:%S ") .. "[assist-keep] " .. tostring(s) .. "\\n"); f:close() end',
  'end',
  'if package.loaded.__assist_keep_installed then return "already" end',
  'package.loaded.__assist_keep_installed = true',
  'local patched = {}',
  'for name, M in pairs(package.loaded) do',
  '  if type(M) == "table" and type(name) == "string" then',
  '    local inst = M.instance',
  '    local cls = inst and type(inst) == "table" and inst.class or nil',
  '    if type(cls) == "table" and type(cls.clearAssist) == "function"',
  '       and not cls.__assist_keep_wrapped then',
  '      cls.__assist_keep_wrapped = true',
  '      local orig = cls.clearAssist',
  '      cls.clearAssist = function(self, isClearEditor)',
  '        local tb = tostring(debug and debug.traceback and debug.traceback() or "")',
  '        if tb:find("ResultView") then',
  '          wlog("skip clearAssist from ResultView @ " .. name)',
  '          return',
  '        end',
  '        return orig(self, isClearEditor)',
  '      end',
  '      patched[#patched + 1] = name',
  '    end',
  '  end',
  'end',
  'wlog("installed on " .. tostring(#patched) .. " model(s): " .. table.concat(patched, ", "))',
  'return "patched:" .. tostring(#patched)'
].join('\n');

const mod = Process.findModuleByName('libtolua.so');
let done = false;

function log(o) { try { send(o); } catch (e) { } }
function ex(name) { try { return mod.findExportByName(name); } catch (e) { return null; } }

if (!mod) {
  log({ t: 'error', err: 'libtolua.so not loaded (不是 tolua 游戏的进程？)' });
} else {
  const aLoad = ex('luaL_loadstring');
  const aPcall = ex('lua_pcall');
  const aTol = ex('lua_tolstring');
  const aSettop = ex('lua_settop');
  const aGettop = ex('lua_gettop');

  if (!aLoad || !aPcall || !aGettop || !aSettop) {
    log({ t: 'error', err: 'lua C API incomplete' });
  } else {
    const fnLoad = new NativeFunction(aLoad, 'int', ['pointer', 'pointer']);
    const fnPcall = new NativeFunction(aPcall, 'int', ['pointer', 'int', 'int', 'pointer']);
    const fnTol = aTol ? new NativeFunction(aTol, 'pointer', ['pointer', 'int', 'pointer']) : null;
    const fnTop = new NativeFunction(aGettop, 'int', ['pointer']);
    const fnSet = new NativeFunction(aSettop, 'void', ['pointer', 'int']);

    const listener = Interceptor.attach(aPcall, {
      onEnter(args) {
        if (done) return;
        const L = args[0];
        if (L.isNull()) return;
        done = true;
        const topBefore = fnTop(L);
        let result = '';
        try {
          const rc = fnLoad(L, Memory.allocUtf8String(SNIPPET));
          if (rc === 0) {
            const rcCall = fnPcall(L, 0, 1, ptr(0));
            if (fnTol) {
              const p = fnTol(L, -1, ptr(0));
              if (p && !p.isNull()) result = p.readUtf8String();
            }
            log({ t: 'inject', rc_call: rcCall, result: result });
          } else {
            log({ t: 'error', err: 'luaL_loadstring rc=' + rc });
          }
        } catch (e) {
          log({ t: 'error', err: String(e) });
        } finally {
          fnSet(L, topBefore);
          try { listener.detach(); } catch (e) { }
          log({ t: 'applied' });
        }
      }
    });

    log({ t: 'ready' });
    rpc.exports = { state: function () { return { done: done }; } };
  }
}
