# Dev Changelog - Re0Client

> 自 261012，原 `CHANGELOG.md` 改为 `CHANGELOG-DEV.md`
> 在该日期之前的旧文档所指 `CHANGELOG.md` 通常为**改名后的** `CHANGELOG-DEV.md` （本文档）
> 新 `CHANGELOG.md` 将用于目标里程碑呈现更新记录，布局与 CHANGELOG 类似，但不包含实现目标时使用的相关深入细节。通常在真的完成大事时考虑更新。
> 自此，在改名后的 `CHANGELOG-DEV.md` 您的代码提交详细变动与原因如今可以在这里敞开写啦。

> 最新改动在最上面。打包/生效流程见 `README.md`。改完必须**回封 `.r` → 塞进 APK → 安装**才生效。
> 长期待办见独立 `TODO.md`。

## 2026-10-11（23:00）— ★**轨迹线颜色错 = 漏了"父旗颜色"**（`a622a06`）

- 症状：**玩家 #1 从不出现**、**玩家 #2 起**线的颜色 ≠ 自己领地颜色，像是"**第二种颜色**"。
- 探针排除法：服务端两条取色口径一致（`PROBE … color=N team_color=N`），`#24` 的 `diag` 也显示
  **线挂的旗 id/颜色都对**（`oid=5 … line(id=5,col=6)` ↔ 服务端 `manor=4(id=5) color=6`）
  ⇒ 颜色错**不在服务端、也不在建线的旗选择**，而在**客户端渲染取色**。
- ★IDA 找到"标准收尾"：`CManorClient::AddManorUnit`（**`0x392F00`**，vt+28 客户端覆写）每次"格子入旗"都会
  `CManorUnitClient::SetParentChangedTime(unit, GetCurLocalTickTime(), *(u8*)(manor+21))`
  —— **把父旗颜色记到 `unit+28`**（渲染取色处）。
- 而我的 `#24` 重建线只做了 `CreateLineFromCrossPos`/`AddUnit`/`SetValuation`，**漏了 `SetParentChangedTime`**
  ⇒ 那些"场景预分配"的线单元保留**初始固定色** ⇒ 渲染出固定色（玩家1 恰好初值≈它的色，故看着正常）。
- 修（`a622a06`）：`#24` 逐格补 `set_parent(unit, now, *(u8*)(manor+21))`（首格同样）；
  地址 `SetParentChangedTime@0x392AD4`、`CBaseAppEx::Inst@0x32F4B0`、`GetCurLocalTickTime@0x32F4D4`。
  库 `13372B` / md5 `D5829579`；双包已装。
- 专题分析：`docs/additional-research/field-trail-line-color.md`（docs `080cfec`）。

## 2026-10-11（20:00）— 补记：孪生旗诊断/重绑、**守卫扩到 `[R1+0x124]`(A)**（`deaa192` / `d5bd951`）

- `02a73d3`：`#24` 的 `diag` 改为**扫全网格**统计 `grid{same, sameid, other, o1}` ——
  上一版探针选了**轨迹格**（轨迹格本就不属于任何旗）⇒ 判定无效，白跑一轮。
- ★`deaa192`：**孪生旗重绑**（实测 `sameid=56` = 同一 id **两面旗对象**：网格归 X、`player+292` 绑 Y）
  ⇒ 重连后"**领地不可用/幽灵**"＋"**线色≠地色**"。修法：`#24` 时扫网格，若发现"同 id 的另一面旗"
  在网格里拥有格子，就把 `player+292` **改绑到它**（线也挂它）。标 `HACKHACK 261011`（治标；治本=去重）。
- ★`d5bd951`（**A**）：**peer-kill 守卫扩到 `[R1+0x124]`** —— 原守卫只守 `R0`；而 `R1`（同一格里**另一面旗的
  owner**，可能是我 `#13` 清格留下的"**无主格**"）为 NULL 时 `ldr.w r3,[r1,#0x124]` **照样 fault 0x124**
  （实测"击杀领地/轨迹线颜色相近的角色"即崩）。trampoline `86→90B`（先 `cmp r1,#0`），
  `mk_patch.py` 重新生成 blobs，Unicorn `test_tramp` **PASS**。
- **仍未解**：① **完成圈地时"原敌方领地变空地"**（疑似 `#13` 清格把格子置"无主"的语义问题 → 待做 B）；
  ② **偶发"线色≠地色"**（某次重连又触发，需再取一次 `sameid` 判定是重绑没生效还是又有新孪生）。
- 仓库维护：`.gitignore` 增加 `__pycache__/`、`*.pyc`，并把已跟踪的 `mk_patch.cpython-310.pyc` 移出索引。

## 2026-10-11（18:30）— ★**"重连后领地不可用(幽灵)+线色≠地色"根因坐实并修**（`02a73d3` 诊断 / `deaa192` 修复）

