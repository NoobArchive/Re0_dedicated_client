# 客户端改动 changelog

> 最新改动在最上面。打包/生效流程见 `README.md`。改完必须**回封 `.r` → 塞进 APK → 安装**才生效。

## 2026-10-05 — 分数/节奏上报（最新）
- `gamemain/CGameMainLua.lua`（包内 `.r` = `assets/misc/ShellClientLua/gamemain/b94260d63ad6a8ad5d4e2d16368af84a.r`，**该 `.r` 有 6 个条目，按顺序**）：
  `OnUpdateWnd`（每秒）向 Field 上报：
  - `@SCORE <nAllScore> <nAreaScore> <nComboScore> <nKillScore> <nKillCount>`
    （`CBufferStream:new(StruScoreSize)` + `g_App:GetDirector():GetScoreInfo(buf)` + `UnpackStruScore`）
  - `@RHYTHM <m_nMaxCombo> <m_nTotle> <m_nEvaluate> <aryCount[1..4]>`
    （`CBufferStream:new(SRhythmDataSize)` + `GetRhythmData` + `UnpackRhythmData`）
- 服务端：排行榜 `#14` 用上报的 `nAllScore`；结算 `#27` 的 StruScore（体积/连击/击杀）与 RhythmData 用上报值。
- 注意 `GetAllGameScore()` 是**账号累计分（哨兵 999999999）**，不是对局分——别用它。

## 2026-10-05 — 完胜上报 + 踩坑（本轮）
- `character/CPlayerClientLua.lua`：`OnDie` 里
  - **本机(director)** 死亡 → 发 `CSendScriptedCmd("@SELFOUT")`；
  - **非本机(敌人 AI)** 死亡 → 发 `CSendScriptedCmd("@ENEMYOUT " .. objectID)`（objectID = 2/3）。
  - 服务端 `C2F #7`：`@SELFOUT` → 己方出局结算；两个 `@ENEMYOUT` → 完胜结算。
- **坑（务必记住）**：
  1. **MT `mt_apk_build` 只包含当前 edit session 的改动**：要改多个条目（`.r` + `.so`）必须**放进同一个 session 一起 build**，
     否则新会话只改 Lua 的构建会把 `.so` 补丁**丢掉**（我们踩过 → 客户端"圈不上地/规则失效"）。
  2. **改过 `.r` 必须删对应资源缓存**（客户端优先用缓存，不会自动重解压）。
  3. 用"整段替换"改 Lua 时**别多留 `end`**：`loadfile` 失败会让 `m_luaBlock` 变成错误字符串 → `GameClientLoader` 卡死刷屏。

## 2026-10-05 — 方案B + 死亡上报
- `overlay/lua/misc/ShellClientLua/character/CPlayerClientLua.lua`
  - `OnDie`：**本机(director)死亡**时向 Field 发送 `CSendScriptedCmd("@SELFOUT")`（C2F #7），
    供服务端判定"己方队伍出局 → 结算"。服务端 handler 见 `Re0_dedicated_server` 的 `C2F #7`。
  - 加了调试 `print`：文件加载时 `[MCP] CPlayerClientLua.lua loaded`；`OnDie` 时 `[MCP] OnDie ...`；
    发送时 `[MCP] SELFOUT sent`。（诊断完可删，留着也无害。）
- `overlay/lua/misc/ShellClientLua/scene/CGameSceneClientLua.lua`
  - `OnPlayerKill`：`player1/player2:GetManor()` 前加 nil 判断，避免 `:131 attempt to index a nil value`
    （AI 已被销毁时引擎仍回调全场广播）。
- `libShellClient.so`（二进制补丁，不在 overlay）
  - `CPlayerClient::OnSetPosition` @ **file offset `0x395d36`**：`50 b9`(`CBNZ R0`) → `00 bf`(`NOP`)，
    使 **服务器模式也走本地基类 `CPlayer::OnSetPosition`**（本地圈地/退绕/闭环/填充）。
  - 验证：`.so` md5 = `0fd9e6fd9bbcbd5f9d436c8a2f109ea2`。

## 结论/坑（供参考）
- 直接改资源缓存**无效**（启动按 filelist 重解压覆盖）。
- 服务端**不要**发 `#3`（AI 二次死亡→崩溃）、**不要**发 `#15`（击杀提示→客户端"卡住/189"）。
  方案B下客户端本地处理击杀。
- `#1 AnswerJoinRoomSucceed` 的 `+10`(u32) = 场景 `GetTimeRemain()`（倒计时）。