- **实测数据（决定性）**：
  ```
  客户端 6793 重连前: line(id=1,col=2) grid{same=69 sameid=0  other=100}
  客户端 6793 重连后: line(id=1,col=2) grid{same=1  sameid=56 other=1556}   ← ★sameid=56
  ```
  `sameid>0` ⇒ **同一 id 存在两面旗对象**：网格/领地归 **X**，而 `player+292` 绑的是 **Y**。
  ⇒ ① 客户端 `OnSetPosition` 里 `X != +292` → **从自己的地里画不出线**（"领地不可用/幽灵"）
  ② 线挂 Y 而地属 X → **线色≠地色**。重连前 `sameid=0` ⇒ **重复对象是重连流程造出来的**（疑似 `#1` entries 与 `#17` 各建一个）。
- **修（`deaa192`）**：`#24` 时扫网格，若发现"同 id 的另一面旗"在网格里拥有格子，就把 **`player+292` 改绑到它**
  （线也挂它）⇒ 两个症状一起消。日志加 `rebind=N` 与去重计数。
  ⚠️ 标了 `HACKHACK 261011`：**这是"以网格为准"的重绑**，属治标；**治本**应让客户端不再重复建旗
  （= 统一 `#1` entries / `#17` / `#2` 的旗 id 口径，或让客户端 `AddManor` 按 id 去重）。

## 2026-10-11（18:00）— ANR 修复确认 + "线色≠地色"判定探针（`607b38f`/`5d0ba60`/`02a73d3`）

- **ANR**（用户确认**已消失** ✓）：`#13` 的清格是**功能正确**的（`cells=255 cleared=255 miss=0`），
  但 16 包**同一毫秒**到达 ⇒ 客户端网络线程一次性做 4050 格「`RemoveUnit`（内含 `OnRemoveUnit`
  遍历该格角色列表）+ `InvalideManorEntity` 重绘」⇒ ANR。修：改用 **`outbox` 摊发**（每轮 24 条）
  + 分块缩到 **64 格/包** + 单次上限 **2048 格**（纯服务端，不用重封包）。
- ⚠️ **我的一次失误**：`607b38f` 里我用"去掉行尾换行"的编辑把 `clear_manor_cells` 的 `def` 与 docstring
  并成一行 → `IndentationError`（服务起不来），且该提交里"自测 46 例全过"是**错报**（grep 过滤掉了真错误行）。
  已在 `5d0ba60` 修复（`py_compile` + 自测 46 例全过 + Field 重启）。
- **"线色≠地色"的判定探针（`02a73d3`）**：上一版探针选了**轨迹格**——但轨迹格本就不属于任何旗 ⇒ 判定无效。
  现改为**扫全网格**统计 `grid{same=同一对象, sameid=同 id 但不同对象, other=别的 id}`，
  一句话即可判定"同一 index 是否两面旗对象"（若 `sameid>0` 即坐实，随后把 `#24` 建线的旗改用**网格那面旗**，
  线色立刻与地色一致）。

## 2026-10-11（16:10）— ★治**幽灵领地**：新增 `#13 ClearManor`（`e31d4f0` / server `10612af`）

- **根因（IDA 铁证，详见 `TODO.md`）**：`#3(killerID==0)` → `CGameScene::RemoveObject`(`0x337EE2`, 只摘角色)
  → `CManor::RemovePlayer`(`0x33E90E`) → `~CManor`(`0x33E9C8`) —— **只清两棵 Rb 树 + 自身解链，
  从不遍历自身 unit 清格** ⇒ 旗销毁后格子永久留在场景网格里 = 幽灵（同队/同 index ⇒ 同色，却是另一个旗对象
  ⇒ 不属于你、也引不出线）。
- **修**：服务端 `clear_manor_cells()` 清 TERRITORY 的同时广播 **`#13 ClearManor` `[13][u32 manorID]`**
  （用**当前活旗 id**，且在 `manor_live.pop()` **之前**、`#3(v,0)` **之前**）；
  客户端 re0hook 新 handler 遍历整张网格，把 `CManorUnit+8`(所属旗) 的 `vtable+12`(旗 id) == 该值的格子
  逐个 `CManor::RemoveUnit`(`0x33E2DC`)（含网格更新 + `OnRemoveUnit` 计分回退）。
- 与 `#24` 共用 `install_handlers()`：**原地填 13/24 两个空槽**、不 realloc。库 12372B / md5 `8A207B73`。
- 重封 bop+bili 双包并安装；Field 已重启（PID 14216）。
- **复测判据**：死亡/出局后**旧位置的格子应消失**；日志 `adb logcat -s re0hook` 应见
  `clear-manor: id=N cleared=M`，Field 日志应见 `-> F2C #13 ClearManor id=N (manor=.., cells=M)`。

- **实测踩坑（16:30）**：首版 `cleared=0` —— 我拿 `manor->vt+12` 当"旗 id"，但那其实是 `CManor::GetManor()`
  （返回**旗对象自身**，`OnSetPosition` 里正是拿它和 `player+292` 比指针）⇒ 与 id 比永远不中。
  改用 **`CManor::GetManorID()`@`0x36DF9C`（= `*(manor+28)`）** ⇒ 修正（`6eaafe6`）。

- **二次修（`f875c6e`）**：清格后旧色块**残留（灰底）**、要走过才消失 —— 因为只清了归属没让**渲染失效**。
  补 `CGameSceneClient::InvalideManorEntity`@`0x38EEE2`（参数 = `unit+12` 位置引用；与
  `CManorLineClient::AddUnit` 刷新单格用的是同一个）⇒ 每清一格就地重绘。

## ✅ 2026-10-11（15:10）— **轨迹线同步完成，用户实测确认成功**（`543d9fa`）

- 用户复测：**断线重连后能看到对方的轨迹线了** ✓✓（`line-sync: applied=2 skip=0`，之后无新 tombstone）。
- 本次从"完全不显示"到成功，一共修掉 4 个坑（**全部记进** `../docs/__field-line-sync.md` §6.1）：
  ① 函数指针调父库需 **Thumb bit0**（SIGILL）；② 对象指针校验应看 **vptr**（堆对象不在父库区间）；
  ③ **线格打包 = `x|(y<<16)`**（`TVector2<short>`；写成 `<<8` 会让所有格塌成同一格 → 空链 → `fault 0xe`）；
  ④ 首格 peer 必须是**线外**的"上一格"（`c0-(c1-c0)` 外推），不能是线内第二格。
- 打包：`re0_1.3.3_hook_line24{,_bili}.apk`（含找回的 logo `assets/etc/logo0.jpg`）；库 11568B。
- **遗留**：清线、`#24` 增量补发、**重连全量 resync**（AI/角色位置/领地颜色/已出局 AI 假重生）——后者见 server changelog。

## 2026-10-11（15:00）— ★`#24` **线格编码写错** → 线成空链 → 移动即 SIGSEGV（`fault 0xe`）（`543d9fa`）

- 现场（用户 logcat）：`applied=2 skip=0 | diag … u0=0xbb2b1f00 **u1=0xbb2b1f00** c0=(15,18) c1=(15,19)`
  相邻两格返回**同一个 unit** ⇒ 打包编码错；紧接着 tombstone `signal 11 fault addr **0xe**`。
- 根因：`CGameScene::GetLineUnit/GetManorUnit` 收的是 `Gamma::TVector2<short>`（**x 低 16 位、y 高 16 位**），
  我误写成 `x | (y<<8)` ⇒ x 被夹到边界(119)、y 恒 0 ⇒ 所有格都指向同一格 ⇒ `u0==u1` ⇒
  `CreateLineFromCrossPos` 把同一 unit 反复加入 ⇒ **线是空/自环链** ⇒ 玩家一移动，
  `curLine->AddUnit(新格, NULL)` 走 `CManorNode::GetLast()`(**空链返回 NULL**) → `*(WORD*)(NULL+14)` → **fault 0xe** ✓（与 tombstone 完全吻合）。
- 修（`543d9fa`）：
  1. 打包改 **`x | (y<<16)`**（含循环内逐格）；
  2. **首格 peer 改为"线的上一格"**（由前两格外推 `c0-(c1-c0)`，越界则退化用线内第二格）——对齐原版
     `CPlayer::LeaveManor(prev,new)` 的语义，**不再把线内第二格重复加入**；
  3. 去掉 manor 表兜底（实测 `src=line` 且**任意格都有 unit**，兜底反而有类型混用风险）。
- 顺带证实：**`GetLineUnit` 对任意格都返回非空**（unit 预分配）⇒ 之前怀疑的"旗未绑/unit 未建"都排除 ✓。
- **打包约定修正（用户 2026-10-11）**：此后**以 `re0_apks/` 里 mtime 最新的包为基线**，避免覆盖用户手动改动；
  本次已把用户手改的 logo 从 `overlay/lua/etc/logo0.jpg` 找回归位到 `assets/etc/logo0.jpg`（8759B）重封。

## 2026-10-11（14:40）— 诊断出 `why=2`：**我自己的指针校验误判**（`dd34fe6`）

- 现场（用户贴的 logcat）：`why=2 scene=0xf14c8c20 player=0xbe4b75d0 manor=0xce300210 u0=0x0 u1=0x0 c0=(12,15) c1=(11,15)`。
- 根因：`re0_ptr_ok()` 要求"指针落在**父库映射区间**"，但 `scene/player/manor` 都是**堆对象**，
  地址本来就在堆上（只有 **vptr**（vtable 在 .so 数据段）才落区间内）⇒ 每个对象都被判非法、全跳过。
- 修（`dd34fe6`）：校验只看 **`*(void**)manor`（vptr）**；另加 **`GetManorUnit` 兜底**并记录 `src=line|manor`，
  这样"line 表没有该格 unit"也能看出来/绕过去。重建双包（库 11584B / md5 `A91BEFB6`）。

## 2026-10-11（14:30）— `#24` 已经不崩但 **`applied=0 skip=2`**（两条线全跳过）— 加诊断待定位（`ae6fae7`）

- 现场（Field 日志 ✓ 服务端没问题）：
  `line_sync 明细 oid/trail/joined/finished: [(1, 18, True, False), (5, 95, True, False)]` →
  `-> F2C #24 LineSync collect=[(1,18), (5,95)]` **已下发**；客户端 `line-sync: applied=0 skip=2`（**不崩**了 ✓）。
- ⇒ 崩溃已修 ✓，但 handler 在 3 个 skip 点之一拦下了每条线。已加逐条诊断（`ae6fae7`）：
  `diag oid/nc/why/scene/player/manor/u0/u1/前两格坐标`，`why`：**1**=player 或 `+292` 旗为空，**2**=指针不在父库区间，
  **3**=`GetLineUnit` 返回 NULL（该格没有 line unit）。
- **首要怀疑**（取 `why` 即可定案）：
  - `why=1` → 重连时客户端 `#2` 里用 `SPC_TEAM_ID` 找 `GetManor(id)` **找不到旗** ⇒ `+292=null`
    （服务端 `#2` 之前没有把**所有**旗用 `#17` 补一遍 —— 这与用户报的"重连后领地颜色不同步"是**同一个根因**）。
  - `why=3` → 每格的 line unit 不是预分配/未创建，需要在建线前先让该格有 unit（或改用 `GetManorUnit` 兜底）。
- 已重封双包（bop/bili，库 11408B）。

## 2026-10-11（14:20）— ★修 `#24` handler **SIGILL 崩溃**（`c020094`）—— ARM32 调 Thumb 必须置 bit0

- **现场**：双端重连瞬间**双双崩溃**；客户端自有日志尾巴 =
  `… InitSkillButton 5 / recv signal 4 / Gen core dump with signal: 4` ⇒ **SIGILL**，
  且正好落在 `#24` 该到的那一刻（`#11` 之后）。
- **根因**：父库 `libShellClient.so` 全是 **Thumb** 代码。用**函数指针**调用时**必须**把地址置 `bit0=1`，
  否则 CPU 按 **ARM 模式**译码 → 非法指令 → SIGILL。我先前按 IDA 列表里的**偶数地址**直接调用 ⇒ 必崩。
  （旧的那个 trampoline 没事，因为它用 `b.w` 相对跳转，模式不变。）
- **修（`c020094`）**：新增 `PARENT_FN(off) = (g_parent+off) | 1u`，所有父库调用（`Inst`/`GetCharacterByID`/
  `GetLineUnit`/`CreateLineFromCrossPos`/`AddUnit`/`SetValuation`/`SetCurLine`）统一走它；
  ⚠️ **本库自己的 C 函数不要 `|1`**（编译器已带 Thumb 位）。
  另加**父库映射区间指针校验**（`player+292` 与 vptr）——偏移若写错也不至于踩崩游戏。
- 重封 **bop + bili 双包**并安装（`re0_1.3.3_hook_line24{,_bili}.apk`，库 11008B / md5 `8273F004`）。
- **教训（已记入 TODO）**：注入库改完**必须**先"能跑通一条最小路径"再上真机；`bit0` 这类 ABI 细节
  用 IDA 地址直调时最容易漏。

## 2026-10-11 — ★轨迹线同步 handler：`#24 LineSync`（`78d31bc`）

- **背景**（IDA，详见 `../docs/__field-line-sync.md`）：客户端的"线" = `CManorLine`，挂在 `CPlayerClient+360`
  （`SetCurLine`）；**只**在 `#1` 的"线记录段"与自身移动时维护。而 `#1` 的线记录要求玩家对象已存在
  （服务端是 `#1` 先、`#2` 后）⇒ 服务端**无法**用 `#1` 带线。故改为服务端另发自定义 **`#24`**，
  由 re0hook 在 `#2`/`#11` **之后**重建。
- **实现（本库第二个负载）**：往 `Gamma::TDispatch<CGameConnToField,u8>::_instance`（**`0x600D2C`**，vector，
  20B/项、索引=消息id）的**空槽 24 原地填** CheckMsg/handler —— **不 push_back（不 realloc）**，
  避开与派发线程的竞态。等原生注册完成（表长 31、id1 handler 非空）后由心跳线程幂等安装。
- handler（地址=父库偏移）：`CGameAppClient::Inst()@0x385940 + 824` 取 scene →
  `GetCharacterByID@0x3365C4` → `player+292` 取旗（0 跳过）→
  `CManor::CreateLineFromCrossPos@0x33DEC4(旗, 玩家, **peer=第二格**, 首格)`（★首格 peer 不能为空：
  `CManorNode::GetLast()` 空链返回 NULL → `AddUnit(unit,NULL)` 会 `*(WORD*)(NULL+14)` 读 0x0E 崩）→
  逐格 `CManorLineClient::AddUnit@0x392CE4` + `SetValuation@0x33DC04(=3)` → `SetCurLine@0x394EDC`。
- **真机验证 ✓**：`logcat -s re0hook` → `line-sync installed: slot=24 count=31`（与预测的表长一致）。
- 打包：`re0_1.3.3_hook_line24.apk`（bop；bili 由用户自行封包）。**待端到端复测**（`applied=N skip=M` 日志）。

## 2026-10-10（夜·补3）— ★运行时补丁实机验证通过（`hits=1`）+ 心跳改回"只在变化时输出"（`c4578df`）

- **★用户实机验证（关键里程碑）**：游玩中 `logcat -s re0hook` 打出 `hits=1 null-skips=0 guard=ok` ——
  **Houdini 确实执行了"C 库运行时写进父库洞穴的 trampoline"**（守卫命中一次、按原路径返回、游戏无异常）。
  ⇒ "DT_NEEDED + 构造器运行时改写"这条机制在 Houdini 下**成立**，**不必**退回静态洞穴 hook；
  后续"线同步 handler"可直接用本库的 C 环境写。
- 日志改回"**只在变化时输出**"（`hits`/`null-skips`/`guard` 任一变化才打 logcat + 落标记文件）；
  每 3s 的检查线程保留（默认静默、不刷屏）——先前"每 3s 无条件心跳"只用于一次性确认线程活着，已完成使命。
- 重编 `libre0hook.so`（md5 `87993e0e9735f40acb3c939e7b4ac31a`）→ 重打两包 → 装机实测：启动三行后静默 ✓。

## 2026-10-10（夜·补2）— re0hook 心跳日志（`ef82ad7`）

- 用户反馈：`adb logcat -s re0hook` 只有启动三行（parent/loaded/guard installed），看不到"每 3 秒计数" ——
  原实现是"**计数变化才打**"，没进对局、计数为 0 时一直静默，无法确认线程是否活着。
- 改（`ef82ad7`）：watcher 改为**真·每 3 秒无条件**打 `hb #n hits=N null-skips=M guard=ok|REVERTED!`
  （心跳=线程活着；`guard` 检查=补丁是否仍在原位，被还原会报 `REVERTED!`）；线程命名 `re0hook-hb`
  （`/proc/<pid>/task/<tid>/comm` 可直接看到）；计数变化才落标记文件（避免刷屏）。
  顺带修：注释里 `/proc/<pid>/task/*/comm` 的 `*/` 会**提前闭合注释**（经典坑）导致编译错。
- 重编 `libre0hook.so`（md5 `758f8ae5bae4253fc861375d3930ad47`）→ 重打两包 → 装机实测：
  `hb #0..#5 ... guard=ok` 每 3s 一条 ✓、线程名可见 ✓。**进对局后 `hits` 增长即最终验证。**

## 2026-10-10（夜·补）— re0hook 标记文件路径**按包名动态化**（`fa9bf16`）

- `re0hook.c` 的 `MARKER_PATH` 不再写死 `com.shandagames.bop`：改为读 `/proc/self/cmdline` 首段（= 当前进程包名）拼
  `/data/user/0/<包名>/files/re0hook.log`（拿不到包名则只打 logcat）→ **官方 / B站双包通用**。
- 已重编（`libre0hook.so` md5 `190ba220f0c3b4c3f69d88723500d389`）→ 重打 `re0_1.3.3_hook{,_bili}.apk`（同签名）→
  `pm install -r` + 清 `files/modules/libShellClient.so` → 起游戏实测：库加载 ✓、`loaded`/`guard installed` ✓、标记文件正常 ✓。

## 2026-10-10（夜）— ★re0hook 注入打通：DT_NEEDED + C 库 + 运行时守卫（`re0_1.3.3_hook{,_bili}.apk`）

- 产出与流程（详见 `re0hook/README.md`）：
  - `native_Gamma/libShellClient.patchedD.so` = `patchedC2` + **借 `.dynamic` 空槽[35] 改写 `DT_NEEDED libre0hook.so`**
    （**相对名**、双包通用；名字串写洞穴尾空闲区 `0x531410`，`DT_STRSZ` 放宽覆盖；**不碰 `.got`、不用 DEX/ELF 手术**）——
    由 `re0hook/tools/mk_patch.py` 生成（keystone 汇编 + 结构 assert）。
  - `re0hook/libre0hook.so`（NDK r30，`ELF32/ARM/DYN`）构造器：`dl_iterate_phdr` 找父库基址 → 校验 `0x33E55C` 原指令
    → 把 86B trampoline 写进洞穴 `0x531110`（临时 mprotect）→ `0x33E55C` 改 `B.W 0x531110`
    = **`CManor::AddManorUnit` peer-kill 空 owner 守卫（治 `fault 0x124`）**；命中/空 owner 计数写父库 bss `0x6D7000/4`，
    另起线程每 3s 打 logcat（`adb logcat -s re0hook`）。旧 `re0hook.c`（mmap 版）已被此设计取代。
  - `re0hook/tools/test_tramp.py`：Unicorn 全链路验证（SKIP/CONT/计数/SP 平衡）**PASS**。
- **打包/装机（CONTRIBUTING：直接改 APK 包体）**：MT MCP `workspace_open → session_create → copy_entry×2 → check → build(sign)`
  → `re0_1.3.3_hook.apk` / `re0_1.3.3_hook_bili.apk`（V1/V2/V3 同签名 `a40da80a…`）；`pm install -r` + **删
  `files/modules/libShellClient.so`** 强制刷新。**实测**：`libre0hook.so` 从 `/data/app/.../lib/arm/` 加载 ✓、
  `loaded`/`guard installed` 日志 ✓、进程内存 `0x33E55C` = `f2 f1 d8 bd`（`B.W 0x531110`）且 trampoline 字节与产物一致 ✓。
- ⚠️ **重要修正**：`files/modules/libShellClient.so` **只是缓存**——游戏每次启动用 APK 里的 .so 覆盖它
  （root 把目录设只读也挡不住）→ **改 .so 必须封包**；"删该文件强制刷新"= 让它从（新）APK 重新复制。
- ⏳ 待实测：进对局画几笔 → logcat 出现 `hits=N`（= Houdini 确在执行运行时补丁）；真人局 peer-kill 不再 `fault 0x124`。

## 2026-10-10 — re0hook 注入库（运行时补丁）工程落地 + 编译通过（`re0hook/`）

- 目的：`libShellClient.so` **没有可执行 code cave**（`.text` 唯一 15B 零区是字面池）→ 改走"**注入独立库、
  在其构造函数里运行时打补丁**"。新增 `re0hook/{re0hook.c,build.bat,README.md}`：构造函数 `dl_iterate_phdr` 找基址 →
  **就近 mmap RWX** 放 trampoline → 把目标指令改成 `B.W tramp`。首个补丁 = `CManor::AddManorUnit` peer-kill
  **空 owner 守卫**（治 `fault 0x124`）。
- NDK **r30** 编译通过：产物 `libre0hook.so` = `ELF32 / LE / ET_DYN / EM_ARM`（= armeabi-v7a）✓。**尚未注入**
  （阻塞见 `TODO.md`：`DT_NEEDED` 无处可加）。
- 顺便修：`build.bat` 必须**纯 ASCII**（中文注释会被 cmd 按 GBK 解析炸掉）。

## 2026-10-09 — 对战表情：商城"使用"本地同步（overlay）+ 回封打包（`re0_1.3.3_face{,_bili}.apk`）
- `overlay/lua/misc/ShellClientLua/ui_battleface/CWndBattleFaceItem.lua`：原版 `OnClickUse` 只发
  `CUseBattleFace`、**不更新本地 PlayerDB** → 勾选/`IsUsing` 不即时变化。
  补丁：发包后本地 `SetUsed(m_bUsed)`（走 `RegistCommitData` → 触发数据变更事件 → 界面即时刷新）。
  ⚠️ 该补丁**非必需**：服务端同轮已用 `#1 NotifyPropertyChanged(block 10)` 回推整块，客户端 `UpdateFromServer`
  会刷新 DB/界面——补丁只是让它**即时**。
- 服务端配套（服务端仓库 `99b54fb`）：Field `SPlayerContex` 表情**按槽位**下发（原来压缩排列 → 错位）；
  World `#45 BuyBattleFace`（回 `#50` + 回推）/`#46 UseBattleFace`（**同类内独占**：`battleface.txt` 的
  `nKind` 1=出场/2=击杀/3=死亡；旧实现全局独占 → "设置不对"）。
- **回封打包（本轮流程，注意 CONTRIBUTING）**：
  1. **源包 = `re0_apks/` 里最后修改时间最新的 APK**（本轮 `re0_1.3.3_nat_killer{,_bili}.apk`，10-08 20:03）；
  2. `.r` = `assets/misc/ShellClientLua/ui_battleface/223a4a580f956e02c6bba85d07827d95.r`
     （**双记录容器**：`CWndBattleFaceItem` 4297B + `CWndBuyBattleFace` 1245B，合计 5550B）；
  3. `build/make_ui_battleface_r.py <apk>`：用 `Gamma引擎相关/gamma_formats.py` 解/回封，
     **等长**（filelist 记 `5550`；不足部分用尾部 `--` 注释填充 = HACKHACK）；
  4. MT MCP：`workspace_open(re0_apks/…nat_killer.apk)` → `session_create` → `copy_entry(local_to_edit_session,
     zip_entry:<上面的 .r>)` → `session_check`(passed) → `build(sign=true, output=re0_1.3.3_face{,_bili}.apk)`；
     产物大小与源一致、cert `a40da80a…`、仅该 `.r` 变化；复制进 `re0_apks/`；
  5. `adb shell pm install -r` 两个包 + **删除对应缓存**（
     `Android/data/<pkg>/files/cache/*223a4a58*`）。

## 2026-10-08 — 击杀归属：`OnDie` 携带 Killer + 重打包（bop `re0_1.3.3_nat_killer.apk` / bili `re0_1.3.3_nat_killer_bili.apk`）
- `overlay/.../character/CPlayerClientLua.lua`：`OnDie` 解析 `Killer`（兼容 number/userdata/nil）→
  `@SELFOUT <killerOid>` / `@ENEMYOUT <oid> <killerOid>`；服务端据此归属击杀分/掉落并广播 `#3(victim,killer)`。
- **打包流程（本轮确定，供复用）**：
  1. 源包：`/storage/emulated/0/MT2/mcp/re0_apks/re0_1.3.3_territory_nat.apk`（bop）、`…_nat_bili.apk`（bili）；
  2. 实装 `.r`（`assets/misc/ShellClientLua/character/66275db3….r`）= `[u32 len][Lua 文本]`（单记录）；
     两包该条目**逐字节相同**（已对比）；
  3. **等长改造**：新代码 +578B → 用"尾部/头部 CRLF→LF"腾出 206B（Lua 语义等价），整包保持 8894B；
  4. MT MCP：`mt_apk_open`(绝对路径) → `mt_apk_edit_open` → `mt_apk_patch_bytes`（3 段，`expectedHex` 从读回取）
     → `mt_apk_edit_check` → `mt_apk_build`(sign) → `adb shell pm install -r`；
  5. 产物仅 1 个 zip 条目变化、大小不变、V1/V2/V3 签名一致（cert `a40da80a…`）；已装（20:03）。
- **实验结论（重要）**：`files/cache/http%…` 里的 `.r` **不是**运行时读取源——手工改缓存后重启，
  游戏仍执行原逻辑（版本服当前不做资源分发；缓存只是旁路）。⇒ **改 Lua 必须重打包 APK**。

## 2026-10-08 — 建档 `TODO.md`（客户端）
- 新增独立 `TODO.md`（规则同 changelog：只加不减、错误条目留注记、完成补提交哈希）。
- 首批条目：**击杀归属（OnDie 带 Killer）**、**`.so` 领地钩子只报"本机产生"的格**（修"归属慢一步"的根因、省一半流量）、
  Magic 9 施法者不显示。

## 2026-10-08 — 第7轮：overlay 漂移修复（补回 `@ENEMYOUT`；以实装 `.r` 为准）
- **发现（重要）**：工作区 overlay 的 `CPlayerClientLua.lua` 与**实装 APK** 的 `.r` 内容不一致——
  实装版 `OnDie` 非本机分支会发 `@ENEMYOUT <objectID>`（**服务端击杀计分的唯一来源**），而工作区版本缺失；
  若从工作区重打包会**丢失该功能**（AI 击杀不再计分）。
- 已把 `@ENEMYOUT` 分支补回 overlay（语义与实装一致）。服务端已配套"真人坑位上报忽略"（第 7 轮，防"A1 假人夺舍"）。
- 实装 `.r` 结构确认：`[u32 len][明文 Lua]`（MT 打开 `re0_1.3.3_bili.apk` →
  `assets/misc/ShellClientLua/character/66275db317eee2ef3451f5e885c15703.r`，8894B 读取确认）。
- 教训：**".r 内实际字节"是唯一事实源**；每轮改 Lua 后应把最终文本同步回 overlay，避免下次打包回归。

## 2026-10-06 — ★方案C：领地格增减上报（`.so` 钩子，md5 `07cc33c892cfcb06bfa9d84c5608f113`）
- 在方案B + 拾取补丁之上新增（产物 `native_Gamma/libShellClient.patchedC2.so`，APK `re0_1.3.3_territory.apk`，仅替换了
  `lib/armeabi-v7a/libShellClient.so` 一个条目）：
  - `CManor::OnAddUnit` @ `0x33dfd0`、`CManor::OnRemoveUnit` @ `0x33e138`：格子进/出**本机**领地 → 写入待发缓冲；
    `CGameConnToField::OnTick` @ `0x388b14`：**限速排空**（每 tick ≤4 批）；
    `CGameConnToField::SendShellMsg(pair const&,u32)` @ `0x3887bc`：Lua 协议发送前**全量排空**（≤24 批）。
  - 过滤：仅当 `this == g_App(director)->GetManor()`（`CGameAppClient::Inst()->+828->+292`）才上报。
  - 报文：`C2F #12` = `[12][u8 n][n×(u8 x,u8 y,u8 op)]`（op 1=加/2=删）；`CGameConnToField::SendShellMsg(conn, buf, len)`。
  - 代码洞：`0x530fcc`（两 LOAD 间 `0x48c` 零填充，扩 LOAD1 `filesz/memsz` → `0x531458`）；
    待发缓冲：扩 LOAD2 `memsz` +`0x10000`（VA `0x6C8000`，容量 15000 格；每批 ≤255 格）。
- 服务端配套 `C2F #12` 处理 + `CLIENT_AUTHORITATIVE=True`（见服务端 changelog 同日"★方案C 落地"）。
- ⚠️ **踩坑（两处，均已修）**：① 待发缓冲写成**链接期绝对地址** `0x6C8000` → 真机 ASLR 下进 field 秒崩
  （SIGSEGV @ `0x6c80c0`），改为 `ADR` 运行时相对寻址 + 链接期差值；② 缓冲布局错位（格子存 `PB+0`，flush 却从 `PB+0xC4` 发）
  → 服务端收到**全 0 格**，改为**头部在 `PB+0`、格子从 `PB+2` 起**。两处已用 **Unicorn 全链路模拟**验证
  （含模拟 ASLR 基址 ≠0）。
- ⚠️ **v4/v5（限速排空 + 每帧快速排空）**：格子写入 64KB 大缓冲；**实测 `CGameConnToField::OnTick`（旧钩子）只有 1Hz**
  （4 批/秒 ≈ 1020 格/秒 → 大圈要 12 秒传完，即"领地逐渐上传"）；v5 新增钩 **`CGameSceneClient::OnTick` @ `0x38fb2c`
  （每帧）≤3 批/帧** 快速排空；保留 `OnTick`(1Hz) 与 Lua 发送前全量排空、进房清空缓冲（`0x388c4c`）。Unicorn 模拟 12 项全过。
- ⚠️ **v5.1→v5.2（重连阈值 3000→20000，当前 md5 `07cc33c892cfcb06bfa9d84c5608f113`）**：
  v5.1 曾把重连分支直接 NOP（`0x388b38`）——**过激**：实机验证"显示断线时服务端回应真的全停"，
  即偶发晚到不该 3 秒判死，但真断线时又需要重连。v5.2 改为把**阈值常量**放宽：
  `0x388b32` `d0 f8 04 31`（`ldr.w r3,[r0,#0x104]` = `FieldReconnectTime`=3000）→ `movw r3, #20000`；
  后续 `cmp r6,r3 / bhs` 保留。效果：心跳偶发晚到（数秒）不再触发；真断线（>20 秒）仍走重连。
  根因记录：心跳每 2 秒一条、服务端每条都回 `0xFF`；失败模式 = 某次心跳回复晚到/丢失 → 3 秒判定 → 掉线。
- ⚠️ 游戏实际从 `files/modules/libShellClient.so` 加载（模块缓存，启动时自 APK 复制）；换包后若行为没变，删该文件强制刷新。

## 2026-10-06 — ★里程碑（决策）：领地变化改由客户端上报（待实现）
- **背景**：服务端重算领地与客户端本地圈地（方案B）长期对不齐——斜角走位时尤甚（单格宽幽灵长条）→
  概率断连 / 远程吃水晶 / 服务端侧幻影灭队（排行榜归 0 而客户端仍正常存活）。分数不受影响，
  但拾取、击杀、重生、团灭等领地判定不可靠，多客户端联机前必须根治。
- **决定**：给 `libShellClient.so` 挂钩子，把领地格子的增/减上报服务端（服务端改为"照抄"）。
  - 钩子候选（native，符号已核对）：`CManor::OnNewAddUnit` @ `0x33d990`、`CManor::OnRemoveUnit` @ `0x33e138`、
    `CManor::AddManorUnit` @ `0x33e424`；客户端子类 `CManorClient::OnNewAddUnit` @ `0x392c50`、`CManorClient::AddManorUnit` @ `0x392f00`。
  - 通道：复用 `C2F #7 CSendScriptedCmd`，形如 `@CELL <x> <y> <+1/-1>`。
  - ⚠️ Lua 侧没有枚举格子的 API（只有 `GetManor():GetNodeCount()`）→ 必须做 **native trampoline/code cave**（非 NOP 级补丁）。
- 服务端侧记录见 `Re0_dedicated_server/changelog.md`（同日 ★里程碑）；完整方案见 `NEXT-SESSION-4.md` §1。

## 2026-10-06 — 客户端可本地拾取（`.so` 补丁）+ 技能显示
- `libShellClient.so`（**二进制补丁，不在 overlay**；在方案B的 `OnSetPosition` NOP 基础上再打两处）：
  - `CItemClient::OnCircle` @ file offset **`0x391cb6`**：`7b b9`(`CBNZ R3, locret`) → `00 bf`(`NOP`)
  - `CItemClient::OnFreeCircle` @ file offset **`0x391ce4`**：`0b b9`(`CBNZ R3, locret`) → `00 bf`(`NOP`)
  - 二者原本判断 `CGameSceneClient::IsServer()`（`*(u8*)(*(scene+456)+24)`）为真就跳过拾取；
    NOP 后**服务器模式下客户端也能本地拾取**（吸附特效 / 删除道具），与方案B"客户端权威"一致。
  - 验证 md5 = **`55d6d4a0657444f099f0db29bf94a192`**（= 方案B `OnSetPosition` NOP + 上面两处）。
  - ⚠️ 经验本身仍由**服务端**给（`#25` 经验地块 + `#26` 拾取 → `#23 prop6/7`）；客户端拾取只负责画面。
- 技能：可用性/等级由服务端驱动（`#11` 的 `+8` 技能等级、`#23 prop6/7 Exp/Level`、`#20` 冷却复位）。

## 2026-10-06 — @SCORE 扩为 11 字段（s* + p*）；服务端改用服务端计分
- `gamemain/CGameMainLua.lua`（`.r`）`OnUpdateWnd` 的 `@SCORE` 改为两套一起上报：
  - `s*` = `GetScoreInfo` 的 StruScore：`sAll sArea sCombo sKill sKillCnt`
  - `p*` = `GetSimple32Property(eSPT32_MaxAreaScore/KillScore/ComboScore/KillCount/MaxComboCount)` + `GetManor():GetNodeCount()`：`pArea pKill pCombo pKillCnt pMaxCombo pNode`
- **实测结论（重要）**：服务端模式下 `GetScoreInfo` 与这些 `eSPT32_*` 全为 **0**（原版设计：服务器模式客户端不计分，
  只发 `C2F #8`）；**只有 `GetManor():GetNodeCount()`（真实领地块数）有效**。
  故服务端改为：体积=该节点数；击杀/连击=服务端按 `C2F #8`/`@ENEMYOUT` 复刻计算（见服务端 changelog 2026-10-06）。
- **坑**：`CPlayerBaseData:GetArea()` 是玩家资料「大区」字段，**不是领地面积**。

## 2026-10-05 — 分数/节奏上报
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
